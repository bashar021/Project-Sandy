from __future__ import annotations

import hashlib
import json
import threading
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES

try:
    from src.sandy.security.authorization.security import SYSTEM_PRINCIPAL_ID, USER_PRINCIPAL_ID
except ImportError:  # pragma: no cover
    SYSTEM_PRINCIPAL_ID = "system-primary"
    USER_PRINCIPAL_ID = "user-primary"


RISK_LEVELS = frozenset({"low", "medium", "high", "critical"})
CAPABILITY_CATEGORIES = frozenset(
    {
        "system",
        "filesystem",
        "communication",
        "information",
        "device",
        "external_service",
        "test",
    }
)

CAPABILITY_HEALTH = frozenset(
    {"available", "disabled", "unavailable", "degraded", "unknown"}
)
REQUIREMENT_TYPES = frozenset(
    {
        "configuration",
        "permission",
        "parameter",
        "environment",
        "dependency",
        "approval",
    }
)
CAPABILITY_SOURCES = frozenset(PROVENANCE_SOURCES) | frozenset(
    {"builtin", "user", "plugin", "test"}
)

ACTION_STATUSES = frozenset(
    {
        "proposed",
        "awaiting_approval",
        "approved",
        "denied",
        "cancelled",
        "executing",
        "succeeded",
        "failed",
        "unknown",
    }
)

APPROVAL_STATUSES = frozenset({"pending", "approved", "denied"})

LEGAL_TRANSITIONS: dict[str, frozenset[str]] = {
    "proposed": frozenset({"awaiting_approval", "approved", "denied", "cancelled"}),
    "awaiting_approval": frozenset({"approved", "denied", "cancelled"}),
    "approved": frozenset({"executing", "cancelled"}),
    "executing": frozenset({"succeeded", "failed", "unknown"}),
    "denied": frozenset(),
    "cancelled": frozenset(),
    "succeeded": frozenset(),
    "failed": frozenset({"approved"}),  # explicit retry returns to approved then execute
    "unknown": frozenset(),  # terminal — do not blind-retry unknown external outcomes
}

EVENT_TYPES = frozenset(
    {
        "action_created",
        "approval_requested",
        "approval_granted",
        "approval_denied",
        "execution_started",
        "execution_succeeded",
        "execution_failed",
        "execution_unknown",
        "action_cancelled",
        "preview_completed",
        "permission_checked",
        "retry_requested",
    }
)

SAFE_PARAMETER_TYPES = (type(None), bool, int, float, str, list, dict)
MAX_ATTEMPTS_HARD_CAP = 5
TEST_ECHO_CAPABILITY_ID = "test.echo"
TEST_FAIL_CAPABILITY_ID = "test.fail"
TEST_TIMEOUT_CAPABILITY_ID = "test.timeout"


