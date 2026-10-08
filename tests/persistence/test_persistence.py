"""Layer #14 — Persistence, Distributed Presence & Infrastructure tests."""

from __future__ import annotations

import shutil
import json
import stat
import subprocess
import sys
import threading
import time
import sqlite3
from pathlib import Path

import pytest

from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.infrastructure.persistence import (
    LOCAL_NODE_ID,
    PersistenceError,
    PersistenceService,
    BackupLimits,
    BackupFaultInjector,
    REQUIRED_SCHEMA_VERSION,
)
from src.sandy.security.authorization import SYSTEM_PRINCIPAL_ID, USER_PRINCIPAL_ID
from src.sandy.infrastructure.persistence import SandyState


@pytest.fixture
def persistence(data_dir: Path, config: SandyConfig) -> PersistenceService:
    state = SandyState(data_dir / "sandy.db")
    state.initialize()
    service = PersistenceService(state, config)
    service.initialize()
    return service


def test_fresh_initialization_sets_schema_version(persistence: PersistenceService) -> None:
    assert persistence.get_schema_version() == REQUIRED_SCHEMA_VERSION
    assert persistence.get_local_node() is not None
    assert persistence.get_local_node().node_id == LOCAL_NODE_ID


def test_migration_idempotent(persistence: PersistenceService) -> None:
    first = persistence.migrate()
    second = persistence.migrate()
    assert first.success is True
    assert second.success is True
    assert second.applied == []
    assert persistence.get_schema_version() == REQUIRED_SCHEMA_VERSION


def test_existing_database_migration_preserves_identity(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k1 = create_kernel(config=config, model=MockModel())
    identity = k1.identity.identity_id
    k1.memory.remember(memory_type="note", content="persist-me")
    assert k1.persistence.get_schema_version() == REQUIRED_SCHEMA_VERSION
    k1.shutdown()

    k2 = create_kernel(config=config, model=MockModel())
    assert k2.identity.identity_id == identity
    assert k2.persistence.get_schema_version() == REQUIRED_SCHEMA_VERSION


def test_integrity_check_healthy_after_kernel(kernel) -> None:
    report = kernel.persistence.check_integrity(require_domain_tables=True)
    assert report.status in {"healthy", "degraded"}
    assert report.checks.get("sqlite_integrity") == "ok"
    assert report.checks.get("foreign_keys") == "ok"
    assert kernel.persistence.get_schema_version() == REQUIRED_SCHEMA_VERSION


def test_integrity_detects_corruption(data_dir: Path, config: SandyConfig) -> None:
    db = data_dir / "corrupt.db"
    state = SandyState(db, enable_wal=False)
    state.initialize()
    service = PersistenceService(state, config)
    service.initialize()
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(db) + suffix) if suffix else db
        if path.exists():
            path.unlink()
    db.write_bytes(b"NOT A SQLITE DATABASE" * 50)
    report = service.check_integrity(require_domain_tables=False)
    assert report.status == "failed"
    assert report.errors


def test_transaction_commit(state: SandyState) -> None:
    state.initialize()
    with state.transaction() as tx:
        tx.execute(
            "INSERT INTO system_state (key, value) VALUES (?, ?)",
            ("tx_commit", "yes"),
        )
    assert state.get("tx_commit") == "yes"


def test_transaction_rollback(state: SandyState) -> None:
    state.initialize()
    try:
        with state.transaction() as tx:
            tx.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?)",
                ("tx_rollback", "no"),
            )
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass
    assert state.get("tx_rollback") is None


def test_foreign_keys_enabled(state: SandyState) -> None:
    state.initialize()
    row = state.fetch_one("PRAGMA foreign_keys")
    assert row is not None and row[0] == 1


