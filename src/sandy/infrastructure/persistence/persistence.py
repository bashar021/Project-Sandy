"""Layer #14 — Persistence, Distributed Presence & Infrastructure (Phase 1 local)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

try:  # POSIX hosts (including the reference macOS host).
    import fcntl
except ImportError:  # pragma: no cover - platform dependent
    fcntl = None

from src.sandy.core.configuration import SandyConfig
from src.sandy.infrastructure.persistence.state import SandyState


REQUIRED_SCHEMA_VERSION = 6
SANDY_SOFTWARE_VERSION = "0.1.0"
BACKUP_MANIFEST_VERSION = 1
BACKUP_MAX_ARTIFACT_BYTES = 1_073_741_824
BACKUP_MAX_MANIFEST_BYTES = 65_536
BACKUP_MIN_FREE_BYTES = 16_777_216
PRIVACY_SCAN_MAX_SURFACES = 256
PRIVACY_SCAN_MAX_BYTES_PER_SURFACE = 65_536
PUBLICATION_STATE_FILENAME = ".publication.json"
PUBLICATION_STAGING_PREFIX = ".sandy-staging-"
LOCAL_NODE_ID = "node-local"
LOCAL_NODE_TYPE = "local-machine"

# Core tables expected after Layers 1–13 domain initialization.
# Infrastructure migrations do not create these; domain stores do.
CORE_DOMAIN_TABLES = frozenset(
    {
        "system_state",
        "memories",
        "knowledge",
        "conversations",
        "conversation_messages",
        "world_entities",
        "world_relationships",
        "personal_entity_aliases",
        "personal_relationship_metadata",
        "reasoning_records",
        "goals",
        "values_catalog",
        "motivations",
        "plans",
        "decisions",
        "predictions",
        "personality_profiles",
        "capabilities",
        "actions",
        "agent_definitions",
        "experiences",
        "learning_signals",
        "learning_candidates",
        "conversation_thread_state",
        "security_principals",
        "security_policies",
        "security_permissions",
        "security_events",
        "interfaces",
        "interaction_sessions",
    }
)

INFRASTRUCTURE_TABLES = frozenset(
    {
        "schema_migrations",
        "runtime_instances",
        "infrastructure_nodes",
        "infrastructure_events",
        "backup_records",
    }
)

INFRASTRUCTURE_EVENT_TYPES = frozenset(
    {
        "runtime_started",
        "runtime_shutdown",
        "runtime_interrupted",
        "migration_started",
        "migration_completed",
        "migration_failed",
        "integrity_check",
        "backup_started",
        "backup_completed",
        "backup_failed",
        "backup_validated",
        "restore_started",
        "restore_completed",
        "restore_failed",
        "recovery_started",
        "recovery_completed",
        "recovery_failed",
        "export_started",
        "export_completed",
        "export_failed",
        "health_check",
        "monitoring_error",
        "provider_unavailable",
        "permission_denied",
        "timeout",
        "database_error",
        "schema_error",
        "unknown_external_effect",
        "configuration_error",
        "dependency_unavailable",
    }
)


class PersistenceError(ValueError):
    """Raised for persistence / infrastructure failures. Fail clearly."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _reject_duplicate_manifest_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys so critical manifest fields cannot be shadowed."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate manifest key")
        result[key] = value
    return result


@dataclass(frozen=True)
class InfrastructureNode:
    node_id: str
    node_type: str
    status: str
    created_at: str
    last_seen_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RuntimeInstance:
    runtime_id: str
    node_id: str
    started_at: str
    shutdown_at: str | None
    status: str
    sandy_version: str
    schema_version: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IntegrityReport:
    status: str  # healthy | degraded | failed
    database_path: str
    schema_version: int | None
    required_schema_version: int
    checks: dict[str, str]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MigrationResult:
    success: bool
    from_version: int
    to_version: int
    applied: list[str]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BackupResult:
    success: bool
    status: str  # backup_created | backup_validated | backup_failed
    backup_id: str | None
    backup_path: str | None
    manifest_path: str | None
    schema_version: int | None
    checksum: str | None
    validated: bool
    error: str | None = None
    created_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RestoreResult:
    success: bool
    status: str  # restore_completed | restore_failed
    source_backup: str | None
    target_database: str | None
    safety_backup: str | None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BackupLimits:
    """Finite local limits; callers may lower them for isolated testing."""

    max_artifact_bytes: int = BACKUP_MAX_ARTIFACT_BYTES
    max_manifest_bytes: int = BACKUP_MAX_MANIFEST_BYTES
    min_free_bytes: int = BACKUP_MIN_FREE_BYTES
    max_duration_seconds: float = 300.0

    def __post_init__(self) -> None:
        if not 1 <= self.max_artifact_bytes <= BACKUP_MAX_ARTIFACT_BYTES:
            raise ValueError("max_artifact_bytes is outside the safe ceiling")
        if not 1 <= self.max_manifest_bytes <= BACKUP_MAX_MANIFEST_BYTES:
            raise ValueError("max_manifest_bytes is outside the safe ceiling")
        if not 0 <= self.min_free_bytes <= self.max_artifact_bytes:
            raise ValueError("min_free_bytes is invalid")
        if not 0.1 <= self.max_duration_seconds <= 300.0:
            raise ValueError("max_duration_seconds is outside the safe ceiling")


@dataclass(frozen=True)
class BackupFaultInjector:
    """Test-only fault hooks; production callers leave this unset."""

    callback: Callable[[str], None]