class AgencyError(ValueError):
    """Raised for invalid agency operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_parameters(parameters: Any) -> dict[str, Any]:
    if parameters is None:
        return {}
    if not isinstance(parameters, dict):
        raise AgencyError("parameters must be a JSON object/dict")
    try:
        serialized = json.dumps(parameters)
        loaded = json.loads(serialized)
    except (TypeError, ValueError) as exc:
        raise AgencyError("parameters must be JSON-serializable") from exc
    if not isinstance(loaded, dict):
        raise AgencyError("parameters must be a JSON object/dict")
    _assert_safe_values(loaded)
    return loaded


def parameters_digest(parameters: dict[str, Any] | None) -> str:
    """Stable digest of action parameters for approval freshness checks."""
    safe = _validate_parameters(parameters or {})
    payload = json.dumps(safe, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _assert_safe_values(value: Any, depth: int = 0) -> None:
    if depth > 8:
        raise AgencyError("parameters nesting too deep")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise AgencyError("parameter keys must be strings")
            _assert_safe_values(item, depth + 1)
        return
    if isinstance(value, list):
        for item in value:
            _assert_safe_values(item, depth + 1)
        return
    if not isinstance(value, SAFE_PARAMETER_TYPES):
        raise AgencyError(f"Unsupported parameter type: {type(value).__name__}")


def _serialize_result(result: Any) -> Any:
    if result is None or isinstance(result, (bool, int, float, str)):
        return result
    if isinstance(result, (list, dict)):
        try:
            return json.loads(json.dumps(result))
        except (TypeError, ValueError) as exc:
            raise AgencyError("result must be JSON-serializable") from exc
    return str(result)


@dataclass(frozen=True)
class Capability:
    capability_id: str
    name: str
    description: str
    category: str
    risk_level: str
    enabled: bool
    requires_approval: bool
    source: str
    created_at: str
    updated_at: str
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    preconditions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    supported_operations: tuple[str, ...] = ()
    version: str = "1.0"
    provider: str = "system"
    health_status: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["preconditions"] = list(self.preconditions)
        payload["limitations"] = list(self.limitations)
        payload["supported_operations"] = list(self.supported_operations)
        return payload


@dataclass(frozen=True)
class CapabilityRequirement:
    requirement_id: str
    capability_id: str
    requirement_type: str
    description: str
    required: bool
    source: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CapabilityValidationResult:
    available: bool
    enabled: bool
    requirements_met: bool
    requires_approval: bool
    risk_level: str | None
    missing_requirements: tuple[str, ...]
    reason: str
    health_status: str
    capability_id: str | None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["missing_requirements"] = list(self.missing_requirements)
        return payload


@dataclass(frozen=True)
class ActionIntent:
    intent_id: str
    description: str
    action_type: str
    capability_id: str
    reason: str
    goal_ids: tuple[str, ...]
    plan_id: str | None
    step_id: str | None
    decision_id: str | None
    reasoning_record_id: str | None
    parameters: dict[str, Any]
    source: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["goal_ids"] = list(self.goal_ids)
        return payload


@dataclass(frozen=True)
class ActionRequest:
    action_id: str
    intent_id: str
    capability_id: str
    status: str
    parameters: dict[str, Any]
    requested_by: str
    approval_required: bool
    approval_status: str | None
    risk_level: str
    dry_run: bool
    idempotency_key: str | None
    max_attempts: int
    attempt_count: int
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ActionApproval:
    approval_id: str
    action_id: str
    status: str
    approved_by: str | None
    reason: str
    created_at: str
    parameters_digest: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ActionOutcome:
    outcome_id: str
    action_id: str
    status: str
    success: bool
    result: Any
    error_type: str | None
    error_message: str | None
    started_at: str
    completed_at: str
    executor: str
    attempt_number: int
    dry_run: bool
    executed: bool
    would_execute: bool
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ActionEvent:
    event_id: str
    action_id: str
    event_type: str
    details: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PermissionResult:
    allowed: bool
    reason: str
    requires_approval: bool
    capability_id: str | None
    risk_level: str | None
    approval_satisfied: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ActionExecutor(Protocol):
    """Capability adapter that performs a controlled side effect."""

    name: str

    def execute(self, action: ActionRequest) -> Any:
        """Run the action and return a JSON-safe result."""


class EchoExecutor:
    """Deterministic harmless executor for Phase 1 tests."""

    name = "echo"

    def execute(self, action: ActionRequest) -> Any:
        message = action.parameters.get("message", "")
        if not isinstance(message, str):
            raise AgencyError("test.echo requires string parameter 'message'")
        return {"echo": message}


class FailExecutor:
    """Deterministic failing executor for Phase 1 tests."""

    name = "fail"

    def execute(self, action: ActionRequest) -> Any:
        message = action.parameters.get("message", "forced failure")
        raise RuntimeError(str(message))


class TimeoutExecutor:
    """Simulates timeout after a request may have reached an external system."""

    name = "timeout"

    def execute(self, action: ActionRequest) -> Any:
        raise TimeoutError(
            action.parameters.get("message", "external outcome unknown after timeout")
        )


class CapabilityStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS capabilities (
                capability_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 0,
                requires_approval INTEGER NOT NULL DEFAULT 1,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                input_schema TEXT NOT NULL DEFAULT '{}',
                output_schema TEXT NOT NULL DEFAULT '{}',
                preconditions TEXT NOT NULL DEFAULT '[]',
                limitations TEXT NOT NULL DEFAULT '[]',
                supported_operations TEXT NOT NULL DEFAULT '[]',
                version TEXT NOT NULL DEFAULT '1.0',
                provider TEXT NOT NULL DEFAULT 'system',
                health_status TEXT NOT NULL DEFAULT 'unknown'
            )
            """
        )
        self._ensure_metadata_columns()
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_capabilities_enabled
            ON capabilities (enabled)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_capabilities_risk
            ON capabilities (risk_level)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS capability_requirements (
                requirement_id TEXT PRIMARY KEY,
                capability_id TEXT NOT NULL,
                requirement_type TEXT NOT NULL,
                description TEXT NOT NULL,
                required INTEGER NOT NULL DEFAULT 1,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (capability_id) REFERENCES capabilities(capability_id)
                    ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_capability_requirements_cap
            ON capability_requirements (capability_id)
            """
        )

    def _ensure_metadata_columns(self) -> None:
        rows = self.state.fetch_all("PRAGMA table_info(capabilities)")
        existing = {row[1] for row in rows}
        columns = {
            "input_schema": "TEXT NOT NULL DEFAULT '{}'",
            "output_schema": "TEXT NOT NULL DEFAULT '{}'",
            "preconditions": "TEXT NOT NULL DEFAULT '[]'",
            "limitations": "TEXT NOT NULL DEFAULT '[]'",
            "supported_operations": "TEXT NOT NULL DEFAULT '[]'",
            "version": "TEXT NOT NULL DEFAULT '1.0'",
            "provider": "TEXT NOT NULL DEFAULT 'system'",
            "health_status": "TEXT NOT NULL DEFAULT 'unknown'",
        }
        for name, ddl in columns.items():
            if name not in existing:
                self.state.execute(f"ALTER TABLE capabilities ADD COLUMN {name} {ddl}")

    def create_capability(
        self,
        capability_id: str,
        name: str,
        *,
        description: str = "",
        category: str = "test",
        risk_level: str = "low",
        enabled: bool = False,
        requires_approval: bool = True,
        source: str = "system",
        input_schema: dict[str, Any] | None = None,
        output_schema: dict[str, Any] | None = None,
        preconditions: list[str] | None = None,
        limitations: list[str] | None = None,
        supported_operations: list[str] | None = None,
        version: str = "1.0",
        provider: str = "system",
        health_status: str = "unknown",
    ) -> Capability:
        if not capability_id or not isinstance(capability_id, str):
            raise AgencyError("capability_id must be non-empty")
        if self.get_capability(capability_id) is not None:
            raise AgencyError(f"Capability already exists: {capability_id}")
        if not name.strip():
            raise AgencyError("name must be non-empty")
        if category not in CAPABILITY_CATEGORIES:
            raise AgencyError(f"Invalid category: {category}")
        if risk_level not in RISK_LEVELS:
            raise AgencyError(f"Invalid risk_level: {risk_level}")
        if source not in CAPABILITY_SOURCES:
            raise AgencyError(f"Invalid provenance source: {source}")
        if health_status not in CAPABILITY_HEALTH:
            raise AgencyError(f"Invalid health_status: {health_status}")
        if not isinstance(version, str) or not version.strip():
            raise AgencyError("version must be non-empty")
        now = _now()
        in_schema = _validate_parameters(input_schema)
        out_schema = _validate_parameters(output_schema)
        self.state.execute(
            """
            INSERT INTO capabilities (
                capability_id, name, description, category, risk_level,
                enabled, requires_approval, source, created_at, updated_at,
                input_schema, output_schema, preconditions, limitations,
                supported_operations, version, provider, health_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                capability_id,
                name.strip(),
                description,
                category,
                risk_level,
                1 if enabled else 0,
                1 if requires_approval else 0,
                source,
                now,
                now,
                json.dumps(in_schema),
                json.dumps(out_schema),
                json.dumps(list(preconditions or [])),
                json.dumps(list(limitations or [])),
                json.dumps(list(supported_operations or [])),
                version.strip(),
                provider,
                health_status,
            ),
        )
        capability = self.get_capability(capability_id)
        assert capability is not None
        return capability

    def get_capability(self, capability_id: str) -> Capability | None:
        row = self.state.fetch_one(
            """
            SELECT capability_id, name, description, category, risk_level,
                   enabled, requires_approval, source, created_at, updated_at,
                   input_schema, output_schema, preconditions, limitations,
                   supported_operations, version, provider, health_status
            FROM capabilities WHERE capability_id = ?
            """,
            (capability_id,),
        )
        if row is None:
            return None
        return self._row_to_capability(row)

    def list_capabilities(self, *, enabled: bool | None = None) -> list[Capability]:
        if enabled is None:
            rows = self.state.fetch_all(
                """
                SELECT capability_id, name, description, category, risk_level,
                       enabled, requires_approval, source, created_at, updated_at,
                       input_schema, output_schema, preconditions, limitations,
                       supported_operations, version, provider, health_status
                FROM capabilities
                ORDER BY capability_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT capability_id, name, description, category, risk_level,
                       enabled, requires_approval, source, created_at, updated_at,
                       input_schema, output_schema, preconditions, limitations,
                       supported_operations, version, provider, health_status
                FROM capabilities
                WHERE enabled = ?
                ORDER BY capability_id ASC
                """,
                (1 if enabled else 0,),
            )
        return [self._row_to_capability(row) for row in rows]

    def update_capability(self, capability_id: str, **kwargs: Any) -> Capability:
        current = self.get_capability(capability_id)
        if current is None:
            raise AgencyError(f"Unknown capability: {capability_id}")
        data = current.to_dict()
        if "risk_level" in kwargs and kwargs["risk_level"] not in RISK_LEVELS:
            raise AgencyError(f"Invalid risk_level: {kwargs['risk_level']}")
        if "category" in kwargs and kwargs["category"] not in CAPABILITY_CATEGORIES:
            raise AgencyError(f"Invalid category: {kwargs['category']}")
        if "source" in kwargs and kwargs["source"] not in CAPABILITY_SOURCES:
            raise AgencyError(f"Invalid provenance source: {kwargs['source']}")
        if "health_status" in kwargs and kwargs["health_status"] not in CAPABILITY_HEALTH:
            raise AgencyError(f"Invalid health_status: {kwargs['health_status']}")
        for key in (
            "name",
            "description",
            "category",
            "risk_level",
            "enabled",
            "requires_approval",
            "source",
            "input_schema",
            "output_schema",
            "preconditions",
            "limitations",
            "supported_operations",
            "version",
            "provider",
            "health_status",
        ):
            if key in kwargs:
                data[key] = kwargs[key]
        if not str(data["name"]).strip():
            raise AgencyError("name must be non-empty")
        now = _now()
        self.state.execute(
            """
            UPDATE capabilities SET
                name=?, description=?, category=?, risk_level=?,
                enabled=?, requires_approval=?, source=?, updated_at=?,
                input_schema=?, output_schema=?, preconditions=?, limitations=?,
                supported_operations=?, version=?, provider=?, health_status=?
            WHERE capability_id=?
            """,
            (
                data["name"],
                data["description"],
                data["category"],
                data["risk_level"],
                1 if data["enabled"] else 0,
                1 if data["requires_approval"] else 0,
                data["source"],
                now,
                json.dumps(data.get("input_schema") or {}),
                json.dumps(data.get("output_schema") or {}),
                json.dumps(list(data.get("preconditions") or [])),
                json.dumps(list(data.get("limitations") or [])),
                json.dumps(list(data.get("supported_operations") or [])),
                data.get("version") or "1.0",
                data.get("provider") or "system",
                data.get("health_status") or "unknown",
                capability_id,
            ),
        )
        updated = self.get_capability(capability_id)
        assert updated is not None
        return updated

    def set_enabled(self, capability_id: str, enabled: bool) -> Capability:
        health = "available" if enabled else "disabled"
        return self.update_capability(
            capability_id, enabled=enabled, health_status=health
        )

    def set_requires_approval(
        self, capability_id: str, requires_approval: bool
    ) -> Capability:
        return self.update_capability(
            capability_id, requires_approval=requires_approval
        )

    def add_requirement(
        self,
        capability_id: str,
        requirement_type: str,
        description: str,
        *,
        required: bool = True,
        source: str = "system",
        requirement_id: str | None = None,
    ) -> CapabilityRequirement:
        if self.get_capability(capability_id) is None:
            raise AgencyError(f"Unknown capability: {capability_id}")
        if requirement_type not in REQUIREMENT_TYPES:
            raise AgencyError(f"Invalid requirement_type: {requirement_type}")
        if not description.strip():
            raise AgencyError("description must be non-empty")
        if source not in CAPABILITY_SOURCES:
            raise AgencyError(f"Invalid provenance source: {source}")
        if requirement_id is None:
            requirement_id = f"req-{uuid4().hex}"
        now = _now()
        self.state.execute(
            """
            INSERT INTO capability_requirements (
                requirement_id, capability_id, requirement_type, description,
                required, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                requirement_id,
                capability_id,
                requirement_type,
                description.strip(),
                1 if required else 0,
                source,
                now,
            ),
        )
        return CapabilityRequirement(
            requirement_id=requirement_id,
            capability_id=capability_id,
            requirement_type=requirement_type,
            description=description.strip(),
            required=required,
            source=source,
            created_at=now,
        )

    def list_requirements(self, capability_id: str) -> list[CapabilityRequirement]:
        rows = self.state.fetch_all(
            """
            SELECT requirement_id, capability_id, requirement_type, description,
                   required, source, created_at
            FROM capability_requirements
            WHERE capability_id = ?
            ORDER BY created_at ASC, requirement_id ASC
            """,
            (capability_id,),
        )
        return [
            CapabilityRequirement(
                requirement_id=row[0],
                capability_id=row[1],
                requirement_type=row[2],
                description=row[3],
                required=bool(row[4]),
                source=row[5],
                created_at=row[6],
            )
            for row in rows
        ]

    def derive_health(self, capability: Capability) -> str:
        if not capability.enabled:
            return "disabled"
        if capability.health_status in {"degraded", "unavailable"}:
            return capability.health_status
        return "available"

    def _row_to_capability(self, row: tuple[Any, ...]) -> Capability:
        return Capability(
            capability_id=row[0],
            name=row[1],
            description=row[2],
            category=row[3],
            risk_level=row[4],
            enabled=bool(row[5]),
            requires_approval=bool(row[6]),
            source=row[7],
            created_at=row[8],
            updated_at=row[9],
            input_schema=json.loads(row[10] or "{}") if len(row) > 10 else {},
            output_schema=json.loads(row[11] or "{}") if len(row) > 11 else {},
            preconditions=tuple(json.loads(row[12] or "[]")) if len(row) > 12 else (),
            limitations=tuple(json.loads(row[13] or "[]")) if len(row) > 13 else (),
            supported_operations=tuple(json.loads(row[14] or "[]"))
            if len(row) > 14
            else (),
            version=row[15] if len(row) > 15 and row[15] else "1.0",
            provider=row[16] if len(row) > 16 and row[16] else "system",
            health_status=row[17] if len(row) > 17 and row[17] else "unknown",
        )


class AgencyStore:
    """Persistence for intents, actions, approvals, outcomes, and events."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS action_intents (
                intent_id TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                action_type TEXT NOT NULL,
                capability_id TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                goal_ids TEXT NOT NULL DEFAULT '[]',
                plan_id TEXT,
                step_id TEXT,
                decision_id TEXT,
                reasoning_record_id TEXT,
                parameters TEXT NOT NULL DEFAULT '{}',
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (capability_id) REFERENCES capabilities(capability_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS actions (
                action_id TEXT PRIMARY KEY,
                intent_id TEXT NOT NULL,
                capability_id TEXT NOT NULL,
                status TEXT NOT NULL,
                parameters TEXT NOT NULL DEFAULT '{}',
                requested_by TEXT NOT NULL,
                approval_required INTEGER NOT NULL,
                approval_status TEXT,
                risk_level TEXT NOT NULL,
                dry_run INTEGER NOT NULL DEFAULT 0,
                idempotency_key TEXT,
                max_attempts INTEGER NOT NULL DEFAULT 1,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (intent_id) REFERENCES action_intents(intent_id),
                FOREIGN KEY (capability_id) REFERENCES capabilities(capability_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_actions_idempotency
            ON actions (idempotency_key)
            WHERE idempotency_key IS NOT NULL
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_actions_status
            ON actions (status)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_actions_capability
            ON actions (capability_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_actions_created
            ON actions (created_at)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS action_approvals (
                approval_id TEXT PRIMARY KEY,
                action_id TEXT NOT NULL,
                status TEXT NOT NULL,
                approved_by TEXT,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                parameters_digest TEXT,
                FOREIGN KEY (action_id) REFERENCES actions(action_id)
            )
            """
        )
        self._ensure_approval_columns()
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_approvals_action
            ON action_approvals (action_id)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS action_outcomes (
                outcome_id TEXT PRIMARY KEY,
                action_id TEXT NOT NULL,
                status TEXT NOT NULL,
                success INTEGER NOT NULL,
                result TEXT,
                error_type TEXT,
                error_message TEXT,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                executor TEXT NOT NULL,
                attempt_number INTEGER NOT NULL,
                dry_run INTEGER NOT NULL DEFAULT 0,
                executed INTEGER NOT NULL DEFAULT 0,
                would_execute INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (action_id) REFERENCES actions(action_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_outcomes_action
            ON action_outcomes (action_id)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS action_events (
                event_id TEXT PRIMARY KEY,
                action_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (action_id) REFERENCES actions(action_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_events_action
            ON action_events (action_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_intents_capability
            ON action_intents (capability_id)
            """
        )

    def _ensure_approval_columns(self) -> None:
        rows = self.state.fetch_all("PRAGMA table_info(action_approvals)")
        existing = {row[1] for row in rows}
        if "parameters_digest" not in existing:
            self.state.execute(
                "ALTER TABLE action_approvals ADD COLUMN parameters_digest TEXT"
            )

    def create_intent(
        self,
        description: str,
        action_type: str,
        capability_id: str,
        *,
        reason: str = "",
        goal_ids: list[str] | None = None,
        plan_id: str | None = None,
        step_id: str | None = None,
        decision_id: str | None = None,
        reasoning_record_id: str | None = None,
        parameters: dict[str, Any] | None = None,
        source: str = "explicit",
        intent_id: str | None = None,
    ) -> ActionIntent:
        if not description.strip():
            raise AgencyError("description must be non-empty")
        if not action_type.strip():
            raise AgencyError("action_type must be non-empty")
        if source not in PROVENANCE_SOURCES:
            raise AgencyError(f"Invalid provenance source: {source}")
        params = _validate_parameters(parameters)
        if intent_id is None:
            intent_id = f"intent-{uuid4().hex}"
        if self.get_intent(intent_id) is not None:
            raise AgencyError(f"Intent already exists: {intent_id}")
        now = _now()
        intent = ActionIntent(
            intent_id=intent_id,
            description=description.strip(),
            action_type=action_type.strip(),
            capability_id=capability_id,
            reason=reason,
            goal_ids=tuple(goal_ids or []),
            plan_id=plan_id,
            step_id=step_id,
            decision_id=decision_id,
            reasoning_record_id=reasoning_record_id,
            parameters=params,
            source=source,
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO action_intents (
                intent_id, description, action_type, capability_id, reason,
                goal_ids, plan_id, step_id, decision_id, reasoning_record_id,
                parameters, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                intent.intent_id,
                intent.description,
                intent.action_type,
                intent.capability_id,
                intent.reason,
                json.dumps(list(intent.goal_ids)),
                intent.plan_id,
                intent.step_id,
                intent.decision_id,
                intent.reasoning_record_id,
                json.dumps(intent.parameters),
                intent.source,
                intent.created_at,
            ),
        )
        return intent

    def get_intent(self, intent_id: str) -> ActionIntent | None:
        row = self.state.fetch_one(
            """
            SELECT intent_id, description, action_type, capability_id, reason,
                   goal_ids, plan_id, step_id, decision_id, reasoning_record_id,
                   parameters, source, created_at
            FROM action_intents WHERE intent_id = ?
            """,
            (intent_id,),
        )
        if row is None:
            return None
        return ActionIntent(
            intent_id=row[0],
            description=row[1],
            action_type=row[2],
            capability_id=row[3],
            reason=row[4],
            goal_ids=tuple(json.loads(row[5] or "[]")),
            plan_id=row[6],
            step_id=row[7],
            decision_id=row[8],
            reasoning_record_id=row[9],
            parameters=json.loads(row[10] or "{}"),
            source=row[11],
            created_at=row[12],
        )

    def create_action(
        self,
        intent_id: str,
        capability_id: str,
        *,
        parameters: dict[str, Any] | None = None,
        requested_by: str = "system",
        approval_required: bool = False,
        approval_status: str | None = None,
        risk_level: str = "low",
        dry_run: bool = False,
        idempotency_key: str | None = None,
        max_attempts: int = 1,
        status: str = "proposed",
        action_id: str | None = None,
    ) -> ActionRequest:
        if status not in ACTION_STATUSES:
            raise AgencyError(f"Invalid status: {status}")
        if risk_level not in RISK_LEVELS:
            raise AgencyError(f"Invalid risk_level: {risk_level}")
        if approval_status is not None and approval_status not in APPROVAL_STATUSES:
            raise AgencyError(f"Invalid approval_status: {approval_status}")
        if max_attempts < 1 or max_attempts > MAX_ATTEMPTS_HARD_CAP:
            raise AgencyError(
                f"max_attempts must be between 1 and {MAX_ATTEMPTS_HARD_CAP}"
            )
        params = _validate_parameters(parameters)
        if action_id is None:
            action_id = f"action-{uuid4().hex}"
        if self.get_action(action_id) is not None:
            raise AgencyError(f"Action already exists: {action_id}")
        if idempotency_key is not None:
            existing = self.get_action_by_idempotency_key(idempotency_key)
            if existing is not None:
                raise AgencyError(
                    f"Action already exists for idempotency_key: {idempotency_key}"
                )
        now = _now()
        action = ActionRequest(
            action_id=action_id,
            intent_id=intent_id,
            capability_id=capability_id,
            status=status,
            parameters=params,
            requested_by=requested_by,
            approval_required=approval_required,
            approval_status=approval_status,
            risk_level=risk_level,
            dry_run=dry_run,
            idempotency_key=idempotency_key,
            max_attempts=max_attempts,
            attempt_count=0,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO actions (
                action_id, intent_id, capability_id, status, parameters,
                requested_by, approval_required, approval_status, risk_level,
                dry_run, idempotency_key, max_attempts, attempt_count,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action.action_id,
                action.intent_id,
                action.capability_id,
                action.status,
                json.dumps(action.parameters),
                action.requested_by,
                1 if action.approval_required else 0,
                action.approval_status,
                action.risk_level,
                1 if action.dry_run else 0,
                action.idempotency_key,
                action.max_attempts,
                action.attempt_count,
                action.created_at,
                action.updated_at,
            ),
        )
        return action

    def get_action(self, action_id: str) -> ActionRequest | None:
        row = self.state.fetch_one(
            """
            SELECT action_id, intent_id, capability_id, status, parameters,
                   requested_by, approval_required, approval_status, risk_level,
                   dry_run, idempotency_key, max_attempts, attempt_count,
                   created_at, updated_at
            FROM actions WHERE action_id = ?
            """,
            (action_id,),
        )
        if row is None:
            return None
        return self._row_to_action(row)

    def get_action_by_idempotency_key(
        self, idempotency_key: str
    ) -> ActionRequest | None:
        row = self.state.fetch_one(
            """
            SELECT action_id, intent_id, capability_id, status, parameters,
                   requested_by, approval_required, approval_status, risk_level,
                   dry_run, idempotency_key, max_attempts, attempt_count,
                   created_at, updated_at
            FROM actions WHERE idempotency_key = ?
            """,
            (idempotency_key,),
        )
        if row is None:
            return None
        return self._row_to_action(row)

    def list_actions(
        self,
        *,
        status: str | None = None,
        limit: int | None = None,
    ) -> list[ActionRequest]:
        query = """
            SELECT action_id, intent_id, capability_id, status, parameters,
                   requested_by, approval_required, approval_status, risk_level,
                   dry_run, idempotency_key, max_attempts, attempt_count,
                   created_at, updated_at
            FROM actions
        """
        params: list[Any] = []
        if status is not None:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC, action_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_action(row) for row in rows]

    def update_action_status(
        self,
        action_id: str,
        new_status: str,
        *,
        approval_status: str | None = None,
        attempt_count: int | None = None,
    ) -> ActionRequest:
        action = self.get_action(action_id)
        if action is None:
            raise AgencyError(f"Unknown action: {action_id}")
        if new_status not in ACTION_STATUSES:
            raise AgencyError(f"Invalid status: {new_status}")
        allowed = LEGAL_TRANSITIONS.get(action.status, frozenset())
        if new_status != action.status and new_status not in allowed:
            raise AgencyError(
                f"Illegal transition: {action.status} → {new_status}"
            )
        if approval_status is not None and approval_status not in APPROVAL_STATUSES:
            raise AgencyError(f"Invalid approval_status: {approval_status}")
        now = _now()
        next_approval = (
            approval_status if approval_status is not None else action.approval_status
        )
        next_attempts = (
            attempt_count if attempt_count is not None else action.attempt_count
        )
        self.state.execute(
            """
            UPDATE actions SET
                status=?, approval_status=?, attempt_count=?, updated_at=?
            WHERE action_id=?
            """,
            (new_status, next_approval, next_attempts, now, action_id),
        )
        updated = self.get_action(action_id)
        assert updated is not None
        return updated

    def create_approval(
        self,
        action_id: str,
        status: str,
        *,
        approved_by: str | None = None,
        reason: str = "",
        approval_id: str | None = None,
        parameters_digest: str | None = None,
    ) -> ActionApproval:
        if status not in APPROVAL_STATUSES:
            raise AgencyError(f"Invalid approval status: {status}")
        if approval_id is None:
            approval_id = f"approval-{uuid4().hex}"
        now = _now()
        approval = ActionApproval(
            approval_id=approval_id,
            action_id=action_id,
            status=status,
            approved_by=approved_by,
            reason=reason,
            created_at=now,
            parameters_digest=parameters_digest,
        )
        self.state.execute(
            """
            INSERT INTO action_approvals (
                approval_id, action_id, status, approved_by, reason, created_at,
                parameters_digest
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                approval.approval_id,
                approval.action_id,
                approval.status,
                approval.approved_by,
                approval.reason,
                approval.created_at,
                approval.parameters_digest,
            ),
        )
        return approval

    def list_approvals(self, action_id: str) -> list[ActionApproval]:
        rows = self.state.fetch_all(
            """
            SELECT approval_id, action_id, status, approved_by, reason, created_at,
                   parameters_digest
            FROM action_approvals
            WHERE action_id = ?
            ORDER BY created_at ASC, approval_id ASC
            """,
            (action_id,),
        )
        return [
            ActionApproval(
                approval_id=row[0],
                action_id=row[1],
                status=row[2],
                approved_by=row[3],
                reason=row[4],
                created_at=row[5],
                parameters_digest=row[6] if len(row) > 6 else None,
            )
            for row in rows
        ]

    def create_outcome(
        self,
        action_id: str,
        *,
        status: str,
        success: bool,
        result: Any = None,
        error_type: str | None = None,
        error_message: str | None = None,
        started_at: str,
        completed_at: str,
        executor: str,
        attempt_number: int,
        dry_run: bool = False,
        executed: bool = False,
        would_execute: bool = False,
        outcome_id: str | None = None,
    ) -> ActionOutcome:
        if outcome_id is None:
            outcome_id = f"outcome-{uuid4().hex}"
        now = _now()
        safe_result = _serialize_result(result)
        outcome = ActionOutcome(
            outcome_id=outcome_id,
            action_id=action_id,
            status=status,
            success=success,
            result=safe_result,
            error_type=error_type,
            error_message=error_message,
            started_at=started_at,
            completed_at=completed_at,
            executor=executor,
            attempt_number=attempt_number,
            dry_run=dry_run,
            executed=executed,
            would_execute=would_execute,
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO action_outcomes (
                outcome_id, action_id, status, success, result, error_type,
                error_message, started_at, completed_at, executor, attempt_number,
                dry_run, executed, would_execute, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                outcome.outcome_id,
                outcome.action_id,
                outcome.status,
                1 if outcome.success else 0,
                json.dumps(outcome.result),
                outcome.error_type,
                outcome.error_message,
                outcome.started_at,
                outcome.completed_at,
                outcome.executor,
                outcome.attempt_number,
                1 if outcome.dry_run else 0,
                1 if outcome.executed else 0,
                1 if outcome.would_execute else 0,
                outcome.created_at,
            ),
        )
        return outcome

    def get_latest_outcome(self, action_id: str) -> ActionOutcome | None:
        row = self.state.fetch_one(
            """
            SELECT outcome_id, action_id, status, success, result, error_type,
                   error_message, started_at, completed_at, executor,
                   attempt_number, dry_run, executed, would_execute, created_at
            FROM action_outcomes
            WHERE action_id = ?
            ORDER BY created_at DESC, outcome_id DESC
            LIMIT 1
            """,
            (action_id,),
        )
        if row is None:
            return None
        return self._row_to_outcome(row)

    def list_outcomes(
        self,
        *,
        success: bool | None = None,
        limit: int | None = None,
        executed_only: bool = False,
    ) -> list[ActionOutcome]:
        clauses: list[str] = []
        params: list[Any] = []
        if success is not None:
            clauses.append("success = ?")
            params.append(1 if success else 0)
        if executed_only:
            clauses.append("executed = 1")
        query = """
            SELECT outcome_id, action_id, status, success, result, error_type,
                   error_message, started_at, completed_at, executor,
                   attempt_number, dry_run, executed, would_execute, created_at
            FROM action_outcomes
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC, outcome_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_outcome(row) for row in rows]

    def add_event(
        self,
        action_id: str,
        event_type: str,
        details: dict[str, Any] | None = None,
        *,
        event_id: str | None = None,
    ) -> ActionEvent:
        if event_type not in EVENT_TYPES:
            raise AgencyError(f"Invalid event_type: {event_type}")
        if event_id is None:
            event_id = f"event-{uuid4().hex}"
        now = _now()
        payload = details or {}
        _assert_safe_values(payload)
        event = ActionEvent(
            event_id=event_id,
            action_id=action_id,
            event_type=event_type,
            details=payload,
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO action_events (
                event_id, action_id, event_type, details, created_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.action_id,
                event.event_type,
                json.dumps(event.details),
                event.created_at,
            ),
        )
        return event

    def list_events(self, action_id: str) -> list[ActionEvent]:
        rows = self.state.fetch_all(
            """
            SELECT event_id, action_id, event_type, details, created_at
            FROM action_events
            WHERE action_id = ?
            ORDER BY created_at ASC, event_id ASC
            """,
            (action_id,),
        )
        return [
            ActionEvent(
                event_id=row[0],
                action_id=row[1],
                event_type=row[2],
                details=json.loads(row[3] or "{}"),
                created_at=row[4],
            )
            for row in rows
        ]

    def _row_to_action(self, row: tuple[Any, ...]) -> ActionRequest:
        return ActionRequest(
            action_id=row[0],
            intent_id=row[1],
            capability_id=row[2],
            status=row[3],
            parameters=json.loads(row[4] or "{}"),
            requested_by=row[5],
            approval_required=bool(row[6]),
            approval_status=row[7],
            risk_level=row[8],
            dry_run=bool(row[9]),
            idempotency_key=row[10],
            max_attempts=row[11],
            attempt_count=row[12],
            created_at=row[13],
            updated_at=row[14],
        )

    def _row_to_outcome(self, row: tuple[Any, ...]) -> ActionOutcome:
        return ActionOutcome(
            outcome_id=row[0],
            action_id=row[1],
            status=row[2],
            success=bool(row[3]),
            result=json.loads(row[4]) if row[4] is not None else None,
            error_type=row[5],
            error_message=row[6],
            started_at=row[7],
            completed_at=row[8],
            executor=row[9],
            attempt_number=row[10],
            dry_run=bool(row[11]),
            executed=bool(row[12]),
            would_execute=bool(row[13]),
            created_at=row[14],
        )


class AgencyService:
    """Controlled orchestration for intents, approvals, and execution."""

    def __init__(
        self,
        state: SandyState,
        *,
        agency_enabled: bool = True,
        require_approval_for_high_risk: bool = True,
        require_approval_for_medium_risk: bool = False,
        max_action_attempts: int = 1,
        recent_action_limit: int = 5,
        register_default_test_capabilities: bool = True,
        security_service: Any | None = None,
        allow_privileged_authority: bool = False,
    ) -> None:
        self.state = state
        self.capabilities = CapabilityStore(state)
        self.store = AgencyStore(state)
        self.agency_enabled = agency_enabled
        self.require_approval_for_high_risk = require_approval_for_high_risk
        self.require_approval_for_medium_risk = require_approval_for_medium_risk
        self.max_action_attempts = min(
            max(1, max_action_attempts), MAX_ATTEMPTS_HARD_CAP
        )
        self.recent_action_limit = max(1, recent_action_limit)
        self._executors: dict[str, ActionExecutor] = {
            TEST_ECHO_CAPABILITY_ID: EchoExecutor(),
            TEST_FAIL_CAPABILITY_ID: FailExecutor(),
            TEST_TIMEOUT_CAPABILITY_ID: TimeoutExecutor(),
        }
        self._register_defaults = register_default_test_capabilities
        self.security_service = security_service
        # When True, create_action may establish system/sandy authority.
        # Kernel/local fixtures set True; untrusted callers should leave False.
        self.allow_privileged_authority = allow_privileged_authority
        # Kernel-owned runtimes set this to RECOVERING before store recovery.
        # Standalone Agency fixtures remain READY-compatible for existing tests.
        self.runtime_readiness = "READY"
        self._execution_lock = threading.RLock()
        self._test_boundary_hook = None
        self._wrap_capability_registration()
        # Additive Phase 6 planning boundary.  It delegates capability and
        # executor authority back to this service and does not execute actions.
        from ..phase6 import Phase6ActionService

        self.phase6 = Phase6ActionService(self)

    def set_runtime_readiness(self, status: str) -> None:
        if status not in {"RECOVERING", "READY", "DEGRADED", "BLOCKED", "STOPPED"}:
            raise AgencyError("invalid runtime readiness")
        self.runtime_readiness = status

    def set_test_boundary_hook(self, hook: Any | None) -> None:
        """Install an explicit, test-only hook for legacy Agency boundaries.

        The hook is never discovered from user/model input.  The environment
        flag is only an enablement guard for isolated crash tests; callers must
        still inject the callback directly on this service instance.
        """
        if hook is not None and os.environ.get("SANDY_GATE4_TEST_HOOKS") != "1":
            raise AgencyError("Gate 4 test hooks are disabled")
        self._test_boundary_hook = hook

    def _require_runtime_mutation_ready(self) -> None:
        if self.runtime_readiness != "READY":
            raise AgencyError(
                f"runtime is not ready for mutation or dispatch: {self.runtime_readiness}"
            )

    def _wrap_capability_registration(self) -> None:
        original = self.capabilities.create_capability

        def _create_capability(*args: Any, **kwargs: Any) -> Capability:
            capability = original(*args, **kwargs)
            self._on_capability_registered(capability.capability_id)
            return capability

        self.capabilities.create_capability = _create_capability  # type: ignore[method-assign]

    def _on_capability_registered(self, capability_id: str) -> None:
        if self.security_service is None:
            return
        # System may execute newly registered capabilities; no wildcard grant.
        self.security_service.bootstrap_grant_capability_execute(
            SYSTEM_PRINCIPAL_ID, capability_id
        )
        if capability_id in {
            TEST_ECHO_CAPABILITY_ID,
            TEST_FAIL_CAPABILITY_ID,
            TEST_TIMEOUT_CAPABILITY_ID,
        }:
            self.security_service.bootstrap_grant_capability_execute(
                USER_PRINCIPAL_ID, capability_id
            )

    def initialize(self) -> None:
        self.capabilities.initialize()
        self.store.initialize()
        self.phase6.initialize()
        if self._register_defaults:
            self._ensure_test_capabilities()

    def _ensure_test_capabilities(self) -> None:
        if self.capabilities.get_capability(TEST_ECHO_CAPABILITY_ID) is None:
            self.capabilities.create_capability(
                TEST_ECHO_CAPABILITY_ID,
                "Echo Test",
                description="Harmless echo capability for Phase 1 agency tests",
                category="test",
                risk_level="low",
                enabled=True,
                requires_approval=False,
                source="system",
                input_schema={"message": "string"},
                output_schema={"echo": "string"},
                supported_operations=["echo"],
                limitations=["test-only", "no side effects"],
                version="1.0",
                provider="sandy",
                health_status="available",
            )
        if self.capabilities.get_capability(TEST_FAIL_CAPABILITY_ID) is None:
            self.capabilities.create_capability(
                TEST_FAIL_CAPABILITY_ID,
                "Fail Test",
                description="Harmless failing capability for Phase 1 agency tests",
                category="test",
                risk_level="low",
                enabled=True,
                requires_approval=False,
                source="system",
                supported_operations=["fail"],
                limitations=["test-only", "always fails"],
                version="1.0",
                provider="sandy",
                health_status="available",
            )
        if self.capabilities.get_capability(TEST_TIMEOUT_CAPABILITY_ID) is None:
            self.capabilities.create_capability(
                TEST_TIMEOUT_CAPABILITY_ID,
                "Timeout Test",
                description="Simulates unknown external outcome after timeout",
                category="test",
                risk_level="low",
                enabled=True,
                requires_approval=False,
                source="system",
                input_schema={"message": "string"},
                supported_operations=["timeout"],
                limitations=["test-only", "unknown outcome"],
                version="1.0",
                provider="sandy",
                health_status="available",
            )

    def register_executor(self, capability_id: str, executor: ActionExecutor) -> None:
        self._executors[capability_id] = executor

    def list_available_capabilities(self) -> list[Capability]:
        return self.capabilities.list_capabilities(enabled=True)

    def get_capability(self, capability_id: str) -> Capability | None:
        return self.capabilities.get_capability(capability_id)

    def find_capability(
        self,
        *,
        category: str | None = None,
        name_contains: str | None = None,
        enabled: bool | None = True,
    ) -> list[Capability]:
        items = self.capabilities.list_capabilities(enabled=enabled)
        if category is not None:
            items = [item for item in items if item.category == category]
        if name_contains is not None:
            needle = name_contains.lower()
            items = [
                item
                for item in items
                if needle in item.name.lower() or needle in item.capability_id.lower()
            ]
        return items

    def inspect_capability(self, capability_id: str) -> dict[str, Any]:
        capability = self.capabilities.get_capability(capability_id)
        if capability is None:
            raise AgencyError(f"Unknown capability: {capability_id}")
        requirements = self.capabilities.list_requirements(capability_id)
        health = self.capabilities.derive_health(capability)
        return {
            "capability": capability.to_dict(),
            "health_status": health,
            "requirements": [item.to_dict() for item in requirements],
            "executor_registered": capability_id in self._executors,
            "note": "Discovery only exposes registered capabilities.",
        }

    def check_capability_available(
        self, capability_id: str
    ) -> CapabilityValidationResult:
        capability = self.capabilities.get_capability(capability_id)
        if capability is None:
            return CapabilityValidationResult(
                available=False,
                enabled=False,
                requirements_met=False,
                requires_approval=False,
                risk_level=None,
                missing_requirements=(),
                reason="Capability is not registered",
                health_status="unavailable",
                capability_id=capability_id,
            )
        requirements = self.capabilities.list_requirements(capability_id)
        # Phase 1: required requirements are informational markers unless marked
        # as unmet via description prefix "[unmet]".
        missing = [
            item.description
            for item in requirements
            if item.required and item.description.startswith("[unmet]")
        ]
        health = self.capabilities.derive_health(capability)
        enabled = capability.enabled
        available = enabled and capability_id in self._executors and not missing
        reason = "Capability available"
        if not enabled:
            reason = "Capability is disabled"
        elif capability_id not in self._executors:
            reason = "No executor registered for capability"
            available = False
            health = "unavailable"
        elif missing:
            reason = "Required capability requirements unmet"
            available = False
        return CapabilityValidationResult(
            available=available,
            enabled=enabled,
            requirements_met=not missing,
            requires_approval=self._policy_requires_approval(capability),
            risk_level=capability.risk_level,
            missing_requirements=tuple(missing),
            reason=reason,
            health_status=health,
            capability_id=capability.capability_id,
        )

    def create_intent(self, *args: Any, **kwargs: Any) -> ActionIntent:
        capability_id = kwargs.get("capability_id")
        if capability_id is None and len(args) >= 3:
            capability_id = args[2]
        if capability_id is None:
            raise AgencyError("capability_id is required")
        if self.capabilities.get_capability(str(capability_id)) is None:
            raise AgencyError(f"Unknown capability: {capability_id}")
        return self.store.create_intent(*args, **kwargs)

    def create_action(
        self,
        intent_id: str,
        *,
        requested_by: str = "system",
        dry_run: bool = False,
        idempotency_key: str | None = None,
        max_attempts: int | None = None,
        parameters: dict[str, Any] | None = None,
        action_id: str | None = None,
    ) -> ActionRequest:
        intent = self.store.get_intent(intent_id)
        if intent is None:
            raise AgencyError(f"Unknown intent: {intent_id}")
        capability = self.capabilities.get_capability(intent.capability_id)
        if capability is None:
            raise AgencyError(f"Unknown capability: {intent.capability_id}")
        params = parameters if parameters is not None else intent.parameters
        requires_approval = self._policy_requires_approval(capability)
        initial_status = "awaiting_approval" if requires_approval else "proposed"
        approval_status = "pending" if requires_approval else None
        # Establish authority at creation — claims alone never become system.
        authority = requested_by
        if self.security_service is not None:
            try:
                authority = self.security_service.normalize_action_authority(
                    requested_by,
                    allow_privileged=self.allow_privileged_authority,
                )
            except Exception as exc:  # noqa: BLE001
                raise AgencyError(str(exc)) from exc
        action = self.store.create_action(
            intent_id=intent.intent_id,
            capability_id=capability.capability_id,
            parameters=params,
            requested_by=authority,
            approval_required=requires_approval,
            approval_status=approval_status,
            risk_level=capability.risk_level,
            dry_run=dry_run,
            idempotency_key=idempotency_key,
            max_attempts=max_attempts or self.max_action_attempts,
            status=initial_status,
            action_id=action_id,
        )
        self.store.add_event(
            action.action_id,
            "action_created",
            {
                "intent_id": intent.intent_id,
                "capability_id": capability.capability_id,
                "approval_required": requires_approval,
                "dry_run": dry_run,
                "authority_principal_id": authority,
            },
        )
        if requires_approval:
            self.store.create_approval(
                action.action_id,
                "pending",
                reason="Approval required by capability policy",
            )
            self.store.add_event(
                action.action_id,
                "approval_requested",
                {"risk_level": capability.risk_level},
            )
        return action

    def inspect_action(self, action_id: str) -> dict[str, Any]:
        action = self.store.get_action(action_id)
        if action is None:
            raise AgencyError(f"Unknown action: {action_id}")
        intent = self.store.get_intent(action.intent_id)
        outcome = self.store.get_latest_outcome(action_id)
        return {
            "action": action.to_dict(),
            "intent": intent.to_dict() if intent else None,
            "approvals": [item.to_dict() for item in self.store.list_approvals(action_id)],
            "outcome": outcome.to_dict() if outcome else None,
            "events": [item.to_dict() for item in self.store.list_events(action_id)],
        }

    def check_permission(self, action_id: str) -> PermissionResult:
        if not self.agency_enabled:
            result = PermissionResult(
                allowed=False,
                reason="Agency framework is disabled",
                requires_approval=False,
                capability_id=None,
                risk_level=None,
                approval_satisfied=False,
            )
            return result
        action = self.store.get_action(action_id)
        if action is None:
            return PermissionResult(
                allowed=False,
                reason="Unknown action",
                requires_approval=False,
                capability_id=None,
                risk_level=None,
                approval_satisfied=False,
            )
        if action.status in {"denied", "cancelled", "succeeded", "unknown"}:
            return PermissionResult(
                allowed=False,
                reason=f"Action status prevents execution: {action.status}",
                requires_approval=action.approval_required,
                capability_id=action.capability_id,
                risk_level=action.risk_level,
                approval_satisfied=action.approval_status == "approved",
            )
        capability = self.capabilities.get_capability(action.capability_id)
        if capability is None:
            return PermissionResult(
                allowed=False,
                reason="Unknown capability",
                requires_approval=False,
                capability_id=action.capability_id,
                risk_level=None,
                approval_satisfied=False,
            )
        if action.capability_id != capability.capability_id:
            return PermissionResult(
                allowed=False,
                reason="Capability mismatch",
                requires_approval=True,
                capability_id=action.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=False,
            )
        if not capability.enabled:
            return PermissionResult(
                allowed=False,
                reason="Capability is disabled",
                requires_approval=capability.requires_approval,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=False,
            )
        if action.capability_id not in self._executors:
            return PermissionResult(
                allowed=False,
                reason="No executor registered for capability",
                requires_approval=True,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=False,
            )
        try:
            _validate_parameters(action.parameters)
        except AgencyError as exc:
            return PermissionResult(
                allowed=False,
                reason=str(exc),
                requires_approval=action.approval_required,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=False,
            )
        requires_approval = self._policy_requires_approval(capability)
        # Action cannot lower approval requirement below policy.
        if requires_approval and not action.approval_required:
            return PermissionResult(
                allowed=False,
                reason="Action cannot bypass approval policy",
                requires_approval=True,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=False,
            )
        approval_satisfied = True
        if action.approval_required:
            approval_satisfied = action.approval_status == "approved"
            if not approval_satisfied:
                return PermissionResult(
                    allowed=False,
                    reason="Approval required but not granted",
                    requires_approval=True,
                    capability_id=capability.capability_id,
                    risk_level=capability.risk_level,
                    approval_satisfied=False,
                )
            # Approval freshness: approved parameters must still match.
            approved_rows = [
                item
                for item in self.store.list_approvals(action_id)
                if item.status == "approved"
            ]
            if approved_rows:
                latest = approved_rows[-1]
                if latest.parameters_digest:
                    current_digest = parameters_digest(action.parameters)
                    if latest.parameters_digest != current_digest:
                        return PermissionResult(
                            allowed=False,
                            reason=(
                                "Approval no longer matches action parameters "
                                "(stale approval)"
                            ),
                            requires_approval=True,
                            capability_id=capability.capability_id,
                            risk_level=capability.risk_level,
                            approval_satisfied=False,
                        )
        if action.status == "failed" and action.attempt_count >= action.max_attempts:
            return PermissionResult(
                allowed=False,
                reason="Maximum attempts exhausted",
                requires_approval=action.approval_required,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=approval_satisfied,
            )
        if action.status not in {"proposed", "approved", "failed"}:
            if action.status == "awaiting_approval":
                return PermissionResult(
                    allowed=False,
                    reason="Action is awaiting approval",
                    requires_approval=True,
                    capability_id=capability.capability_id,
                    risk_level=capability.risk_level,
                    approval_satisfied=False,
                )
            return PermissionResult(
                allowed=False,
                reason=f"Action status prevents execution: {action.status}",
                requires_approval=action.approval_required,
                capability_id=capability.capability_id,
                risk_level=capability.risk_level,
                approval_satisfied=approval_satisfied,
            )
        # Align preview with Security control plane when wired.
        if self.security_service is not None:
            try:
                principal_id = self.security_service.resolve_established_principal(
                    action.requested_by
                )
            except Exception as exc:  # noqa: BLE001
                return PermissionResult(
                    allowed=False,
                    reason=str(exc),
                    requires_approval=action.approval_required,
                    capability_id=capability.capability_id,
                    risk_level=capability.risk_level,
                    approval_satisfied=approval_satisfied,
                )
            approvals = [
                item
                for item in self.store.list_approvals(action_id)
                if item.status == "approved"
            ]
            latest_approval = approvals[-1] if approvals else None
            security_decision = self.security_service.authorize_action_execution(
                principal_id=principal_id,
                action_id=action.action_id,
                capability_id=action.capability_id,
                capability_enabled=bool(capability.enabled),
                approval_required=action.approval_required,
                approval_status=action.approval_status,
                approval_action_id=(
                    latest_approval.action_id if latest_approval else None
                ),
                capability_registered=action.capability_id in self._executors,
            )
            if not security_decision.allowed:
                return PermissionResult(
                    allowed=False,
                    reason=security_decision.reason,
                    requires_approval=action.approval_required,
                    capability_id=capability.capability_id,
                    risk_level=capability.risk_level,
                    approval_satisfied=approval_satisfied,
                )
        return PermissionResult(
            allowed=True,
            reason="Permission granted",
            requires_approval=action.approval_required,
            capability_id=capability.capability_id,
            risk_level=capability.risk_level,
            approval_satisfied=approval_satisfied,
        )

    def request_approval(self, action_id: str, *, reason: str = "") -> ActionRequest:
        action = self._require_action(action_id)
        if not action.approval_required:
            raise AgencyError("Action does not require approval")
        if action.status not in {"proposed", "awaiting_approval"}:
            raise AgencyError(
                f"Cannot request approval from status: {action.status}"
            )
        if action.status == "proposed":
            action = self.store.update_action_status(
                action_id,
                "awaiting_approval",
                approval_status="pending",
            )
        self.store.create_approval(
            action_id,
            "pending",
            reason=reason or "Approval requested",
        )
        self.store.add_event(
            action_id,
            "approval_requested",
            {"reason": reason or "Approval requested"},
        )
        return action

    def approve_action(
        self,
        action_id: str,
        *,
        approved_by: str = "user",
        reason: str = "",
    ) -> ActionRequest:
        action = self._require_action(action_id)
        if action.status not in {"proposed", "awaiting_approval"}:
            raise AgencyError(f"Cannot approve from status: {action.status}")
        authority = approved_by
        if self.security_service is not None:
            try:
                authority = self.security_service.normalize_action_authority(
                    approved_by,
                    allow_privileged=self.allow_privileged_authority,
                )
                decision = self.security_service.authorize(
                    authority, "approve", "action"
                )
            except Exception as exc:  # noqa: BLE001
                raise AgencyError(str(exc)) from exc
            if not decision.allowed:
                self.security_service.record_event(
                    "authorization_denied",
                    reason=decision.reason,
                    principal_id=authority,
                    resource="action",
                    operation="approve",
                    action_id=action_id,
                    decision="denied",
                )
                raise AgencyError(decision.reason)
        digest = parameters_digest(action.parameters)
        self.store.create_approval(
            action_id,
            "approved",
            approved_by=authority,
            reason=reason or "Approved",
            parameters_digest=digest,
        )
        updated = self.store.update_action_status(
            action_id,
            "approved",
            approval_status="approved",
        )
        self.store.add_event(
            action_id,
            "approval_granted",
            {
                "approved_by": authority,
                "reason": reason or "Approved",
                "parameters_digest": digest,
            },
        )
        return updated

    def deny_action(
        self,
        action_id: str,
        *,
        approved_by: str = "user",
        reason: str = "",
    ) -> ActionRequest:
        action = self._require_action(action_id)
        if action.status not in {"proposed", "awaiting_approval"}:
            raise AgencyError(f"Cannot deny from status: {action.status}")
        authority = approved_by
        if self.security_service is not None:
            try:
                authority = self.security_service.normalize_action_authority(
                    approved_by,
                    allow_privileged=self.allow_privileged_authority,
                )
                decision = self.security_service.authorize(
                    authority, "approve", "action"
                )
            except Exception as exc:  # noqa: BLE001
                raise AgencyError(str(exc)) from exc
            if not decision.allowed:
                raise AgencyError(decision.reason)
        self.store.create_approval(
            action_id,
            "denied",
            approved_by=authority,
            reason=reason or "Denied",
        )
        updated = self.store.update_action_status(
            action_id,
            "denied",
            approval_status="denied",
        )
        self.store.add_event(
            action_id,
            "approval_denied",
            {"approved_by": authority, "reason": reason or "Denied"},
        )
        return updated

    def cancel_action(self, action_id: str, *, reason: str = "") -> ActionRequest:
        action = self._require_action(action_id)
        if action.status in {
            "executing",
            "succeeded",
            "failed",
            "unknown",
            "denied",
            "cancelled",
        }:
            # Phase 1: executing → cancelled is not guaranteed / not supported.
            raise AgencyError(f"Cannot cancel from status: {action.status}")
        updated = self.store.update_action_status(action_id, "cancelled")
        self.store.add_event(
            action_id,
            "action_cancelled",
            {"reason": reason or "Cancelled"},
        )
        return updated

    def preview_action(self, action_id: str) -> ActionOutcome:
        action = self._require_action(action_id)
        permission = self.check_permission(action_id)
        self.store.add_event(
            action_id,
            "permission_checked",
            permission.to_dict(),
        )
        started = _now()
        completed = _now()
        would_execute = permission.allowed
        outcome = self.store.create_outcome(
            action_id,
            status="preview",
            success=False,
            result={
                "preview": True,
                "would_execute": would_execute,
                "executed": False,
                "permission": permission.to_dict(),
                "capability_id": action.capability_id,
                "parameters": action.parameters,
            },
            error_type=None if would_execute else "permission_denied",
            error_message=None if would_execute else permission.reason,
            started_at=started,
            completed_at=completed,
            executor="preview",
            attempt_number=action.attempt_count,
            dry_run=True,
            executed=False,
            would_execute=would_execute,
        )
        self.store.add_event(
            action_id,
            "preview_completed",
            {
                "would_execute": would_execute,
                "executed": False,
                "outcome_id": outcome.outcome_id,
            },
        )
        return outcome

    def execute_action(self, action_id: str) -> ActionOutcome:
        with self._execution_lock:
            return self._execute_action_unlocked(action_id)

    def _execute_action_unlocked(self, action_id: str) -> ActionOutcome:
        self._require_runtime_mutation_ready()
        action = self._require_action(action_id)
        # Idempotency: return existing successful executed outcome.
        if action.status == "succeeded":
            existing = self.store.get_latest_outcome(action_id)
            if existing is not None and existing.executed and existing.success:
                return existing
            raise AgencyError("Action already succeeded without executable outcome")
        if action.idempotency_key:
            sibling = self.store.get_action_by_idempotency_key(action.idempotency_key)
            if sibling is not None and sibling.action_id != action.action_id:
                raise AgencyError("Idempotency key already used by another action")
            if sibling is not None and sibling.status == "succeeded":
                existing = self.store.get_latest_outcome(sibling.action_id)
                if existing is not None:
                    return existing

        # Dry-run actions never invoke the executor.
        if action.dry_run:
            return self.preview_action(action_id)

        if action.status == "cancelled":
            raise AgencyError("Cancelled actions cannot execute")

        # Failed actions may retry only with remaining attempts — still security-gated.
        # Unknown outcomes must NOT auto-retry (external side effects may have occurred).
        if action.status == "unknown":
            existing = self.store.get_latest_outcome(action_id)
            if existing is not None and existing.status == "unknown":
                return existing
            raise AgencyError(
                "Action outcome is unknown; blind retry is not allowed"
            )
        if action.status == "failed":
            if action.attempt_count >= action.max_attempts:
                raise AgencyError("Maximum attempts exhausted")
            if action.risk_level == "critical":
                raise AgencyError("Critical actions cannot be retried")
            self.store.add_event(action_id, "retry_requested", {})
            action = self.store.update_action_status(action_id, "approved")

        permission = self.check_permission(action_id)
        self.store.add_event(action_id, "permission_checked", permission.to_dict())
        if not permission.allowed:
            raise AgencyError(permission.reason)

        # Security control plane is mandatory for real execution.
        if self.security_service is None:
            raise AgencyError("Security control plane required for execution")

        def _security_gate() -> None:
            current = self._require_action(action_id)
            if current.status == "cancelled":
                raise AgencyError("Cancelled actions cannot execute")
            capability = self.capabilities.get_capability(current.capability_id)
            try:
                principal_id = self.security_service.resolve_established_principal(
                    current.requested_by
                )
            except Exception as exc:  # noqa: BLE001
                raise AgencyError(str(exc)) from exc
            approvals = [
                item
                for item in self.store.list_approvals(action_id)
                if item.status == "approved"
            ]
            latest_approval = approvals[-1] if approvals else None
            if (
                current.approval_required
                and latest_approval is not None
                and latest_approval.parameters_digest
            ):
                if latest_approval.parameters_digest != parameters_digest(
                    current.parameters
                ):
                    raise AgencyError(
                        "Approval no longer matches action parameters (stale approval)"
                    )
            # Persisted approval status only — ignore caller-supplied claims.
            approval_status = current.approval_status
            security_decision = self.security_service.authorize_action_execution(
                principal_id=principal_id,
                action_id=current.action_id,
                capability_id=current.capability_id,
                capability_enabled=bool(capability.enabled) if capability else False,
                approval_required=current.approval_required,
                approval_status=approval_status,
                approval_action_id=(
                    latest_approval.action_id if latest_approval else None
                ),
                capability_registered=capability is not None
                and current.capability_id in self._executors,
            )
            if not security_decision.allowed:
                raise AgencyError(security_decision.reason)

        _security_gate()

        # Transition to executing.
        if action.status == "proposed":
            action = self.store.update_action_status(action_id, "approved")
        action = self.store.update_action_status(
            action_id,
            "executing",
            attempt_count=action.attempt_count + 1,
        )
        self.store.add_event(
            action_id,
            "execution_started",
            {"attempt_number": action.attempt_count},
        )

        # Final security re-check immediately before executor invocation (TOCTOU).
        _security_gate()
        action = self._require_action(action_id)
        if action.capability_id not in self._executors:
            raise AgencyError("No executor registered for capability")
        executor = self._executors[action.capability_id]
        if self._test_boundary_hook is not None:
            self._test_boundary_hook("before_legacy_executor", action_id)
        started = _now()
        try:
            raw_result = executor.execute(action)
            result = _serialize_result(raw_result)
            completed = _now()
            outcome = self.store.create_outcome(
                action_id,
                status="succeeded",
                success=True,
                result=result,
                started_at=started,
                completed_at=completed,
                executor=getattr(executor, "name", action.capability_id),
                attempt_number=action.attempt_count,
                dry_run=False,
                executed=True,
                would_execute=True,
            )
            self.store.update_action_status(action_id, "succeeded")
            if self._test_boundary_hook is not None:
                self._test_boundary_hook("after_legacy_outcome_commit", action_id)
            self.store.add_event(
                action_id,
                "execution_succeeded",
                {"outcome_id": outcome.outcome_id},
            )
            return outcome
        except TimeoutError as exc:
            # Request may have reached an external system — do not classify as failed.
            completed = _now()
            outcome = self.store.create_outcome(
                action_id,
                status="unknown",
                success=False,
                result=None,
                error_type="TimeoutError",
                error_message=str(exc)[:500],
                started_at=started,
                completed_at=completed,
                executor=getattr(executor, "name", action.capability_id),
                attempt_number=action.attempt_count,
                dry_run=False,
                executed=True,
                would_execute=True,
            )
            self.store.update_action_status(action_id, "unknown")
            self.store.add_event(
                action_id,
                "execution_unknown",
                {
                    "outcome_id": outcome.outcome_id,
                    "error_type": "TimeoutError",
                },
            )
            return outcome
        except Exception as exc:  # noqa: BLE001 - capture structured failure
            completed = _now()
            outcome = self.store.create_outcome(
                action_id,
                status="failed",
                success=False,
                result=None,
                error_type=type(exc).__name__,
                error_message=str(exc)[:500],
                started_at=started,
                completed_at=completed,
                executor=getattr(executor, "name", action.capability_id),
                attempt_number=action.attempt_count,
                dry_run=False,
                executed=True,
                would_execute=True,
            )
            self.store.update_action_status(action_id, "failed")
            self.store.add_event(
                action_id,
                "execution_failed",
                {
                    "outcome_id": outcome.outcome_id,
                    "error_type": type(exc).__name__,
                },
            )
            return outcome
    def get_outcome(self, action_id: str) -> ActionOutcome | None:
        return self.store.get_latest_outcome(action_id)

    def list_action_history(self, action_id: str) -> list[ActionEvent]:
        return self.store.list_events(action_id)

    def explain_action(self, action_id: str) -> dict[str, Any]:
        action = self._require_action(action_id)
        intent = self.store.get_intent(action.intent_id)
        capability = self.capabilities.get_capability(action.capability_id)
        permission = self.check_permission(action_id)
        outcome = self.store.get_latest_outcome(action_id)
        execution_state = self._execution_state(action, outcome)
        return {
            "action": action.to_dict(),
            "intent": intent.to_dict() if intent else None,
            "capability": capability.to_dict() if capability else None,
            "why_proposed": {
                "description": intent.description if intent else None,
                "reason": intent.reason if intent else None,
                "goal_ids": list(intent.goal_ids) if intent else [],
                "plan_id": intent.plan_id if intent else None,
                "step_id": intent.step_id if intent else None,
                "decision_id": intent.decision_id if intent else None,
                "reasoning_record_id": (
                    intent.reasoning_record_id if intent else None
                ),
            },
            "why_approval_required": {
                "approval_required": action.approval_required,
                "risk_level": action.risk_level,
                "capability_requires_approval": (
                    capability.requires_approval if capability else None
                ),
                "policy": {
                    "require_approval_for_high_risk": self.require_approval_for_high_risk,
                    "require_approval_for_medium_risk": (
                        self.require_approval_for_medium_risk
                    ),
                },
            },
            "permission": permission.to_dict(),
            "execution_state": execution_state,
            "outcome": outcome.to_dict() if outcome else None,
            "events": [item.to_dict() for item in self.store.list_events(action_id)],
            "note": "Personality does not affect authorization.",
        }

    def context_slice(self) -> dict[str, Any]:
        pending = self.store.list_actions(status="proposed", limit=self.recent_action_limit)
        awaiting = self.store.list_actions(
            status="awaiting_approval", limit=self.recent_action_limit
        )
        recent_outcomes = self.store.list_outcomes(
            executed_only=True, limit=self.recent_action_limit
        )
        recent_failures = self.store.list_outcomes(
            success=False, executed_only=True, limit=self.recent_action_limit
        )
        return {
            "pending_actions": pending,
            "awaiting_approval_actions": awaiting,
            "recent_action_outcomes": recent_outcomes,
            "recent_action_failures": recent_failures,
        }

    def _policy_requires_approval(self, capability: Capability) -> bool:
        if capability.risk_level == "critical":
            return True
        if capability.risk_level == "high" and self.require_approval_for_high_risk:
            return True
        if capability.risk_level == "medium":
            if self.require_approval_for_medium_risk:
                return True
            return capability.requires_approval
        # low risk: follow capability configuration
        return capability.requires_approval

    def _require_action(self, action_id: str) -> ActionRequest:
        action = self.store.get_action(action_id)
        if action is None:
            raise AgencyError(f"Unknown action: {action_id}")
        return action

    @staticmethod
    def _execution_state(
        action: ActionRequest, outcome: ActionOutcome | None
    ) -> str:
        if action.status == "cancelled":
            return "cancelled"
        if action.status == "denied":
            return "denied"
        if outcome is not None and outcome.dry_run and not outcome.executed:
            return "not_attempted"
        if action.status == "succeeded" and outcome and outcome.executed:
            return "succeeded"
        if action.status == "failed" and outcome and outcome.executed:
            return "failed"
        if action.status == "unknown" and outcome and outcome.executed:
            return "unknown"
        if action.status == "executing":
            return "attempted"
        if outcome is not None and outcome.executed:
            return "attempted" if not outcome.success else "succeeded"
        return "not_attempted"