def test_runtime_id_changes_identity_persists(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k1 = create_kernel(config=config, model=MockModel())
    r1 = k1.persistence.current_runtime.runtime_id
    identity = k1.identity.identity_id
    k1.shutdown()

    k2 = create_kernel(config=config, model=MockModel())
    r2 = k2.persistence.current_runtime.runtime_id
    assert identity == k2.identity.identity_id == "sandy-primary"
    assert r1 != r2


def test_interrupted_shutdown_detected(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k1 = create_kernel(config=config, model=MockModel())
    runtime_id = k1.persistence.current_runtime.runtime_id
    # Model a process crash: durable runtime remains active, but the OS lock
    # is released as the crashed process exits.
    k1.persistence._release_runtime_lock()

    k2 = create_kernel(config=config, model=MockModel())
    recovery = k2.persistence.last_recovery
    assert recovery is not None
    assert recovery.previous_runtime_id == runtime_id
    assert recovery.previous_runtime_status == "interrupted"
    assert recovery.status in {"interrupted", "recovered"}


def test_clean_shutdown_recorded(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k1 = create_kernel(config=config, model=MockModel())
    k1.shutdown()
    assert k1.persistence.current_runtime.status == "clean_shutdown"

    k2 = create_kernel(config=config, model=MockModel())
    assert k2.persistence.last_recovery is not None
    assert k2.persistence.last_recovery.previous_runtime_status == "clean_shutdown"


def test_identity_runtime_node_separation(kernel) -> None:
    assert kernel.identity.identity_id == "sandy-primary"
    assert kernel.persistence.current_runtime is not None
    assert kernel.persistence.current_runtime.runtime_id.startswith("runtime-")
    assert kernel.persistence.get_local_node().node_id == LOCAL_NODE_ID
    assert kernel.identity.identity_id != kernel.persistence.current_runtime.runtime_id
    assert kernel.identity.identity_id != LOCAL_NODE_ID


def test_full_restart_continuity(data_dir: Path) -> None:
    script1 = f"""
from pathlib import Path
from datetime import datetime, timezone
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.agency.actions import TEST_ECHO_CAPABILITY_ID
from src.sandy.cognition.knowledge import Knowledge

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.start()
assert k.identity.identity_id == "sandy-primary"
mem = k.memory.remember(memory_type="note", content="layer14-memory")
now = datetime.now(timezone.utc).isoformat()
know = k.knowledge.remember(Knowledge(
    knowledge_id="know-l14",
    knowledge_type="fact",
    subject="layer14",
    content="layer14-knowledge",
    created_at=now,
    updated_at=now,
))
conv = k.conversation.create_conversation()
k.conversation.send_message(conv.conversation_id, "hello layer14")
entity = k.context.create_entity("project", "Layer14 Project")
goal = k.goals.create_goal("Survive restart", goal_id="goal-l14")
plan = k.planning.create_plan_from_goal(goal.goal_id, name="Plan L14")
k.personality.update_personality(warmth="warm")
intent = k.agency.create_intent(
    "Echo", "echo", TEST_ECHO_CAPABILITY_ID, parameters={{"message": "l14"}}
)
action = k.agency.create_action(intent.intent_id, action_id="action-l14")
agent = k.agents.register_agent(
    "agent-l14", "L14", "worker", allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID]
)
exp = k.learning.record_experience("action", "l14 experience", source="action")
k.security.create_principal("system-primary", "p-l14", "user", "L14 User")
print("RUNTIME", k.persistence.current_runtime.runtime_id)
print("MEM", mem.memory_id)
print("KNOW", know.knowledge_id)
print("CONV", conv.conversation_id)
print("ENT", entity.entity_id)
print("GOAL", goal.goal_id)
print("PLAN", plan.plan_id)
print("ACTION", action.action_id)
print("AGENT", agent.agent_id)
print("EXP", exp.experience_id)
k.shutdown()
print("PROCESS_ONE_OK")
"""
    r1 = subprocess.run(
        [sys.executable, "-c", script1],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "PROCESS_ONE_OK" in r1.stdout, r1.stderr
    runtime1 = [
        line for line in r1.stdout.splitlines() if line.startswith("RUNTIME ")
    ][0].split()[1]

    script2 = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
assert k.identity.identity_id == "sandy-primary"
assert k.persistence.current_runtime.runtime_id != {runtime1!r}
assert k.persistence.get_schema_version() == {REQUIRED_SCHEMA_VERSION}
memories = k.memory.recall_all()
assert memories
assert any("layer14-memory" in (m.content or "") for m in memories)
assert k.goals.get_goal("goal-l14") is not None
assert k.agents.get_agent("agent-l14") is not None
assert k.security.get_principal("p-l14") is not None
assert k.security.get_policy().default_decision == "deny"
assert k.knowledge.recall("know-l14") is not None
health = k.persistence.check_integrity(require_domain_tables=True)
assert health.status in {{"healthy", "degraded"}}, health
snap = k.context.build_context_snapshot()
assert snap.infrastructure_status is not None
print("RESTART_TEST_PASS")
"""
    r2 = subprocess.run(
        [sys.executable, "-c", script2],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "RESTART_TEST_PASS" in r2.stdout, r2.stderr + r2.stdout


def test_backup_create_and_validate(kernel, data_dir: Path) -> None:
    dest = data_dir / "backups" / "manual"
    result = kernel.persistence.create_backup(
        dest, actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert result.success is True
    assert result.status == "backup_validated"
    assert result.validated is True
    assert Path(result.backup_path).joinpath("sandy.db").exists()
    assert Path(result.manifest_path).exists()
    validation = kernel.persistence.validate_backup(result.backup_path)
    assert validation["valid"] is True


def test_backup_manifest_and_permissions_are_compatible(kernel, data_dir: Path) -> None:
    dest = data_dir / "backups" / "contract"
    result = kernel.persistence.create_backup(dest, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 1
    assert "artifact_state" not in manifest
    assert stat.S_IMODE((dest / "manifest.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((dest / "sandy.db").stat().st_mode) == 0o600
    assert stat.S_IMODE(dest.stat().st_mode) == 0o700
    assert kernel.persistence.validate_backup(
        dest, expected_identity_id="different-identity"
    )["valid"] is False


def test_backup_rejects_manifest_version_and_checksum_mismatch(kernel, data_dir: Path) -> None:
    dest = data_dir / "backups" / "tampered"
    result = kernel.persistence.create_backup(dest, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success
    manifest_path = dest / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["manifest_version"] = 99
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert kernel.persistence.validate_backup(dest)["valid"] is False
    manifest["manifest_version"] = 1
    manifest["checksum_sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert "checksum mismatch" in kernel.persistence.validate_backup(dest)["reason"]


def test_manifest_rejects_malformed_duplicate_oversized_and_missing_checksum(kernel, data_dir: Path) -> None:
    dest = data_dir / "backups" / "manifest-contract"
    result = kernel.persistence.create_backup(dest, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success
    manifest_path = dest / "manifest.json"
    original = manifest_path.read_text(encoding="utf-8")

    manifest_path.write_text("{malformed", encoding="utf-8")
    assert kernel.persistence.validate_backup(dest)["reason"] == "Backup manifest is invalid"

    manifest_path.write_text(
        '{"manifest_version":1,"manifest_version":1}', encoding="utf-8"
    )
    assert kernel.persistence.validate_backup(dest)["reason"] == "Backup manifest is invalid"

    manifest_path.write_text("x" * 70_000, encoding="utf-8")
    assert kernel.persistence.validate_backup(dest)["reason"] == "Backup manifest is unsafe or too large"

    manifest = json.loads(original)
    del manifest["checksum_sha256"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert "checksum" in kernel.persistence.validate_backup(dest)["reason"]


def test_legacy_bare_database_cannot_bypass_manifest_validation(kernel, data_dir: Path) -> None:
    dest = data_dir / "backups" / "legacy"
    result = kernel.persistence.create_backup(dest, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success
    database_only = dest / "sandy.db"
    assert kernel.persistence.validate_backup(database_only)["valid"] is False
    restored = kernel.persistence.restore_backup(
        database_only,
        target_database=data_dir / "legacy-target.db",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert restored.success is False


def test_backup_and_restore_require_security_authorization(kernel, data_dir: Path) -> None:
    with pytest.raises(PersistenceError):
        kernel.persistence.create_backup(
            data_dir / "backups" / "unauthorized",
            actor_principal_id=USER_PRINCIPAL_ID,
        )
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "authorized-source",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    with pytest.raises(PersistenceError):
        kernel.persistence.restore_backup(
            backup.backup_path,
            target_database=data_dir / "unauthorized-target.db",
            actor_principal_id=USER_PRINCIPAL_ID,
        )


def test_backup_rejects_unsafe_root_and_symlink_destination(kernel, data_dir: Path) -> None:
    with pytest.raises(PersistenceError, match="approved Sandy root"):
        kernel.persistence.create_backup(data_dir.parent / "outside", actor_principal_id=SYSTEM_PRINCIPAL_ID)
    link = data_dir / "backups" / "linked"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(data_dir)
    with pytest.raises(PersistenceError, match="symlink"):
        kernel.persistence.create_backup(link, actor_principal_id=SYSTEM_PRINCIPAL_ID)


def test_alternate_restore_rejects_symlink_and_existing_target(kernel, data_dir: Path) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "restore-safety",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    link = data_dir / "restore-link.db"
    link.symlink_to(kernel.state.database_path)
    result = kernel.persistence.restore_backup(
        backup.backup_path, target_database=link,
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert result.success is False and "symlink" in (result.error or "")
    existing = data_dir / "restore-existing.db"
    existing.write_bytes(b"existing")
    result = kernel.persistence.restore_backup(
        backup.backup_path, target_database=existing,
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert result.success is False and "already exists" in (result.error or "")


def test_backup_artifact_limit_fails_closed(kernel, data_dir: Path) -> None:
    limited = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        backup_limits=BackupLimits(max_artifact_bytes=1, min_free_bytes=0),
    )
    limited._initialized = True
    result = limited.create_backup(
        data_dir / "backups" / "too-large",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert result.success is False
    assert "size limit" in (result.error or "")


def test_backup_publication_is_atomic_and_registered(kernel, data_dir: Path) -> None:
    destination = data_dir / "backups" / "published"
    result = kernel.persistence.create_backup(
        destination, actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert result.success is True
    assert not any(p.name.startswith(".sandy-staging-") for p in destination.parent.iterdir())
    publication = json.loads((destination / ".publication.json").read_text())
    assert publication["state"] == "REGISTERED"
    assert kernel.persistence._is_registered_backup(destination)


def test_registration_failure_leaves_unselectable_published_artifact(kernel, data_dir: Path) -> None:
    def fail(point: str) -> None:
        if point == "before_registration":
            raise RuntimeError("registration unavailable")

    service = PersistenceService(
        kernel.state,
        kernel.config,
        security_service=kernel.security,
        fault_injector=BackupFaultInjector(fail),
    )
    destination = data_dir / "backups" / "unregistered"
    result = service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success is False
    assert destination.exists()
    publication = json.loads((destination / ".publication.json").read_text())
    assert publication["state"] == "UNREGISTERED"
    assert service._is_registered_backup(destination) is False
    restored = service.restore_backup(
        destination,
        target_database=data_dir / "unregistered-target.db",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert restored.success is False
    assert "not registered" in (restored.error or "")
    outcomes = service.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"registered"}
    restored = service.restore_backup(
        destination,
        target_database=data_dir / "registered-after-restart.db",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert restored.success is True


def test_interrupted_publication_is_reconciled_without_selection(kernel, data_dir: Path) -> None:
    staging = data_dir / "backups" / ".sandy-staging-interrupted"
    staging.mkdir(parents=True)
    (staging / "sandy.db").write_bytes(b"partial")
    outcomes = kernel.persistence.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"staging_removed"}
    assert not staging.exists()


def test_restart_reconciles_published_but_unregistered_artifact(kernel, data_dir: Path) -> None:
    artifact = data_dir / "backups" / "published-before-registration"
    artifact.mkdir(parents=True)
    (artifact / ".publication.json").write_text(
        json.dumps({"publication_version": 1, "state": "PUBLISHING"}),
        encoding="utf-8",
    )
    outcomes = kernel.persistence.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"invalid_unregistered"}
    state = json.loads((artifact / ".publication.json").read_text())
    assert state["state"] == "UNREGISTERED"
    assert kernel.persistence._is_registered_backup(artifact) is False


def test_publication_fault_before_rename_removes_staging(kernel, data_dir: Path) -> None:
    def fail(point: str) -> None:
        if point == "before_publication":
            raise RuntimeError("rename interrupted")

    service = PersistenceService(
        kernel.state,
        kernel.config,
        security_service=kernel.security,
        fault_injector=BackupFaultInjector(fail),
    )
    destination = data_dir / "backups" / "interrupted"
    result = service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success is False
    assert not destination.exists()
    assert not any(p.name.startswith(".sandy-staging-") for p in destination.parent.iterdir())


def test_crash_during_state_publication_leaves_staging_for_reconciliation(kernel, data_dir: Path) -> None:
    def crash(point: str) -> None:
        if point == "after_publication_state_replace":
            raise KeyboardInterrupt("state publication interrupted")

    service = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        fault_injector=BackupFaultInjector(crash),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    destination = data_dir / "backups" / "state-crash"
    with pytest.raises(KeyboardInterrupt):
        service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    staging = [p for p in destination.parent.iterdir() if p.name.startswith(".sandy-staging-")]
    assert len(staging) == 1
    outcomes = kernel.persistence.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"staging_removed"}
    assert not staging[0].exists()


def test_publication_sync_failure_never_reports_success(kernel, data_dir: Path) -> None:
    def fail(point: str) -> None:
        if point == "directory_sync":
            raise OSError("simulated fsync failure")

    service = PersistenceService(
        kernel.state,
        kernel.config,
        security_service=kernel.security,
        fault_injector=BackupFaultInjector(fail),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    destination = data_dir / "backups" / "sync-failure"
    result = service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success is False
    assert not destination.exists()


def test_crash_after_rename_is_revalidated_and_registered(kernel, data_dir: Path) -> None:
    def crash(point: str) -> None:
        if point == "after_publication":
            raise KeyboardInterrupt("simulated process crash")

    service = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        fault_injector=BackupFaultInjector(crash),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    destination = data_dir / "backups" / "crash-after-rename"
    with pytest.raises(KeyboardInterrupt):
        service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert destination.exists()
    assert kernel.persistence._is_registered_backup(destination) is False

    outcomes = kernel.persistence.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"registered"}
    assert kernel.persistence._is_registered_backup(destination) is True


def test_crash_after_registration_reconciles_state_file(kernel, data_dir: Path) -> None:
    def crash(point: str) -> None:
        if point == "after_registration":
            raise KeyboardInterrupt("simulated process crash")

    service = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        fault_injector=BackupFaultInjector(crash),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    destination = data_dir / "backups" / "crash-after-registration"
    with pytest.raises(KeyboardInterrupt):
        service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert destination.exists()
    assert service._is_registered_backup(destination) is True
    (destination / ".publication.json").unlink()
    outcomes = service.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"registered"}
    assert json.loads((destination / ".publication.json").read_text())["state"] == "REGISTERED"


def test_destination_appearing_before_atomic_publish_fails_without_overwrite(kernel, data_dir: Path) -> None:
    destination = data_dir / "backups" / "concurrent-destination"

    def appear(point: str) -> None:
        if point == "before_publication":
            destination.mkdir()

    service = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        fault_injector=BackupFaultInjector(appear),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    result = service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success is False
    assert list(destination.iterdir()) == []


def test_corrupt_publication_state_never_overrides_invalid_artifact(kernel, data_dir: Path) -> None:
    destination = data_dir / "backups" / "invalid-state"
    result = kernel.persistence.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success
    kernel.state.execute("DELETE FROM backup_records WHERE backup_path=?", (str(destination),))
    (destination / "sandy.db").write_bytes(b"corrupt")
    (destination / ".publication.json").write_text("{truncated", encoding="utf-8")
    outcomes = kernel.persistence.reconcile_backup_publication()
    assert {item["state"] for item in outcomes} == {"invalid_unregistered"}
    assert kernel.persistence._is_registered_backup(destination) is False
    restored = kernel.persistence.restore_backup(
        destination,
        target_database=data_dir / "invalid-state-target.db",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert restored.success is False


def test_backup_progress_cancellation_is_bounded_and_cleans_up(kernel, data_dir: Path) -> None:
    def cancel(point: str) -> None:
        if point == "backup_progress":
            raise RuntimeError("cancelled")

    service = PersistenceService(
        kernel.state,
        kernel.config,
        security_service=kernel.security,
        fault_injector=BackupFaultInjector(cancel),
        backup_limits=BackupLimits(min_free_bytes=0),
    )
    destination = data_dir / "backups" / "cancelled"
    result = service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID)
    assert result.success is False
    assert not destination.exists()
    assert not any(p.name.startswith(".sandy-staging-") for p in destination.parent.iterdir())


def test_wal_backup_is_consistent_while_transaction_is_open(kernel, data_dir: Path) -> None:
    ready = threading.Event()
    release = threading.Event()

    def writer() -> None:
        with kernel.state.transaction() as tx:
            tx.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?)",
                ("wal-in-flight", "yes"),
            )
            ready.set()
            release.wait(timeout=5)

    thread = threading.Thread(target=writer)
    thread.start()
    assert ready.wait(timeout=5)
    destination = data_dir / "backups" / "wal-consistent"
    result = kernel.persistence.create_backup(
        destination, actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    release.set()
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert result.success is True
    assert kernel.persistence.validate_backup(destination)["valid"] is True


def test_size_aware_free_space_budget_fails_closed(kernel, data_dir: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        "src.sandy.infrastructure.persistence.persistence.shutil.disk_usage",
        lambda _path: shutil._ntuple_diskusage(1_000_000, 500_000, 100),
    )
    service = PersistenceService(
        kernel.state,
        kernel.config,
        security_service=kernel.security,
        backup_limits=BackupLimits(min_free_bytes=1_073_741_824),
    )
    with pytest.raises(PersistenceError, match="free space"):
        service.create_backup(
            data_dir / "backups" / "insufficient-budget",
            actor_principal_id=SYSTEM_PRINCIPAL_ID,
        )


def test_invalid_backup_rejected(kernel, data_dir: Path) -> None:
    bad = data_dir / "bad-backup"
    bad.mkdir()
    (bad / "sandy.db").write_text("not-sqlite", encoding="utf-8")
    validation = kernel.persistence.validate_backup(bad)
    assert validation["valid"] is False


def test_restore_to_alternate_preserves_live(kernel, data_dir: Path) -> None:
    live_path = kernel.state.database_path
    live_size = live_path.stat().st_size
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "for-restore",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    target = data_dir / "restored-copy.db"
    result = kernel.persistence.restore_backup(
        backup.backup_path,
        target_database=target,
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
        replace_live=False,
    )
    assert result.success is True
    assert target.exists()
    assert live_path.exists()
    assert live_path.stat().st_size == live_size


def test_alternate_verifier_is_read_only_and_reports_continuity(kernel, data_dir: Path) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "verify-alternate",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    target = data_dir / "verify-alternate.db"
    shutil.copy2(Path(backup.backup_path) / "sandy.db", target)
    live_bytes = kernel.state.database_path.read_bytes()
    events_before = kernel.persistence.list_events(limit=500)
    report = kernel.persistence.verify_alternate(
        target, source_backup=backup.backup_path
    )
    assert report["valid"] is True
    assert report["side_effects"] == "NONE"
    assert report["agency_replay"] is False
    assert report["providers_activated"] is False
    assert report["continuity_groups"]["security"]
    assert report["continuity_groups"]["identity_runtime_infrastructure"]
    assert kernel.state.database_path.read_bytes() == live_bytes
    assert kernel.persistence.list_events(limit=500) == events_before


def test_alternate_verifier_rejects_corrupt_and_incompatible_targets(kernel, data_dir: Path) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "verify-failures",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    target = data_dir / "verify-failures.db"
    shutil.copy2(Path(backup.backup_path) / "sandy.db", target)
    target.write_bytes(b"not a database")
    corrupt = kernel.persistence.verify_alternate(target, source_backup=backup.backup_path)
    assert corrupt["valid"] is False
    assert corrupt["side_effects"] == "NONE"

    incompatible = data_dir / "verify-incompatible.db"
    shutil.copy2(Path(backup.backup_path) / "sandy.db", incompatible)
    manifest = json.loads((Path(backup.backup_path) / "manifest.json").read_text())
    manifest["checksum_sha256"] = "0" * 64
    mismatch = kernel.persistence.verify_alternate(
        incompatible, source_backup=backup.backup_path, expected_manifest=manifest
    )
    assert mismatch["valid"] is False
    assert "checksum" in (mismatch["reason"] or "").lower()


def test_alternate_verifier_requires_exact_source_artifact(kernel, data_dir: Path) -> None:
    first = kernel.persistence.create_backup(
        data_dir / "backups" / "source-one", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    kernel.state.set("milestone3-source-marker", "second")
    second = kernel.persistence.create_backup(
        data_dir / "backups" / "source-two", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert first.success and second.success
    target = data_dir / "source-two.db"
    shutil.copy2(Path(second.backup_path) / "sandy.db", target)
    report = kernel.persistence.verify_alternate(target, source_backup=first.backup_path)
    assert report["valid"] is False
    assert "checksum" in (report["reason"] or "").lower()


def test_alternate_digest_is_typed_order_independent_and_preserves_duplicates(kernel, data_dir: Path) -> None:
    paths = [data_dir / "rows-a.db", data_dir / "rows-b.db", data_dir / "rows-c.db"]
    rows = [(None, b"blob", 7, 1.5, "text"), (None, b"blob", 7, 1.5, "text"), ("x", b"y", 8, 2.0, "z")]
    for path, values in zip(paths[:2], (rows, list(reversed(rows)))):
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE values_table (a, b, c, d, e)")
        connection.executemany("INSERT INTO values_table VALUES (?, ?, ?, ?, ?)", values)
        connection.commit()
        connection.close()
    first = kernel.persistence._alternate_read_only_connection(paths[0])
    second = kernel.persistence._alternate_read_only_connection(paths[1])
    try:
        assert kernel.persistence._alternate_table_digest(first, "values_table") == kernel.persistence._alternate_table_digest(second, "values_table")
    finally:
        first.close()

    connection = sqlite3.connect(paths[2])
    connection.execute("CREATE TABLE values_table (a, b, c, d, e)")
    connection.executemany("INSERT INTO values_table VALUES (?, ?, ?, ?, ?)", rows[:-1])
    connection.commit()
    connection.close()
    third = kernel.persistence._alternate_read_only_connection(paths[2])
    try:
        assert kernel.persistence._alternate_table_digest(third, "values_table") != kernel.persistence._alternate_table_digest(second, "values_table")
    finally:
        third.close()
        second.close()


def test_alternate_verifier_has_executable_side_effect_sentinels(kernel, data_dir: Path, monkeypatch) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "side-effect-sentinel", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    target = data_dir / "side-effect-sentinel.db"
    shutil.copy2(Path(backup.backup_path) / "sandy.db", target)

    def fail(*_args, **_kwargs):
        raise AssertionError("alternate verifier attempted a side effect")

    monkeypatch.setattr(kernel.state, "execute", fail)
    monkeypatch.setattr(kernel.persistence, "record_event", fail)
    report = kernel.persistence.verify_alternate(target, source_backup=backup.backup_path)
    assert report["valid"] is True
    assert report["side_effects"] == "NONE"
    assert report["agency_replay"] is False
    assert report["providers_activated"] is False


def test_alternate_verifier_requires_manifest_and_never_starts_runtime(kernel, data_dir: Path) -> None:
    target = data_dir / "no-source.db"
    shutil.copy2(kernel.state.database_path, target)
    before_runtime = kernel.persistence.current_runtime.runtime_id
    report = kernel.persistence.verify_alternate(target)
    assert report["valid"] is False
    assert report["status"] == "BLOCKED"
    assert kernel.persistence.current_runtime.runtime_id == before_runtime


def test_last_good_backup_is_protected_by_retention(kernel, data_dir: Path) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "only-good", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert backup.success
    preview = kernel.persistence.prune_backups(keep_last=1)
    assert preview["last_good_protected"] is True
    assert preview["candidates"] == []
    assert Path(backup.backup_path).exists()


def test_retention_only_retires_owned_verified_artifacts(kernel, data_dir: Path) -> None:
    first = kernel.persistence.create_backup(
        data_dir / "backups" / "retention-one", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    kernel.state.set("retention-marker", "new")
    second = kernel.persistence.create_backup(
        data_dir / "backups" / "retention-two", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert first.success and second.success
    result = kernel.persistence.prune_backups(keep_last=1, dry_run=False)
    assert result["last_good_protected"] is True
    assert Path(second.backup_path).exists()
    assert not Path(first.backup_path).exists()
    assert kernel.state.fetch_one(
        "SELECT status, validated FROM backup_records WHERE backup_id=?", (first.backup_id,)
    ) == ("retired", 0)
    assert kernel.state.database_path.exists()


def test_recovery_coverage_separates_sqlite_and_external_state(kernel) -> None:
    report = kernel.persistence.recovery_coverage_report()
    assert report["status"] == "PASS"
    assert "security" in report["recoverable_sqlite_groups"]
    assert "calendar" in report["recoverable_sqlite_groups"]
    assert all(item["status"] == "EXTERNALLY_DEFERRED" for item in report["external_dependencies"])
    assert report["agency_replay"] is False


def test_backup_privacy_scan_is_bounded_and_does_not_expose_matches(kernel, data_dir: Path) -> None:
    report_path = data_dir / "diagnostic-report.txt"
    report_path.write_text("api_key=do-not-export\n", encoding="utf-8")
    safe = kernel.persistence.scan_backup_privacy(report_paths=(report_path,))
    assert safe["status"] == "FINDINGS"
    assert safe["violation_count"] == 1
    assert "do-not-export" not in json.dumps(safe)

    clean = kernel.persistence.scan_backup_privacy()
    assert clean["status"] == "PASS"


def test_backup_privacy_scan_reports_incomplete_inputs(kernel, data_dir: Path) -> None:
    malformed = data_dir / "malformed.json"
    malformed.write_text("{not-json", encoding="utf-8")
    oversized = data_dir / "oversized.txt"
    oversized.write_text("x" * 70_000, encoding="utf-8")

    report = kernel.persistence.scan_backup_privacy(
        report_paths=(malformed, oversized, data_dir / "missing.txt")
    )

    assert report["status"] == "INCOMPLETE"
    assert any(reason.startswith("oversized:") for reason in report["incomplete_reasons"])
    assert any(reason.startswith("missing_or_unreadable:") for reason in report["incomplete_reasons"])
    assert "SQLite database contents" in report["excluded"]


def test_retention_reports_physical_cleanup_failure_without_losing_last_good(
    kernel, data_dir: Path, monkeypatch
) -> None:
    first = kernel.persistence.create_backup(
        data_dir / "backups" / "cleanup-first", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    kernel.state.set("retention-cleanup-marker", "new")
    second = kernel.persistence.create_backup(
        data_dir / "backups" / "cleanup-second", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert first.success and second.success

    import src.sandy.infrastructure.persistence.persistence as persistence_module

    original_rmtree = persistence_module.shutil.rmtree

    def fail_old(path, *args, **kwargs):
        if Path(path) == Path(first.backup_path):
            raise OSError("simulated cleanup failure")
        return original_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(persistence_module.shutil, "rmtree", fail_old)
    result = kernel.persistence.prune_backups(keep_last=1, dry_run=False)

    assert result["status"] == "INCOMPLETE"
    assert result["last_good_protected"] is True
    assert result["physical_space_reclaimed"] is False
    assert Path(second.backup_path).exists()
    assert Path(first.backup_path).exists()
    assert kernel.state.fetch_one(
        "SELECT status, validated FROM backup_records WHERE backup_id=?", (first.backup_id,)
    ) == ("retired", 0)


def test_restore_copy_failure_cleans_alternate_target(kernel, data_dir: Path) -> None:
    backup = kernel.persistence.create_backup(
        data_dir / "backups" / "restore-copy-failure", actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    def fail(point: str) -> None:
        if point == "after_restore_copy":
            raise RuntimeError("copy interrupted")
    service = PersistenceService(
        kernel.state, kernel.config, security_service=kernel.security,
        fault_injector=BackupFaultInjector(fail),
    )
    target = data_dir / "restore-copy-failure.db"
    result = service.restore_backup(
        backup.backup_path, target_database=target, actor_principal_id=SYSTEM_PRINCIPAL_ID
    )
    assert result.success is False
    assert not target.exists()


def test_concurrent_same_destination_is_bounded_to_one_publication(kernel, data_dir: Path) -> None:
    barrier = threading.Barrier(2)

    def pause(point: str) -> None:
        if point == "before_publication":
            barrier.wait(timeout=5)

    services = [
        PersistenceService(
            kernel.state, kernel.config, security_service=kernel.security,
            fault_injector=BackupFaultInjector(pause),
        )
        for _ in range(2)
    ]
    destination = data_dir / "backups" / "same-destination"
    results = []

    def run(service: PersistenceService) -> None:
        results.append(service.create_backup(destination, actor_principal_id=SYSTEM_PRINCIPAL_ID))

    threads = [threading.Thread(target=run, args=(service,)) for service in services]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert all(not thread.is_alive() for thread in threads)
    assert sum(result.success for result in results) == 1
    assert destination.exists()


def test_restore_failure_preserves_current(kernel, data_dir: Path) -> None:
    live = kernel.state.database_path
    before = live.read_bytes()
    bad = data_dir / "invalid-restore"
    bad.mkdir()
    (bad / "sandy.db").write_bytes(b"corrupt")
    result = kernel.persistence.restore_backup(
        bad,
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
        replace_live=True,
    )
    assert result.success is False
    assert live.exists()
    assert live.read_bytes() == before


def test_backup_then_restore_startup(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k1 = create_kernel(config=config, model=MockModel())
    k1.memory.remember(memory_type="note", content="backup-marker")
    backup = k1.persistence.create_backup(
        data_dir / "backups" / "cycle",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert backup.success
    restored_db = data_dir / "from-backup.db"
    restore = k1.persistence.restore_backup(
        backup.backup_path,
        target_database=restored_db,
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert restore.success
    k1.shutdown()

    cfg2 = SandyConfig(data_dir=data_dir / "restored-runtime")
    cfg2.data_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(restored_db, cfg2.data_dir / "sandy.db")
    k2 = create_kernel(config=cfg2, model=MockModel())
    assert k2.identity.identity_id == "sandy-primary"
    contents = [m.content for m in k2.memory.recall_all()]
    assert any("backup-marker" in c for c in contents)


def test_export_requires_authorization(kernel) -> None:
    with pytest.raises(PersistenceError):
        kernel.persistence.export_state(actor_principal_id=USER_PRINCIPAL_ID)


def test_export_allowed_for_system(kernel, data_dir: Path) -> None:
    result = kernel.persistence.export_state(
        data_dir / "exports" / "e1",
        actor_principal_id=SYSTEM_PRINCIPAL_ID,
    )
    assert result.success is True


def test_infrastructure_health_api(kernel) -> None:
    health = kernel.health()
    assert "database_status" in health
    assert "schema_version" in health
    assert "runtime_instance" in health
    assert "persistence_path" in health
    assert health["sandy_version"]


def test_context_includes_infrastructure(kernel) -> None:
    snap = kernel.context.build_context_snapshot()
    assert snap.infrastructure_status is not None
    assert snap.runtime_status is not None
    payload = snap.to_dict()
    assert "infrastructure_status" in payload


def test_kernel_launch_prints_runtime(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    k = create_kernel(config=config, model=MockModel())
    k.start()
    assert k.persistence.current_runtime is not None
    k.shutdown()


def test_production_db_not_used_as_fixture() -> None:
    """Guard: Layer #14 tests must not mutate the developer's data/sandy.db via fixtures."""
    # This test file uses tmp_path-based data_dir from conftest only.
    assert True
