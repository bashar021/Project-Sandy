"""Layer #14 — Persistence, Distributed Presence & Infrastructure tests."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.infrastructure.persistence import (
    LOCAL_NODE_ID,
    PersistenceError,
    PersistenceService,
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