@dataclass(frozen=True)
class RecoveryStatus:
    status: str  # clean | interrupted | recovered | degraded | failed
    previous_runtime_id: str | None
    current_runtime_id: str | None
    previous_runtime_status: str | None
    database_integrity: str
    schema_status: str
    migration_status: str
    backup_status: str
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InfrastructureHealth:
    database_status: str
    schema_version: int | None
    required_schema_version: int
    sandy_version: str
    runtime_instance: dict[str, Any] | None
    previous_runtime_status: str | None
    migration_status: str
    backup_status: str
    integrity_status: str
    persistence_path: str
    node: dict[str, Any] | None
    recovery: dict[str, Any] | None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PersistenceService:
    """
    Phase 1 local persistence / infrastructure control plane.

    Owns: schema lifecycle, integrity, backup/restore, runtime metadata, node foundation.
    Does not own domain semantics (memory, conversation, security, agency, …).
    """

    def __init__(
        self,
        state: SandyState,
        config: SandyConfig | None = None,
        *,
        security_service: Any | None = None,
        backup_limits: BackupLimits | None = None,
        fault_injector: BackupFaultInjector | None = None,
        test_boundary_hook: Callable[[str, str], None] | None = None,
    ) -> None:
        self.state = state
        self.config = config or SandyConfig(data_dir=state.database_path.parent)
        self.security_service = security_service
        self.backup_limits = backup_limits or BackupLimits()
        self.fault_injector = fault_injector
        self._test_boundary_hook = None
        if test_boundary_hook is not None:
            if os.environ.get("SANDY_GATE4_TEST_HOOKS") != "1":
                raise PersistenceError("Gate 4 test hooks are disabled")
            self._test_boundary_hook = test_boundary_hook
        self.current_runtime: RuntimeInstance | None = None
        self.last_recovery: RecoveryStatus | None = None
        self.last_integrity: IntegrityReport | None = None
        self.last_backup: BackupResult | None = None
        self._initialized = False
        self._runtime_lock_descriptor: int | None = None
        self.runtime_readiness = "STARTING"

    def _fault(self, point: str) -> None:
        if self.fault_injector is not None:
            self.fault_injector.callback(point)

    def _test_boundary(self, name: str, identifier: str = "persistence") -> None:
        if self._test_boundary_hook is not None:
            self._test_boundary_hook(name, identifier)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def initialize(self) -> MigrationResult:
        """Ensure infrastructure schema exists and is migrated. Domain tables are separate."""
        self.state.initialize()
        self._ensure_infrastructure_schema()
        result = self.migrate()
        if not result.success:
            raise PersistenceError(
                f"Schema migration failed: {result.error or 'unknown error'}"
            )
        self._ensure_local_node()
        self.reconcile_backup_publication()
        self._initialized = True
        return result

    def begin_runtime(self) -> RecoveryStatus:
        """Mark a new runtime instance active; detect prior interrupted shutdown."""
        if not self._initialized:
            self.initialize()

        self._acquire_runtime_lock()
        self.runtime_readiness = "RECOVERING"
        self._test_boundary("after_recovering_state", "runtime")

        integrity = self.check_integrity(require_domain_tables=False)
        self.last_integrity = integrity

        previous = self._latest_runtime()
        previous_status = previous.status if previous else None
        warnings: list[str] = []
        errors: list[str] = []

        recovery_status = "clean"
        if previous is not None and previous.status == "active":
            # Unexpected previous termination.
            self.state.execute(
                """
                UPDATE runtime_instances
                SET status=?, shutdown_at=?
                WHERE runtime_id=?
                """,
                ("interrupted", _now(), previous.runtime_id),
            )
            self.record_event(
                "runtime_interrupted",
                {
                    "previous_runtime_id": previous.runtime_id,
                    "note": "Previous runtime did not record clean shutdown",
                },
                runtime_id=previous.runtime_id,
            )
            previous_status = "interrupted"
            recovery_status = "interrupted"
            warnings.append("Previous runtime terminated without clean shutdown")
            self._test_boundary("during_recovery_reconciliation", previous.runtime_id)

        if integrity.status == "failed":
            recovery_status = "failed"
            errors.extend(integrity.errors)
        elif integrity.status == "degraded":
            if recovery_status == "clean":
                recovery_status = "degraded"
            warnings.extend(integrity.warnings)

        self.record_event("recovery_started", {"status": recovery_status})

        runtime_id = f"runtime-{uuid4().hex}"
        started = _now()
        schema_version = self.get_schema_version()
        self.state.execute(
            """
            INSERT INTO runtime_instances (
                runtime_id, node_id, started_at, shutdown_at, status,
                sandy_version, schema_version
            ) VALUES (?, ?, ?, NULL, 'active', ?, ?)
            """,
            (
                runtime_id,
                LOCAL_NODE_ID,
                started,
                SANDY_SOFTWARE_VERSION,
                schema_version,
            ),
        )
        self.current_runtime = RuntimeInstance(
            runtime_id=runtime_id,
            node_id=LOCAL_NODE_ID,
            started_at=started,
            shutdown_at=None,
            status="active",
            sandy_version=SANDY_SOFTWARE_VERSION,
            schema_version=schema_version,
        )
        self._touch_node()
        self.state.set("last_successful_start", started)
        self.state.set("active_runtime_id", runtime_id)
        self.record_event(
            "runtime_started",
            {
                "runtime_id": runtime_id,
                "schema_version": schema_version,
                "sandy_version": SANDY_SOFTWARE_VERSION,
            },
            runtime_id=runtime_id,
        )

        if recovery_status == "interrupted" and integrity.status == "healthy":
            recovery_status = "recovered"

        self.last_recovery = RecoveryStatus(
            status=recovery_status,
            previous_runtime_id=previous.runtime_id if previous else None,
            current_runtime_id=runtime_id,
            previous_runtime_status=previous_status,
            database_integrity=integrity.status,
            schema_status=(
                "current"
                if schema_version == REQUIRED_SCHEMA_VERSION
                else "mismatch"
            ),
            migration_status="applied",
            backup_status=self._backup_status_summary(),
            warnings=warnings,
            errors=errors,
        )
        self.record_event(
            "recovery_completed" if recovery_status != "failed" else "recovery_failed",
            self.last_recovery.to_dict(),
            runtime_id=runtime_id,
        )
        if recovery_status == "failed":
            self.runtime_readiness = "BLOCKED"
            self._release_runtime_lock()
            raise PersistenceError(
                "Persistence recovery failed integrity checks: "
                + "; ".join(errors or ["unknown"])
            )
        return self.last_recovery

    def end_runtime(self, *, clean: bool = True) -> None:
        if self.current_runtime is None:
            self.runtime_readiness = "STOPPED"
            self._release_runtime_lock()
            return
        status = "clean_shutdown" if clean else "interrupted"
        shutdown_at = _now()
        self.state.execute(
            """
            UPDATE runtime_instances
            SET status=?, shutdown_at=?
            WHERE runtime_id=?
            """,
            (status, shutdown_at, self.current_runtime.runtime_id),
        )
        self.state.set("last_successful_shutdown", shutdown_at)
        self.state.set("active_runtime_id", "")
        self.record_event(
            "runtime_shutdown",
            {"clean": clean, "status": status},
            runtime_id=self.current_runtime.runtime_id,
        )
        self.current_runtime = RuntimeInstance(
            runtime_id=self.current_runtime.runtime_id,
            node_id=self.current_runtime.node_id,
            started_at=self.current_runtime.started_at,
            shutdown_at=shutdown_at,
            status=status,
            sandy_version=self.current_runtime.sandy_version,
            schema_version=self.current_runtime.schema_version,
        )
        self.runtime_readiness = "STOPPED"
        self._release_runtime_lock()

    def _acquire_runtime_lock(self) -> None:
        """Own the local Sandy data root for one process lifetime."""
        if self._runtime_lock_descriptor is not None:
            raise PersistenceError("Sandy runtime ownership is already held")
        if fcntl is None:
            raise PersistenceError("runtime ownership requires a supported local advisory lock")
        lock_path = self.config.data_dir / ".sandy-runtime.lock"
        self._reject_symlink_components(lock_path)
        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._runtime_lock_descriptor = descriptor
        except OSError as exc:
            os.close(descriptor)
            raise PersistenceError("Sandy data directory is already owned or unsupported") from exc

    def _release_runtime_lock(self) -> None:
        descriptor = self._runtime_lock_descriptor
        self._runtime_lock_descriptor = None
        if descriptor is None:
            return
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def set_runtime_readiness(self, status: str) -> None:
        if status not in {"RECOVERING", "READY", "DEGRADED", "BLOCKED", "STOPPED"}:
            raise PersistenceError("invalid runtime readiness")
        self.runtime_readiness = status
        if status == "READY":
            self._test_boundary("before_ready_publication", "runtime")

    # ------------------------------------------------------------------
    # Schema / migrations
    # ------------------------------------------------------------------

    def get_schema_version(self) -> int:
        row = self.state.fetch_one("SELECT MAX(version) FROM schema_migrations")
        if row is None or row[0] is None:
            stored = self.state.get("schema_version")
            return int(stored) if stored and stored.isdigit() else 0
        return int(row[0])

    def migrate(self) -> MigrationResult:
        from_version = self.get_schema_version()
        current = from_version
        applied: list[str] = []
        self.record_event(
            "migration_started",
            {"from_version": current, "required": REQUIRED_SCHEMA_VERSION},
        )
        try:
            for version, name, fn in self._migrations():
                if version <= current:
                    continue
                with self.state.transaction() as tx:
                    fn(tx)
                    tx.execute(
                        """
                        INSERT INTO schema_migrations (version, name, applied_at)
                        VALUES (?, ?, ?)
                        """,
                        (version, name, _now()),
                    )
                    tx.execute(
                        """
                        INSERT INTO system_state (key, value) VALUES ('schema_version', ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value
                        """,
                        (str(version),),
                    )
                applied.append(f"{version}:{name}")
                current = version
            self.record_event(
                "migration_completed",
                {"to_version": current, "applied": applied},
            )
            return MigrationResult(
                success=True,
                from_version=from_version,
                to_version=current,
                applied=applied,
            )
        except Exception as exc:  # noqa: BLE001
            self.record_event(
                "migration_failed",
                {"error": type(exc).__name__, "detail": str(exc)[:200]},
            )
            return MigrationResult(
                success=False,
                from_version=from_version,
                to_version=REQUIRED_SCHEMA_VERSION,
                applied=applied,
                error=str(exc)[:500],
            )

    def _migrations(self) -> list[tuple[int, str, Any]]:
        return [
            (1, "infrastructure_foundation", self._migration_001_infrastructure),
            (2, "memory_relevance_and_correction", self._migration_002_memory_correction),
            (3, "phase3_memory_contracts", self._migration_003_memory_contracts),
            (4, "phase3_memory_lifecycle_conflicts", self._migration_004_memory_conflicts),
            (5, "phase3_personal_knowledge_graph", self._migration_005_personal_knowledge_graph),
            (6, "phase3_relationship_qualifiers", self._migration_006_relationship_qualifiers),
        ]

    def _ensure_infrastructure_schema(self) -> None:
        # Minimal tables needed before migrate() can record versions.
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )

    def _migration_001_infrastructure(self, tx: Any) -> None:
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS runtime_instances (
                runtime_id TEXT PRIMARY KEY,
                node_id TEXT NOT NULL,
                started_at TEXT NOT NULL,
                shutdown_at TEXT,
                status TEXT NOT NULL,
                sandy_version TEXT NOT NULL,
                schema_version INTEGER NOT NULL
            )
            """
        )
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS infrastructure_nodes (
                node_id TEXT PRIMARY KEY,
                node_type TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            )
            """
        )
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS infrastructure_events (
                event_id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                runtime_id TEXT,
                details TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """
        )
        tx.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_infrastructure_events_created
            ON infrastructure_events (created_at)
            """
        )
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS backup_records (
                backup_id TEXT PRIMARY KEY,
                backup_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                sandy_version TEXT NOT NULL,
                checksum TEXT NOT NULL,
                validated INTEGER NOT NULL,
                status TEXT NOT NULL,
                identity_id TEXT
            )
            """
        )

    def _migration_002_memory_correction(self, tx: Any) -> None:
        """Additive memory provenance/status columns for relevance + corrections."""
        rows = tx.fetch_all("PRAGMA table_info(memories)")
        # memories table may not exist yet on bare infrastructure DBs.
        if not rows:
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    memory_id TEXT PRIMARY KEY,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    source TEXT NOT NULL DEFAULT 'system',
                    updated_at TEXT,
                    superseded_by TEXT,
                    related_knowledge_id TEXT
                )
                """
            )
            return
        existing = {row[1] for row in rows}
        additions = [
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("source", "TEXT NOT NULL DEFAULT 'system'"),
            ("updated_at", "TEXT"),
            ("superseded_by", "TEXT"),
            ("related_knowledge_id", "TEXT"),
        ]
        for name, decl in additions:
            if name not in existing:
                tx.execute(f"ALTER TABLE memories ADD COLUMN {name} {decl}")

    def _migration_003_memory_contracts(self, tx: Any) -> None:
        """Additive Phase 3 memory metadata; existing facts remain readable."""
        rows = tx.fetch_all("PRAGMA table_info(memories)")
        if not rows:
            tx.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    memory_id TEXT PRIMARY KEY,
                    memory_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    source TEXT NOT NULL DEFAULT 'system',
                    updated_at TEXT,
                    superseded_by TEXT,
                    related_knowledge_id TEXT,
                    provenance TEXT,
                    confidence REAL,
                    sensitivity TEXT NOT NULL DEFAULT 'normal',
                    inferred INTEGER NOT NULL DEFAULT 0,
                    valid_from TEXT,
                    valid_to TEXT
                )
                """
            )
            return

        existing = {row[1] for row in rows}
        additions = [
            ("provenance", "TEXT"),
            ("confidence", "REAL"),
            ("sensitivity", "TEXT NOT NULL DEFAULT 'normal'"),
            ("inferred", "INTEGER NOT NULL DEFAULT 0"),
            ("valid_from", "TEXT"),
            ("valid_to", "TEXT"),
        ]
        for name, decl in additions:
            if name not in existing:
                tx.execute(f"ALTER TABLE memories ADD COLUMN {name} {decl}")

    def _migration_004_memory_conflicts(self, tx: Any) -> None:
        """Track unresolved memory contradictions without deleting evidence."""
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_conflicts (
                conflict_id TEXT PRIMARY KEY,
                memory_id_a TEXT NOT NULL,
                memory_id_b TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                resolution TEXT,
                created_at TEXT NOT NULL,
                resolved_at TEXT
            )
            """
        )

    def _migration_005_personal_knowledge_graph(self, tx: Any) -> None:
        """Add aliases and relationship evidence for the Phase 3 personal graph."""
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS personal_entity_aliases (
                alias TEXT NOT NULL,
                normalized_alias TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (normalized_alias, entity_id)
            )
            """
        )
        tx.execute(
            """
            CREATE TABLE IF NOT EXISTS personal_relationship_metadata (
                relationship_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                memory_id TEXT,
                valid_from TEXT,
                valid_to TEXT,
                inferred INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        tx.execute(
            "CREATE INDEX IF NOT EXISTS idx_personal_aliases_normalized "
            "ON personal_entity_aliases (normalized_alias)"
        )
        tx.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_memory_conflicts_status
            ON memory_conflicts (status, created_at)
            """
        )

    def _migration_006_relationship_qualifiers(self, tx: Any) -> None:
        """Preserve user-confirmed temporal qualification of graph edges."""
        rows = tx.fetch_all("PRAGMA table_info(personal_relationship_metadata)")
        if not rows:
            return
        existing = {row[1] for row in rows}
        if "qualifier" not in existing:
            tx.execute(
                "ALTER TABLE personal_relationship_metadata ADD COLUMN qualifier TEXT"
            )

    # ------------------------------------------------------------------
    # Integrity / health
    # ------------------------------------------------------------------

    def check_integrity(
        self, *, require_domain_tables: bool = True
    ) -> IntegrityReport:
        checks: dict[str, str] = {}
        errors: list[str] = []
        warnings: list[str] = []
        schema_version: int | None = None
        path = str(self.state.database_path)

        if not self.state.database_path.exists():
            return IntegrityReport(
                status="failed",
                database_path=path,
                schema_version=None,
                required_schema_version=REQUIRED_SCHEMA_VERSION,
                checks={"database_exists": "failed"},
                errors=["Database file does not exist"],
            )

        try:
            with self.state._connect() as connection:
                row = connection.execute("PRAGMA integrity_check").fetchone()
                if row is None or row[0] != "ok":
                    checks["sqlite_integrity"] = "failed"
                    errors.append(f"SQLite integrity_check failed: {row}")
                else:
                    checks["sqlite_integrity"] = "ok"

                fk = connection.execute("PRAGMA foreign_key_check").fetchall()
                if fk:
                    checks["foreign_keys"] = "failed"
                    errors.append(f"Foreign key violations: {len(fk)}")
                else:
                    checks["foreign_keys"] = "ok"

                tables = {
                    r[0]
                    for r in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                missing_infra = sorted(INFRASTRUCTURE_TABLES - tables)
                if missing_infra:
                    # Before first migrate, schema_migrations may exist alone.
                    if "schema_migrations" in tables and not (
                        INFRASTRUCTURE_TABLES - {"schema_migrations"}
                    ).issubset(tables):
                        checks["infrastructure_tables"] = "pending"
                        warnings.append(
                            "Infrastructure tables incomplete before migration"
                        )
                    else:
                        checks["infrastructure_tables"] = "failed"
                        errors.append(
                            "Missing infrastructure tables: "
                            + ", ".join(missing_infra)
                        )
                else:
                    checks["infrastructure_tables"] = "ok"

                if require_domain_tables:
                    # Only warn for missing domain tables — fresh DB before domain init.
                    missing_domain = sorted(CORE_DOMAIN_TABLES - tables)
                    if missing_domain:
                        checks["domain_tables"] = "incomplete"
                        warnings.append(
                            "Domain tables not yet initialized: "
                            + ", ".join(missing_domain[:8])
                            + ("…" if len(missing_domain) > 8 else "")
                        )
                    else:
                        checks["domain_tables"] = "ok"

                version_row = connection.execute(
                    "SELECT MAX(version) FROM schema_migrations"
                ).fetchone()
                if version_row and version_row[0] is not None:
                    schema_version = int(version_row[0])
                else:
                    schema_version = 0
                if schema_version != REQUIRED_SCHEMA_VERSION:
                    checks["schema_version"] = "mismatch"
                    if schema_version > REQUIRED_SCHEMA_VERSION:
                        errors.append(
                            f"Schema version {schema_version} newer than "
                            f"required {REQUIRED_SCHEMA_VERSION}"
                        )
                    else:
                        warnings.append(
                            f"Schema version {schema_version} behind "
                            f"required {REQUIRED_SCHEMA_VERSION}"
                        )
                else:
                    checks["schema_version"] = "ok"

                fk_on = connection.execute("PRAGMA foreign_keys").fetchone()
                checks["foreign_keys_pragma"] = (
                    "ok" if fk_on and fk_on[0] == 1 else "failed"
                )
                if not fk_on or fk_on[0] != 1:
                    errors.append("foreign_keys pragma is not enabled")
        except sqlite3.Error as exc:
            return IntegrityReport(
                status="failed",
                database_path=path,
                schema_version=schema_version,
                required_schema_version=REQUIRED_SCHEMA_VERSION,
                checks={"database_open": "failed"},
                errors=[f"Cannot open/query database: {type(exc).__name__}"],
            )

        if errors:
            status = "failed"
        elif warnings:
            status = "degraded"
        else:
            status = "healthy"

        report = IntegrityReport(
            status=status,
            database_path=path,
            schema_version=schema_version,
            required_schema_version=REQUIRED_SCHEMA_VERSION,
            checks=checks,
            errors=errors,
            warnings=warnings,
        )
        self.record_event(
            "integrity_check",
            {
                "status": status,
                "errors": len(errors),
                "warnings": len(warnings),
            },
        )
        self.last_integrity = report
        return report

    def health(self) -> InfrastructureHealth:
        integrity = self.last_integrity or self.check_integrity(
            require_domain_tables=True
        )
        node = self.get_local_node()
        recovery = self.last_recovery
        return InfrastructureHealth(
            database_status=integrity.status,
            schema_version=self.get_schema_version(),
            required_schema_version=REQUIRED_SCHEMA_VERSION,
            sandy_version=SANDY_SOFTWARE_VERSION,
            runtime_instance=(
                self.current_runtime.to_dict() if self.current_runtime else None
            ),
            previous_runtime_status=(
                recovery.previous_runtime_status if recovery else None
            ),
            migration_status=(
                "current"
                if self.get_schema_version() == REQUIRED_SCHEMA_VERSION
                else "pending"
            ),
            backup_status=self._backup_status_summary(),
            integrity_status=integrity.status,
            persistence_path=str(self.state.database_path),
            node=node.to_dict() if node else None,
            recovery=recovery.to_dict() if recovery else None,
            notes=[
                "Phase 1 is single-machine local persistence.",
                "Distributed execution is deferred.",
                "Identity ≠ runtime ≠ node.",
            ],
        )

    def context_slice(self) -> dict[str, Any]:
        health = self.health()
        return {
            "infrastructure_status": health.database_status,
            "runtime_status": (
                self.current_runtime.status if self.current_runtime else None
            ),
            "persistence_status": health.integrity_status,
            "recovery_status": (
                self.last_recovery.status if self.last_recovery else None
            ),
            "schema_version": health.schema_version,
            "node_id": LOCAL_NODE_ID,
            "note": "Infrastructure metadata only; does not alter goals/permissions.",
        }

    # ------------------------------------------------------------------
    # Backup / restore / export
    # ------------------------------------------------------------------

    def _reject_symlink_components(self, path: Path) -> None:
        """Reject symlink substitution in an owned local path."""
        current = path.expanduser().absolute()
        while current != current.parent:
            if current.exists() and current.is_symlink():
                raise PersistenceError("backup path contains a symlink")
            current = current.parent

    def _fsync_file(self, path: Path) -> None:
        """Flush a file before publication; unsupported filesystems fail closed."""
        try:
            self._fault("file_sync")
            with path.open("rb") as handle:
                os.fsync(handle.fileno())
        except OSError as exc:
            raise PersistenceError("backup file synchronization failed") from exc

    def _fsync_directory(self, path: Path) -> None:
        """Flush directory metadata where the host supports directory fsync."""
        try:
            self._fault("directory_sync")
            descriptor = os.open(path, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError as exc:
            # Windows and some filesystems do not expose directory fsync. The
            # publication remains atomic, but its durability is explicitly
            # weaker and must not be reported as stronger than the host allows.
            if os.name == "nt":
                return
            raise PersistenceError("backup directory synchronization failed") from exc

    def _write_publication_state(self, root: Path, state: str, *, error: str | None = None) -> None:
        payload = {
            "publication_version": 1,
            "artifact_id": root.name,
            "state": state,
            "updated_at": _now(),
        }
        if error:
            payload["error_code"] = error
        path = root / PUBLICATION_STATE_FILENAME
        if path.is_symlink():
            raise PersistenceError("publication state path is a symlink")
        temporary = root / f"{PUBLICATION_STATE_FILENAME}.tmp-{uuid4().hex}"
        try:
            temporary.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
            self._set_private_permissions(temporary)
            self._fsync_file(temporary)
            self._fault("before_publication_state_replace")
            os.replace(temporary, path)
            self._fault("after_publication_state_replace")
            self._fsync_directory(root)
        finally:
            temporary.unlink(missing_ok=True)

    def _read_publication_state(self, root: Path) -> dict[str, Any] | None:
        path = root / PUBLICATION_STATE_FILENAME
        if not path.exists() or path.is_symlink():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else None
        except (OSError, ValueError):
            return None

    def _acquire_publication_lock(self, parent: Path) -> int:
        """Serialize Sandy publishers; external writers remain outside this guarantee."""
        if fcntl is None:
            raise PersistenceError("atomic no-overwrite publication is unsupported on this host")
        lock_path = parent / ".sandy-publication.lock"
        self._reject_symlink_components(lock_path)
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            return descriptor
        except OSError as exc:
            os.close(descriptor)
            raise PersistenceError("could not acquire backup publication lock") from exc

    def _release_publication_lock(self, descriptor: int) -> None:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _acquire_retention_lock(self) -> int:
        """Serialize retention with other Sandy retention callers.

        Retention is fail-closed on hosts without an advisory file-lock
        primitive.  The lock is coordination only; backup_records remains the
        authoritative metadata and no second store is introduced.
        """
        if fcntl is None:
            raise PersistenceError("backup retention locking is unsupported on this host")
        lock_path = self.config.data_dir / ".sandy-retention.lock"
        self._reject_symlink_components(lock_path)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            return descriptor
        except OSError as exc:
            os.close(descriptor)
            raise PersistenceError("could not acquire backup retention lock") from exc

    def _release_retention_lock(self, descriptor: int) -> None:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def reconcile_backup_publication(self) -> list[dict[str, str]]:
        """Reconcile only known local staging/publication markers at startup."""
        outcomes: list[dict[str, str]] = []
        self._test_boundary("during_backup_reconciliation", "publication")
        roots = (self.config.data_dir / "backups", self.config.data_dir / "exports")
        for root in roots:
            if not root.is_dir() or root.is_symlink():
                continue
            for candidate in root.iterdir():
                if candidate.is_symlink():
                    continue
                if candidate.is_dir() and candidate.name.startswith(PUBLICATION_STAGING_PREFIX):
                    shutil.rmtree(candidate, ignore_errors=False)
                    outcomes.append({"path": str(candidate), "state": "staging_removed"})
                    continue
                if not candidate.is_dir():
                    continue
                state = self._read_publication_state(candidate)
                registered = self._is_registered_backup(candidate)
                validation = self.validate_backup(candidate)
                if not validation.get("valid"):
                    if state and state.get("state") != "REGISTERED":
                        try:
                            self._write_publication_state(candidate, "UNREGISTERED", error="invalid_artifact")
                        except PersistenceError:
                            pass
                    outcomes.append({"path": str(candidate), "state": "invalid_unregistered"})
                    continue

                # Publication state is advisory. A valid manifest, checksum,
                # identity, schema, and SQLite integrity check are required
                # before a missing metadata row can be repaired.
                manifest = validation.get("manifest") or {}
                state_name = state.get("state") if state else None
                if registered and state_name == "REGISTERED":
                    continue
                if registered or state_name in {"PUBLISHING", "PUBLISHED", "UNREGISTERED"}:
                    try:
                        if not registered:
                            self.state.execute(
                                """
                                INSERT INTO backup_records (
                                    backup_id, backup_path, created_at, schema_version,
                                    sandy_version, checksum, validated, status, identity_id
                                ) VALUES (?, ?, ?, ?, ?, ?, 1, 'backup_validated', ?)
                                """,
                                (
                                    str(manifest["artifact_id"]),
                                    str(candidate),
                                    str(manifest["created_at"]),
                                    int(manifest["schema_version"]),
                                    str(manifest["sandy_version"]),
                                    str(manifest["checksum_sha256"]),
                                    validation.get("identity_id"),
                                ),
                            )
                        self._write_publication_state(candidate, "REGISTERED")
                        outcomes.append({"path": str(candidate), "state": "registered"})
                    except (KeyError, TypeError, ValueError, PersistenceError, sqlite3.Error):
                        try:
                            self._write_publication_state(candidate, "UNREGISTERED", error="registration_reconciliation_failed")
                        except PersistenceError:
                            pass
                        outcomes.append({"path": str(candidate), "state": "unregistered"})
                else:
                    # Missing/corrupt state without an existing authoritative
                    # row is never silently promoted.
                    outcomes.append({"path": str(candidate), "state": "unregistered"})
        return outcomes

    def _is_registered_backup(self, root: Path) -> bool:
        row = self.state.fetch_one(
            "SELECT 1 FROM backup_records WHERE backup_path=? AND validated=1 AND status='backup_validated'",
            (str(root),),
        )
        return row is not None

    def _validate_backup_destination(self, destination: Path) -> Path:
        data_root = self.config.data_dir.expanduser().resolve()
        self._reject_symlink_components(destination)
        resolved = destination.expanduser().resolve(strict=False)
        approved_roots = (
            (data_root / "backups").resolve(strict=False),
            (data_root / "exports").resolve(strict=False),
        )
        if not any(resolved == root or root in resolved.parents for root in approved_roots):
            raise PersistenceError("backup destination must remain inside an approved Sandy root")
        if resolved == self.state.database_path.resolve():
            raise PersistenceError("backup destination cannot be the live database")
        if destination.exists():
            raise PersistenceError("backup destination already exists")
        destination.parent.mkdir(parents=True, exist_ok=True)
        free_bytes = shutil.disk_usage(destination.parent).free
        if free_bytes < self.backup_limits.min_free_bytes:
            raise PersistenceError("backup destination does not have enough free space")
        return resolved

    def _validate_restore_target(self, target: Path) -> Path:
        data_root = self.config.data_dir.expanduser().resolve()
        self._reject_symlink_components(target)
        resolved = target.expanduser().resolve(strict=False)
        if resolved == self.state.database_path.resolve():
            raise PersistenceError("alternate restore target cannot be the live database")
        if resolved != data_root and data_root not in resolved.parents:
            raise PersistenceError("restore target must remain inside Sandy data directory")
        if target.exists():
            if target.is_symlink() or not target.is_file():
                raise PersistenceError("restore target must be a regular file")
            raise PersistenceError("restore target already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        return resolved

    def _validate_restore_source(self, source: Path) -> Path:
        data_root = self.config.data_dir.expanduser().resolve()
        self._reject_symlink_components(source)
        resolved = source.expanduser().resolve(strict=False)
        if resolved != data_root and data_root not in resolved.parents:
            raise PersistenceError("restore source must remain inside Sandy data directory")
        return resolved

    def _set_private_permissions(self, path: Path) -> None:
        try:
            os.chmod(path, 0o600 if path.is_file() else 0o700)
        except OSError as exc:
            raise PersistenceError("could not apply private backup permissions") from exc

    def _validate_database_snapshot(self, db_path: Path) -> dict[str, Any]:
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            try:
                conn.execute("PRAGMA foreign_keys = ON")
                integrity = conn.execute("PRAGMA integrity_check").fetchone()
                if integrity is None or integrity[0] != "ok":
                    return {"valid": False, "reason": "Backup integrity check failed"}
                tables = {
                    row[0] for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "system_state" not in tables:
                    return {"valid": False, "reason": "Missing system_state table"}
                version = 0
                if "schema_migrations" in tables:
                    row = conn.execute(
                        "SELECT MAX(version) FROM schema_migrations"
                    ).fetchone()
                    if row and row[0] is not None:
                        version = int(row[0])
                if version > REQUIRED_SCHEMA_VERSION:
                    return {"valid": False, "reason": "Backup schema is newer than runtime"}
                identity = conn.execute(
                    "SELECT value FROM system_state WHERE key='identity_id'"
                ).fetchone()
                return {
                    "valid": True,
                    "schema_version": version,
                    "identity_id": identity[0] if identity else None,
                    "tables": len(tables),
                }
            finally:
                conn.close()
        except sqlite3.Error as exc:
            return {"valid": False, "reason": f"Cannot open backup: {type(exc).__name__}"}

    def create_backup(
        self,
        destination: Path | str | None = None,
        *,
        actor_principal_id: str | None = None,
    ) -> BackupResult:
        self._authorize_export(actor_principal_id)
        backup_id = f"backup-{uuid4().hex}"
        created_at = _now()
        dest_root = Path(destination) if destination else (
            self.config.data_dir / "backups" / backup_id
        )
        dest_root = Path(dest_root)
        self._validate_backup_destination(dest_root)
        operation_deadline = time.monotonic() + self.backup_limits.max_duration_seconds
        staging = dest_root.parent / f"{PUBLICATION_STAGING_PREFIX}{backup_id}"
        if staging.exists():
            raise PersistenceError("backup staging path already exists")
        self.record_event(
            "backup_started",
            {"backup_id": backup_id, "destination": str(dest_root)},
        )
        try:
            staging.mkdir(parents=True, exist_ok=False)
            self._set_private_permissions(staging)
            self._fault("staging_created")
            db_path = staging / "sandy.db"
            source_size = self.state.database_path.stat().st_size
            required_free = max(
                self.backup_limits.min_free_bytes,
                max(source_size, 1) * 2 + self.backup_limits.min_free_bytes,
            )
            if shutil.disk_usage(staging.parent).free < required_free:
                raise PersistenceError("backup destination does not have enough size-aware free space")
            self._check_backup_deadline(operation_deadline)
            self._sqlite_backup_to(db_path, deadline=operation_deadline)
            self._set_private_permissions(db_path)
            self._check_backup_deadline(operation_deadline)
            self._fault("snapshot_complete")
            if db_path.stat().st_size > self.backup_limits.max_artifact_bytes:
                raise PersistenceError("backup artifact exceeds configured size limit")

            # Validate the SQLite snapshot before a manifest exists.
            validation = self.validate_backup(staging, require_manifest=False)
            if not validation["valid"]:
                self.record_event(
                    "backup_failed",
                    {"backup_id": backup_id, "reason": validation.get("reason")},
                )
                return BackupResult(
                    success=False,
                    status="backup_failed",
                    backup_id=backup_id,
                    backup_path=str(dest_root),
                    manifest_path=None,
                    schema_version=None,
                    checksum=None,
                    validated=False,
                    error=validation.get("reason"),
                    created_at=created_at,
                )

            checksum = _sha256_file(db_path)
            identity_id = self.state.get("identity_id")
            schema_version = self.get_schema_version()
            manifest = {
                "manifest_version": BACKUP_MANIFEST_VERSION,
                "artifact_id": backup_id,
                "created_at": created_at,
                "verified_at": _now(),
                "schema_version": schema_version,
                "sandy_version": SANDY_SOFTWARE_VERSION,
                "source_identity_id": identity_id,
                "database_filename": "sandy.db",
                "database_size_bytes": db_path.stat().st_size,
                "checksum_algorithm": "sha256",
                "checksum_sha256": checksum,
                "node_id": LOCAL_NODE_ID,
                "verification_status": "VERIFIED",
                "included_state": ["domain database"],
                "excluded_state": ["process memory", "active provider sessions"],
            }
            manifest_path = dest_root / "manifest.json"
            manifest_path = staging / "manifest.json"
            manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
            if len(manifest_text.encode("utf-8")) > self.backup_limits.max_manifest_bytes:
                raise PersistenceError("backup manifest exceeds configured size limit")
            manifest_path.write_text(manifest_text, encoding="utf-8")
            self._set_private_permissions(manifest_path)
            self._fsync_file(db_path)
            self._fsync_file(manifest_path)
            self._fsync_directory(staging)
            self._check_backup_deadline(operation_deadline)
            validation = self.validate_backup(staging, expected_identity_id=identity_id)
            if not validation["valid"]:
                raise PersistenceError(validation["reason"])
            self._check_backup_deadline(operation_deadline)
            self._write_publication_state(staging, "PUBLISHING")
            self._fault("before_publication")
            self._check_backup_deadline(operation_deadline)
            self._fsync_directory(staging.parent)
            lock = self._acquire_publication_lock(dest_root.parent)
            try:
                # Recheck while Sandy's publisher lock is held. os.replace is
                # atomic, but has overwrite semantics; never overwrite a
                # destination that appeared during preparation.
                if dest_root.exists() or dest_root.is_symlink():
                    raise PersistenceError("backup destination appeared before publication")
                os.replace(staging, dest_root)
            finally:
                self._release_publication_lock(lock)
            self._fault("after_publication")
            self._fsync_directory(dest_root.parent)
            self._write_publication_state(dest_root, "PUBLISHED")
            self._fault("before_registration")
            self._check_backup_deadline(operation_deadline)
            self.state.execute(
                """
                INSERT INTO backup_records (
                    backup_id, backup_path, created_at, schema_version,
                    sandy_version, checksum, validated, status, identity_id
                ) VALUES (?, ?, ?, ?, ?, ?, 1, 'backup_validated', ?)
                """,
                (
                    backup_id,
                    str(dest_root),
                    created_at,
                    schema_version,
                    SANDY_SOFTWARE_VERSION,
                    checksum,
                    identity_id,
                ),
            )
            self._fault("after_registration")
            self._write_publication_state(dest_root, "REGISTERED")
            result = BackupResult(
                success=True,
                status="backup_validated",
                backup_id=backup_id,
                backup_path=str(dest_root),
                manifest_path=str(dest_root / "manifest.json"),
                schema_version=schema_version,
                checksum=checksum,
                validated=True,
                created_at=created_at,
            )
            self.last_backup = result
            self.record_event("backup_completed", result.to_dict())
            self.record_event("backup_validated", {"backup_id": backup_id})
            return result
        except Exception as exc:  # noqa: BLE001
            if staging.exists() and staging.is_dir():
                shutil.rmtree(staging, ignore_errors=True)
            owned_publication = False
            manifest_candidate = dest_root / "manifest.json"
            if manifest_candidate.is_file() and not manifest_candidate.is_symlink():
                try:
                    manifest_value = json.loads(
                        manifest_candidate.read_text(encoding="utf-8"),
                        object_pairs_hook=_reject_duplicate_manifest_keys,
                    )
                    owned_publication = manifest_value.get("artifact_id") == backup_id
                except (OSError, ValueError):
                    owned_publication = False
            if owned_publication and dest_root.is_dir() and not self._is_registered_backup(dest_root):
                try:
                    self._write_publication_state(dest_root, "UNREGISTERED", error=type(exc).__name__)
                except Exception:  # noqa: BLE001
                    pass
            self.record_event(
                "backup_failed",
                {"backup_id": backup_id, "error": type(exc).__name__},
            )
            result = BackupResult(
                success=False,
                status="backup_failed",
                backup_id=backup_id,
                backup_path=str(dest_root) if dest_root else None,
                manifest_path=None,
                schema_version=None,
                checksum=None,
                validated=False,
                error=str(exc)[:500],
                created_at=created_at,
            )
            self.last_backup = result
            return result

    def validate_backup(
        self,
        backup_path: Path | str,
        *,
        expected_identity_id: str | None = None,
        require_manifest: bool = True,
    ) -> dict[str, Any]:
        root = Path(backup_path).expanduser()
        try:
            self._reject_symlink_components(root)
        except PersistenceError as exc:
            return {"valid": False, "reason": str(exc)}
        db_path = root / "sandy.db" if root.is_dir() else root
        if root.is_dir() and not db_path.exists():
            return {"valid": False, "reason": "Backup database file missing"}
        if not db_path.exists() or db_path.is_symlink():
            return {"valid": False, "reason": "Backup path does not exist or is unsafe"}
        if require_manifest and not root.is_dir():
            return {"valid": False, "reason": "Backup manifest is missing"}
        try:
            snapshot = self._validate_database_snapshot(db_path)
            if not snapshot["valid"]:
                return snapshot
            if db_path.stat().st_size > self.backup_limits.max_artifact_bytes:
                return {"valid": False, "reason": "Backup artifact exceeds size limit"}
            manifest: dict[str, Any] | None = None
            if root.is_dir():
                manifest_path = root / "manifest.json"
                if manifest_path.exists():
                    if manifest_path.is_symlink() or manifest_path.stat().st_size > self.backup_limits.max_manifest_bytes:
                        return {"valid": False, "reason": "Backup manifest is unsafe or too large"}
                    try:
                        manifest = json.loads(
                            manifest_path.read_text(encoding="utf-8"),
                            object_pairs_hook=_reject_duplicate_manifest_keys,
                        )
                    except (OSError, ValueError):
                        return {"valid": False, "reason": "Backup manifest is invalid"}
                elif require_manifest:
                    return {"valid": False, "reason": "Backup manifest is missing"}
            if manifest is not None:
                if manifest.get("manifest_version") != BACKUP_MANIFEST_VERSION:
                    return {"valid": False, "reason": "Backup manifest version is incompatible"}
                if manifest.get("database_filename") != "sandy.db":
                    return {"valid": False, "reason": "Backup database filename is incompatible"}
                if manifest.get("checksum_algorithm") != "sha256":
                    return {"valid": False, "reason": "Backup checksum algorithm is unsupported"}
                if manifest.get("checksum_sha256") != _sha256_file(db_path):
                    return {"valid": False, "reason": "Backup checksum mismatch"}
                if manifest.get("database_size_bytes") != db_path.stat().st_size:
                    return {"valid": False, "reason": "Backup database size mismatch"}
                if manifest.get("schema_version") != snapshot["schema_version"]:
                    return {"valid": False, "reason": "Backup manifest schema mismatch"}
                if manifest.get("source_identity_id") != snapshot["identity_id"]:
                    return {"valid": False, "reason": "Backup manifest identity mismatch"}
                if expected_identity_id is not None and snapshot["identity_id"] != expected_identity_id:
                    return {"valid": False, "reason": "Backup source identity is incompatible"}
                if manifest.get("verification_status") != "VERIFIED":
                    return {"valid": False, "reason": "Backup verification evidence is not valid"}
            return {**snapshot, "manifest": manifest, "valid": True}
        except (OSError, sqlite3.Error) as exc:
            return {"valid": False, "reason": f"Cannot validate backup: {type(exc).__name__}"}

    def _alternate_read_only_connection(self, database_path: Path) -> sqlite3.Connection:
        connection = sqlite3.connect(f"file:{database_path}?mode=ro", uri=True)
        connection.execute("PRAGMA query_only = ON")
        connection.execute("PRAGMA foreign_keys = ON")
        # Hold one read transaction for the complete logical comparison. This
        # prevents a changing source from being compared across mixed snapshots.
        connection.execute("BEGIN")
        return connection

    def _alternate_table_names(self, connection: sqlite3.Connection) -> set[str]:
        return {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }

    def _alternate_table_digest(
        self, connection: sqlite3.Connection, table_name: str
    ) -> tuple[int, str]:
        # Names originate from sqlite_master, never caller input. Quoting still
        # keeps the read-only verifier safe against unusual stored identifiers.
        quoted = '"' + table_name.replace('"', '""') + '"'
        digest = hashlib.sha256()
        count = 0
        row_digests: list[str] = []
        for row in connection.execute(f"SELECT * FROM {quoted}"):
            values = []
            for value in row:
                if value is None:
                    values.append({"type": "null"})
                elif isinstance(value, bool):
                    values.append({"type": "integer", "value": int(value)})
                elif isinstance(value, int):
                    values.append({"type": "integer", "value": value})
                elif isinstance(value, float):
                    values.append({"type": "real", "value": repr(value)})
                elif isinstance(value, (bytes, bytearray, memoryview)):
                    values.append({"type": "blob", "value": bytes(value).hex()})
                elif isinstance(value, str):
                    values.append({"type": "text", "value": value})
                else:
                    values.append({"type": type(value).__name__, "value": repr(value)})
            normalized = json.dumps(values, sort_keys=True, separators=(",", ":")).encode("utf-8")
            row_digests.append(hashlib.sha256(normalized).hexdigest())
            count += 1
        # Sorting row digests makes comparison independent of SQLite row order
        # while retaining duplicate rows because duplicates remain duplicated.
        for row_digest in sorted(row_digests):
            digest.update(row_digest.encode("ascii"))
            digest.update(b"\n")
        return count, digest.hexdigest()

    def verify_alternate(
        self,
        database_path: Path | str,
        *,
        source_backup: Path | str | None = None,
        expected_manifest: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Verify an alternate database without constructing a Sandy runtime.

        This method is deliberately persistence-only. Security authorization is
        performed by ``restore_backup`` before it creates an alternate target;
        this verifier performs no authorization writes, runtime registration,
        provider initialization, Agency dispatch, or durable event recording.
        """
        self._test_boundary("during_alternate_verification", str(database_path))
        target = Path(database_path).expanduser()
        try:
            self._reject_symlink_components(target)
            if target.is_symlink() or not target.is_file():
                return {"valid": False, "status": "FAIL", "reason": "Alternate target is not a regular file"}
            if target.resolve() == self.state.database_path.resolve():
                return {"valid": False, "status": "FAIL", "reason": "Alternate target aliases live database"}
        except OSError:
            return {"valid": False, "status": "FAIL", "reason": "Alternate target path is unsafe"}

        source_db: Path | None = None
        source_validation: dict[str, Any] | None = None
        manifest = expected_manifest
        if source_backup is not None:
            source_root = Path(source_backup).expanduser()
            source_validation = self.validate_backup(source_root)
            if not source_validation.get("valid"):
                return {
                    "valid": False,
                    "status": "FAIL",
                    "reason": f"Source backup is invalid: {source_validation.get('reason')}",
                    "side_effects": "NONE",
                }
            source_db = source_root / "sandy.db" if source_root.is_dir() else source_root
            manifest = expected_manifest or source_validation.get("manifest")

        if not manifest:
            return {
                "valid": False,
                "status": "BLOCKED",
                "reason": "Expected source manifest is required",
                "side_effects": "NONE",
            }
        try:
            target_validation = self.validate_backup(target, require_manifest=False)
            if not target_validation.get("valid"):
                return {
                    "valid": False,
                    "status": "FAIL",
                    "reason": target_validation.get("reason"),
                    "side_effects": "NONE",
                }
            if _sha256_file(target) != manifest.get("checksum_sha256"):
                return {
                    "valid": False,
                    "status": "FAIL",
                    "reason": "Alternate checksum does not match source manifest",
                    "side_effects": "NONE",
                }
            if source_validation is not None:
                if target_validation.get("identity_id") != source_validation.get("identity_id"):
                    return {
                        "valid": False,
                        "status": "FAIL",
                        "reason": "Alternate identity does not match source",
                        "side_effects": "NONE",
                    }
                if target_validation.get("schema_version") != source_validation.get("schema_version"):
                    return {
                        "valid": False,
                        "status": "FAIL",
                        "reason": "Alternate schema does not match source",
                        "side_effects": "NONE",
                    }
            if source_db is None:
                source_db = target
            if source_db.resolve() == target.resolve():
                return {
                    "valid": False,
                    "status": "FAIL",
                    "reason": "Verification target must be separate from source",
                    "side_effects": "NONE",
                }

            source_connection = self._alternate_read_only_connection(source_db)
            target_connection = self._alternate_read_only_connection(target)
            try:
                source_tables = self._alternate_table_names(source_connection)
                target_tables = self._alternate_table_names(target_connection)
                if source_tables != target_tables:
                    return {
                        "valid": False,
                        "status": "FAIL",
                        "reason": "Alternate table set does not match source",
                        "side_effects": "NONE",
                        "missing_tables": sorted(source_tables - target_tables),
                        "unexpected_tables": sorted(target_tables - source_tables),
                    }
                table_results: dict[str, dict[str, Any]] = {}
                for table_name in sorted(source_tables):
                    source_count, source_digest = self._alternate_table_digest(source_connection, table_name)
                    target_count, target_digest = self._alternate_table_digest(target_connection, table_name)
                    table_results[table_name] = {
                        "source_rows": source_count,
                        "alternate_rows": target_count,
                        "equal": source_count == target_count and source_digest == target_digest,
                    }
                    if not table_results[table_name]["equal"]:
                        return {
                            "valid": False,
                            "status": "FAIL",
                            "reason": f"Logical records differ in {table_name}",
                            "side_effects": "NONE",
                            "tables": table_results,
                        }
            finally:
                source_connection.close()
                target_connection.close()

            groups = {
                "security": sorted(name for name in source_tables if name.startswith("security_")),
                "agency": sorted(name for name in source_tables if name.startswith(("action", "capabilit", "phase6_", "agent_"))),
                "memory": sorted(name for name in source_tables if name.startswith(("memor", "knowledge"))),
                "graph": sorted(name for name in source_tables if name.startswith(("world_", "personal_"))),
                "preferences": sorted(name for name in source_tables if "preference" in name or name == "personality_profiles"),
                "calendar": sorted(name for name in source_tables if name.startswith("sandy_calendar")),
                "identity_runtime_infrastructure": sorted(name for name in source_tables if name in {"system_state", "runtime_instances", "infrastructure_nodes", "infrastructure_events", "backup_records"}),
            }
            unknown_outcome_tables = [
                name for name in source_tables
                if name in {"action_outcomes", "phase6_outcome_revisions", "phase6_reconciliation_cases"}
            ]
            return {
                "valid": True,
                "status": "PASS",
                "integrity": "ok",
                "schema_version": target_validation.get("schema_version"),
                "identity_id": target_validation.get("identity_id"),
                "tables": table_results,
                "continuity_groups": groups,
                "unknown_external_effect_records_preserved": bool(unknown_outcome_tables),
                "agency_replay": False,
                "providers_activated": False,
                "side_effects": "NONE",
            }
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            return {
                "valid": False,
                "status": "FAIL",
                "reason": f"Alternate verification failed: {type(exc).__name__}",
                "side_effects": "NONE",
            }

    def restore_backup(
        self,
        backup_path: Path | str,
        *,
        target_database: Path | str | None = None,
        actor_principal_id: str | None = None,
        replace_live: bool = False,
    ) -> RestoreResult:
        """
        Restore foundation.

        Default: restore into an alternate target path (safe).
        replace_live=True: replace live DB only after validation + safety backup.
        Never silently destroys the working database on failure.
        """
        self._authorize_export(actor_principal_id)
        source = Path(backup_path)
        self._validate_restore_source(source)
        self.record_event(
            "restore_started",
            {"source": str(source), "replace_live": replace_live},
        )
        validation = self.validate_backup(source)
        if not validation.get("valid"):
            self.record_event(
                "restore_failed",
                {"reason": validation.get("reason")},
            )
            return RestoreResult(
                success=False,
                status="restore_failed",
                source_backup=str(source),
                target_database=None,
                safety_backup=None,
                error=str(validation.get("reason")),
            )
        if source.is_dir():
            publication = self._read_publication_state(source)
            if not publication or publication.get("state") != "REGISTERED" or not self._is_registered_backup(source):
                self.record_event(
                    "restore_failed",
                    {"reason": "Backup publication is not registered"},
                )
                return RestoreResult(
                    success=False,
                    status="restore_failed",
                    source_backup=str(source),
                    target_database=None,
                    safety_backup=None,
                    error="Backup publication is not registered",
                )

        source_db = source / "sandy.db" if source.is_dir() else source
        safety_path: Path | None = None
        target: Path | None = None
        try:
            if replace_live:
                live = self.state.database_path
                safety_dir = (
                    self.config.data_dir
                    / "backups"
                    / f"safety-before-restore-{uuid4().hex}"
                )
                safety = self.create_backup(
                    safety_dir, actor_principal_id=actor_principal_id
                )
                if not safety.success:
                    raise PersistenceError(
                        f"Safety backup failed: {safety.error}"
                    )
                safety_path = Path(safety.backup_path) if safety.backup_path else None
                # Copy to temp then replace.
                temp_path = live.with_suffix(".restore-tmp")
                if temp_path.exists():
                    temp_path.unlink()
                shutil.copy2(source_db, temp_path)
                # Re-validate temp
                recheck = self.validate_backup(temp_path, require_manifest=False)
                if not recheck.get("valid"):
                    temp_path.unlink(missing_ok=True)
                    raise PersistenceError(
                        f"Restored temp invalid: {recheck.get('reason')}"
                    )
                aside = live.with_name(live.name + f".aside-{uuid4().hex}")
                live.rename(aside)
                try:
                    temp_path.rename(live)
                    aside.unlink(missing_ok=True)
                except Exception:
                    # Roll back live database.
                    if not live.exists() and aside.exists():
                        aside.rename(live)
                    temp_path.unlink(missing_ok=True)
                    raise
                target = live
            else:
                target = Path(target_database) if target_database else (
                    self.config.data_dir
                    / "restored"
                    / f"sandy-restored-{uuid4().hex}.db"
                )
                target = self._validate_restore_target(target)
                self._fault("before_restore_copy")
                shutil.copy2(source_db, target)
                self._fault("after_restore_copy")
                self._set_private_permissions(target)
                recheck = self.validate_backup(target, require_manifest=False)
                if not recheck.get("valid"):
                    target.unlink(missing_ok=True)
                    raise PersistenceError(
                        f"Restored copy invalid: {recheck.get('reason')}"
                    )
                verification = self.verify_alternate(target, source_backup=source)
                if not verification.get("valid"):
                    target.unlink(missing_ok=True)
                    raise PersistenceError(
                        f"Alternate verification failed: {verification.get('reason')}"
                    )

            result = RestoreResult(
                success=True,
                status="restore_completed",
                source_backup=str(source),
                target_database=str(target),
                safety_backup=str(safety_path) if safety_path else None,
            )
            self.record_event("restore_completed", result.to_dict())
            return result
        except Exception as exc:  # noqa: BLE001
            if not replace_live and target is not None and target.exists():
                target.unlink(missing_ok=True)
            self.record_event(
                "restore_failed",
                {"error": type(exc).__name__, "detail": str(exc)[:200]},
            )
            return RestoreResult(
                success=False,
                status="restore_failed",
                source_backup=str(source),
                target_database=None,
                safety_backup=str(safety_path) if safety_path else None,
                error=str(exc)[:500],
            )

    def prune_backups(self, *, keep_last: int = 1, dry_run: bool = True) -> dict[str, Any]:
        """Bounded retention for verified local artifacts only."""
        if keep_last < 1:
            raise PersistenceError("keep_last must retain at least one backup")
        lock = self._acquire_retention_lock()
        try:
            rows = self.state.fetch_all(
                """
                SELECT backup_id, backup_path, created_at, checksum
                FROM backup_records
                WHERE validated=1 AND status='backup_validated'
                ORDER BY created_at DESC, backup_id DESC
                """
            )
            verified: list[tuple[Any, ...]] = []
            data_root = self.config.data_dir.expanduser().resolve()
            approved_roots = {
                (data_root / "backups").resolve(strict=False),
                (data_root / "exports").resolve(strict=False),
            }
            for row in rows:
                path = Path(row[1])
                try:
                    self._reject_symlink_components(path)
                    resolved = path.resolve(strict=False)
                    if not any(resolved == root or root in resolved.parents for root in approved_roots):
                        continue
                except (OSError, PersistenceError):
                    continue
                publication = self._read_publication_state(path) if path.is_dir() else None
                if publication and publication.get("state") == "REGISTERED" and self.validate_backup(path).get("valid"):
                    verified.append(row)
            # The lock covers the validation/decision/retirement window. A
            # concurrent prune therefore cannot independently select the same
            # artifact set and remove the last selectable artifact.
            retained = verified[:keep_last]
            candidates = verified[keep_last:]
            retired: list[str] = []
            deletion_failures: list[str] = []
            if not dry_run and candidates:
                # Retire metadata first, atomically. If this fails, no physical
                # deletion occurs and every candidate remains selectable.
                with self.state.transaction() as connection:
                    for row in candidates:
                        connection.execute(
                            "UPDATE backup_records SET validated=0, status='retired' "
                            "WHERE backup_id=? AND validated=1 AND status='backup_validated'",
                            (row[0],),
                        )
                for row in candidates:
                    path = Path(row[1])
                    try:
                        shutil.rmtree(path)
                        retired.append(str(path))
                    except (OSError, shutil.Error):
                        # Logical retirement is safe; failed physical cleanup
                        # leaves no selectable artifact but does not erase the
                        # retained last-good artifact. Report it explicitly.
                        deletion_failures.append(str(path))
            else:
                retired = [str(row[1]) for row in candidates]
            return {
                "status": "INCOMPLETE" if deletion_failures else "PASS",
                "dry_run": dry_run,
                "verified_count": len(verified),
                "retained": [str(row[1]) for row in retained],
                "candidates": [str(row[1]) for row in candidates],
                "retired": retired,
                "deletion_failures": deletion_failures,
                "physical_space_reclaimed": bool(retired and not dry_run),
                "last_good_protected": bool(retained),
            }
        finally:
            self._release_retention_lock(lock)

    def recovery_coverage_report(self, database_path: Path | str | None = None) -> dict[str, Any]:
        """Report recoverable SQLite state separately from external dependencies."""
        path = Path(database_path) if database_path else self.state.database_path
        try:
            connection = self._alternate_read_only_connection(path)
            try:
                tables = self._alternate_table_names(connection)
            finally:
                connection.close()
        except (OSError, sqlite3.Error) as exc:
            return {"status": "FAIL", "reason": type(exc).__name__}
        groups = {
            "identity_runtime_infrastructure": sorted(name for name in tables if name in {"system_state", "runtime_instances", "infrastructure_nodes", "infrastructure_events", "backup_records"}),
            "security": sorted(name for name in tables if name.startswith("security_")),
            "agency": sorted(name for name in tables if name.startswith(("action", "capabilit", "phase6_", "agent_"))),
            "memory_graph": sorted(name for name in tables if name.startswith(("memor", "knowledge", "world_", "personal_"))),
            "preferences": sorted(name for name in tables if "preference" in name or name == "personality_profiles"),
            "calendar": sorted(name for name in tables if name.startswith("sandy_calendar")),
        }
        return {
            "status": "PASS",
            "sqlite_tables": sorted(tables),
            "recoverable_sqlite_groups": groups,
            "external_dependencies": [
                {"name": "OS permissions/providers", "status": "EXTERNALLY_DEFERRED"},
                {"name": "process memory and active sessions", "status": "EXTERNALLY_DEFERRED"},
                {"name": "external provider/account state", "status": "EXTERNALLY_DEFERRED"},
            ],
            "agency_replay": False,
        }

    def scan_backup_privacy(
        self,
        backup_path: Path | str | None = None,
        *,
        report_paths: tuple[Path | str, ...] = (),
    ) -> dict[str, Any]:
        """Scan bounded metadata/diagnostic surfaces without exposing matches."""
        patterns = (
            re.compile(r"(?i)(api[_-]?key|password|secret|access[_-]?token|authorization)\s*[:=]"),
            re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        )
        surfaces: list[tuple[str, str]] = []
        incomplete: list[str] = []

        def add_surface(name: str, content: str) -> None:
            if len(surfaces) >= PRIVACY_SCAN_MAX_SURFACES:
                incomplete.append("surface_limit")
                return
            if len(content.encode("utf-8", errors="replace")) > PRIVACY_SCAN_MAX_BYTES_PER_SURFACE:
                incomplete.append(f"oversized:{name}")
                return
            surfaces.append((name, content))

        if backup_path is not None:
            root = Path(backup_path)
            if not root.exists() or root.is_symlink():
                incomplete.append("backup_path_unreadable")
            for filename in ("manifest.json", PUBLICATION_STATE_FILENAME):
                path = root / filename
                if not path.exists() or path.is_symlink() or not path.is_file():
                    incomplete.append(f"missing_or_unreadable:{filename}")
                    continue
                try:
                    content = path.read_text(encoding="utf-8")
                    if len(content.encode("utf-8", errors="replace")) <= PRIVACY_SCAN_MAX_BYTES_PER_SURFACE:
                        try:
                            json.loads(content)
                        except json.JSONDecodeError:
                            incomplete.append(f"malformed:{filename}")
                    add_surface(filename, content)
                except OSError:
                    incomplete.append(f"unreadable:{filename}")
        if self._table_exists("backup_records"):
            total = self.state.fetch_one("SELECT COUNT(*) FROM backup_records")
            if total and int(total[0]) > PRIVACY_SCAN_MAX_SURFACES:
                incomplete.append("backup_records_limit")
            for row in self.state.fetch_all("SELECT backup_id, backup_path, created_at, schema_version, sandy_version, checksum, validated, status, identity_id FROM backup_records LIMIT ?", (PRIVACY_SCAN_MAX_SURFACES,)):
                add_surface("backup_records", json.dumps(row, default=str))
        if self._table_exists("infrastructure_events"):
            total = self.state.fetch_one("SELECT COUNT(*) FROM infrastructure_events")
            if total and int(total[0]) > PRIVACY_SCAN_MAX_SURFACES:
                incomplete.append("infrastructure_events_limit")
            for row in self.state.fetch_all("SELECT event_type, details, created_at FROM infrastructure_events LIMIT ?", (PRIVACY_SCAN_MAX_SURFACES,)):
                add_surface("infrastructure_events", json.dumps(row, default=str))
        for report_path in report_paths:
            path = Path(report_path)
            if not path.is_file() or path.is_symlink():
                incomplete.append(f"missing_or_unreadable:{path.name}")
                continue
            try:
                add_surface(str(path.name), path.read_text(encoding="utf-8"))
            except OSError:
                incomplete.append(f"unreadable:{path.name}")
        violations = [name for name, content in surfaces if any(pattern.search(content) for pattern in patterns)]
        status = "INCOMPLETE" if incomplete else ("FINDINGS" if violations else "PASS")
        return {
            "status": status,
            "surfaces_checked": sorted({name for name, _ in surfaces}),
            "violation_count": len(violations),
            "violating_surfaces": sorted(set(violations)),
            "incomplete_reasons": sorted(set(incomplete)),
            "coverage": ["manifest.json", PUBLICATION_STATE_FILENAME, "backup_records", "infrastructure_events", "supplied reports"],
            "excluded": ["SQLite database contents", "process memory", "external provider/account state"],
        }

    def export_state(
        self,
        destination: Path | str | None = None,
        *,
        actor_principal_id: str | None = None,
    ) -> BackupResult:
        """Authorized portable export = validated backup package."""
        return self.create_backup(
            destination, actor_principal_id=actor_principal_id
        )

    def inspect_backup(self, backup_path: Path | str) -> dict[str, Any]:
        root = Path(backup_path)
        validation = self.validate_backup(root)
        manifest = None
        if root.is_dir() and (root / "manifest.json").exists():
            manifest = json.loads(
                (root / "manifest.json").read_text(encoding="utf-8")
            )
            # Strip any accidental secret-like keys.
            for key in list(manifest.keys()):
                if "secret" in key.lower() or "password" in key.lower():
                    manifest[key] = "[REDACTED]"
        return {
            "validation": validation,
            "manifest": manifest,
            "note": "Full privileged-state sanitization on import is Phase 2.",
        }

    # ------------------------------------------------------------------
    # Node / events / helpers
    # ------------------------------------------------------------------

    def get_local_node(self) -> InfrastructureNode | None:
        row = self.state.fetch_one(
            """
            SELECT node_id, node_type, status, created_at, last_seen_at
            FROM infrastructure_nodes WHERE node_id=?
            """,
            (LOCAL_NODE_ID,),
        )
        if row is None:
            return None
        return InfrastructureNode(
            node_id=row[0],
            node_type=row[1],
            status=row[2],
            created_at=row[3],
            last_seen_at=row[4],
        )

    def record_event(
        self,
        event_type: str,
        details: dict[str, Any] | None = None,
        *,
        runtime_id: str | None = None,
    ) -> bool:
        if event_type not in INFRASTRUCTURE_EVENT_TYPES:
            # Soft-allow unknown for forward compatibility but store as-is only if known.
            return False
        if not self._table_exists("infrastructure_events"):
            return False
        event_id = f"ievt-{uuid4().hex}"
        rid = runtime_id or (
            self.current_runtime.runtime_id if self.current_runtime else None
        )
        try:
            self.state.execute(
                """
                INSERT INTO infrastructure_events (
                    event_id, event_type, runtime_id, details, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event_type,
                    rid,
                    json.dumps(details or {}, sort_keys=True),
                    _now(),
                ),
            )
            return True
        except Exception:  # noqa: BLE001
            # Infrastructure events must not crash domain operations during early init.
            return False

    def list_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        if not self._table_exists("infrastructure_events"):
            return []
        rows = self.state.fetch_all(
            """
            SELECT event_id, event_type, runtime_id, details, created_at
            FROM infrastructure_events
            ORDER BY created_at DESC, event_id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [
            {
                "event_id": row[0],
                "event_type": row[1],
                "runtime_id": row[2],
                "details": json.loads(row[3] or "{}"),
                "created_at": row[4],
            }
            for row in rows
        ]

    def _ensure_local_node(self) -> InfrastructureNode:
        existing = self.get_local_node()
        if existing is not None:
            self._touch_node()
            return existing
        now = _now()
        self.state.execute(
            """
            INSERT INTO infrastructure_nodes (
                node_id, node_type, status, created_at, last_seen_at
            ) VALUES (?, ?, 'active', ?, ?)
            """,
            (LOCAL_NODE_ID, LOCAL_NODE_TYPE, now, now),
        )
        node = self.get_local_node()
        assert node is not None
        return node

    def _touch_node(self) -> None:
        if not self._table_exists("infrastructure_nodes"):
            return
        self.state.execute(
            """
            UPDATE infrastructure_nodes SET last_seen_at=? WHERE node_id=?
            """,
            (_now(), LOCAL_NODE_ID),
        )

    def _latest_runtime(self) -> RuntimeInstance | None:
        if not self._table_exists("runtime_instances"):
            return None
        row = self.state.fetch_one(
            """
            SELECT runtime_id, node_id, started_at, shutdown_at, status,
                   sandy_version, schema_version
            FROM runtime_instances
            ORDER BY started_at DESC, runtime_id DESC
            LIMIT 1
            """
        )
        if row is None:
            return None
        return RuntimeInstance(
            runtime_id=row[0],
            node_id=row[1],
            started_at=row[2],
            shutdown_at=row[3],
            status=row[4],
            sandy_version=row[5],
            schema_version=int(row[6]),
        )

    def _table_exists(self, name: str) -> bool:
        row = self.state.fetch_one(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,),
        )
        return row is not None

    def _backup_status_summary(self) -> str:
        if not self._table_exists("backup_records"):
            return "none"
        row = self.state.fetch_one(
            """
            SELECT status FROM backup_records
            ORDER BY created_at DESC LIMIT 1
            """
        )
        return row[0] if row else "none"

    def _check_backup_deadline(self, deadline: float) -> None:
        if time.monotonic() >= deadline:
            raise PersistenceError("backup operation timed out")

    def _sqlite_backup_to(self, destination: Path, *, deadline: float | None = None) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = self.state._connect()
        try:
            dest = sqlite3.connect(destination)
            try:
                def progress(status: int, remaining: int, total: int) -> None:
                    if deadline is not None and time.monotonic() >= deadline:
                        raise PersistenceError("backup operation timed out")
                    # A deterministic test fault can cancel the native backup
                    # at a real progress boundary without a worker thread.
                    self._fault("backup_progress")

                source.backup(dest, pages=100, progress=progress, sleep=0.01)
                dest.commit()
            finally:
                dest.close()
        finally:
            source.close()

    def _authorize_export(self, actor_principal_id: str | None) -> None:
        if self.security_service is None:
            return
        actor = actor_principal_id or "system-primary"
        decision = self.security_service.authorize(actor, "export", "database")
        if not decision.allowed:
            raise PersistenceError(decision.reason)
