from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


TRUST_LEVELS = frozenset({"untrusted", "external", "standard", "trusted", "system"})
PRINCIPAL_TYPES = frozenset(
    {"user", "sandy", "system", "agent", "interface", "capability"}
)
PRINCIPAL_STATUSES = frozenset({"active", "disabled", "revoked"})
OPERATIONS = frozenset(
    {
        "read",
        "write",
        "create",
        "update",
        "delete",
        "execute",
        "approve",
        "inspect",
        "export",
        "import",
        "apply_learning",
        "change_policy",
        "change_permission",
        "change_trust",
    }
)
RESOURCE_TYPES = frozenset(
    {
        "memory",
        "knowledge",
        "conversation",
        "context",
        "goal",
        "value",
        "motivation",
        "plan",
        "decision",
        "prediction",
        "personality",
        "relationship",
        "capability",
        "agent",
        "action",
        "approval",
        "learning_signal",
        "interface",
        "session",
        "audit",
        "configuration",
        "secret",
        "database",
        "security",
        "permission",
        "policy",
        "principal",
    }
)
CLASSIFICATIONS = frozenset(
    {"public", "internal", "personal", "sensitive", "secret"}
)
SECURITY_EVENT_TYPES = frozenset(
    {
        "authorization_requested",
        "authorization_allowed",
        "authorization_denied",
        "principal_created",
        "principal_disabled",
        "principal_revoked",
        "permission_granted",
        "permission_denied",
        "capability_access_allowed",
        "capability_access_denied",
        "approval_validated",
        "approval_rejected",
        "security_policy_changed",
        "sensitive_data_accessed",
        "sensitive_data_denied",
        "secret_access_denied",
        "agent_authorization_denied",
        "learning_application_denied",
        "security_violation",
        "audit_verification_failed",
    }
)

DEFAULT_POLICY_ID = "policy-primary"
DEFAULT_POLICY_VERSION = "1.0.0"
USER_PRINCIPAL_ID = "user-primary"
SANDY_PRINCIPAL_ID = "sandy-primary"
SYSTEM_PRINCIPAL_ID = "system-primary"

DEFAULT_CLASSIFICATION: dict[str, str] = {
    "conversation": "personal",
    "memory": "personal",
    "knowledge": "personal",
    "context": "sensitive",
    "goal": "personal",
    "value": "personal",
    "motivation": "sensitive",
    "relationship": "sensitive",
    "personality": "internal",
    "preference": "personal",
    "plan": "personal",
    "decision": "personal",
    "prediction": "internal",
    "capability": "internal",
    "action": "sensitive",
    "approval": "sensitive",
    "learning_signal": "sensitive",
    "audit": "sensitive",
    "configuration": "sensitive",
    "secret": "secret",
    "security": "sensitive",
    "agent": "internal",
    "interface": "internal",
    "session": "personal",
}

SENSITIVE_PATTERNS = (
    re.compile(r"(?i)(api[_-]?key|password|secret|token|bearer)\s*[:=]\s*\S+"),
    re.compile(r"(?i)sk-[a-zA-Z0-9]{8,}"),
)


class SecurityError(ValueError):
    """Raised for invalid security operations. Fail closed."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact_text(value: str) -> str:
    text = value
    for pattern in SENSITIVE_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def resource_type_of(resource: str) -> str:
    if ":" in resource:
        return resource.split(":", 1)[0]
    return resource


@dataclass(frozen=True)
class SecurityPrincipal:
    principal_id: str
    principal_type: str
    name: str
    trust_level: str
    status: str
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PermissionGrant:
    grant_id: str
    principal_id: str
    operation: str
    resource: str
    allowed: bool
    source: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PermissionDecision:
    allowed: bool
    reason: str
    policy_id: str
    policy_version: str
    principal_id: str
    operation: str
    resource: str
    requires_approval: bool
    created_at: str
    decision_id: str = field(default_factory=lambda: f"decision-{uuid4().hex}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SecurityPolicy:
    policy_id: str
    name: str
    version: str
    default_decision: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SecurityEvent:
    event_id: str
    event_type: str
    principal_id: str | None
    operation: str | None
    resource: str | None
    action_id: str | None
    decision: str | None
    reason: str
    correlation_id: str | None
    previous_hash: str
    event_hash: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SecurityStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS security_principals (
                principal_id TEXT PRIMARY KEY,
                principal_type TEXT NOT NULL,
                name TEXT NOT NULL,
                trust_level TEXT NOT NULL,
                status TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS security_policies (
                policy_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                version TEXT NOT NULL,
                default_decision TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS security_permissions (
                grant_id TEXT PRIMARY KEY,
                principal_id TEXT NOT NULL,
                operation TEXT NOT NULL,
                resource TEXT NOT NULL,
                allowed INTEGER NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (principal_id) REFERENCES security_principals(principal_id),
                UNIQUE(principal_id, operation, resource)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS security_events (
                event_id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                principal_id TEXT,
                operation TEXT,
                resource TEXT,
                action_id TEXT,
                decision TEXT,
                reason TEXT NOT NULL,
                correlation_id TEXT,
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_security_events_created
            ON security_events (created_at)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_security_events_corr
            ON security_events (correlation_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_security_permissions_principal
            ON security_permissions (principal_id)
            """
        )


class SecurityService:
    """Default-deny authorization, principals, classification, and audit."""

    def __init__(self, state: SandyState) -> None:
        self.state = state
        self.store = SecurityStore(state)
        self._policy: SecurityPolicy | None = None

    def initialize(self) -> None:
        self.store.initialize()
        self._ensure_policy()
        self._ensure_default_principals()
        self._ensure_default_grants()

    def _ensure_policy(self) -> SecurityPolicy:
        row = self.state.fetch_one(
            """
            SELECT policy_id, name, version, default_decision, created_at, updated_at
            FROM security_policies WHERE policy_id = ?
            """,
            (DEFAULT_POLICY_ID,),
        )
        if row is None:
            now = _now()
            self.state.execute(
                """
                INSERT INTO security_policies (
                    policy_id, name, version, default_decision, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    DEFAULT_POLICY_ID,
                    "Sandy Default Deny Policy",
                    DEFAULT_POLICY_VERSION,
                    "deny",
                    now,
                    now,
                ),
            )
            row = self.state.fetch_one(
                """
                SELECT policy_id, name, version, default_decision, created_at, updated_at
                FROM security_policies WHERE policy_id = ?
                """,
                (DEFAULT_POLICY_ID,),
            )
        assert row is not None
        self._policy = SecurityPolicy(
            policy_id=row[0],
            name=row[1],
            version=row[2],
            default_decision=row[3],
            created_at=row[4],
            updated_at=row[5],
        )
        if self._policy.default_decision != "deny":
            raise SecurityError("Security policy must default deny")
        return self._policy

    def _ensure_default_principals(self) -> None:
        defaults = [
            (USER_PRINCIPAL_ID, "user", "Primary User", "standard"),
            (SANDY_PRINCIPAL_ID, "sandy", "Sandy", "trusted"),
            (SYSTEM_PRINCIPAL_ID, "system", "System", "system"),
        ]
        for principal_id, ptype, name, trust in defaults:
            if self.get_principal(principal_id) is None:
                self._bootstrap_create_principal(
                    principal_id,
                    ptype,
                    name,
                    trust_level=trust,
                    source="bootstrap",
                )

    def _ensure_default_grants(self) -> None:
        # Least-privilege defaults: NO wildcard execute on "capability".
        user_ops = [
            ("read", "memory"),
            ("write", "memory"),
            ("create", "memory"),
            ("read", "knowledge"),
            ("write", "knowledge"),
            ("create", "knowledge"),
            ("read", "conversation"),
            ("write", "conversation"),
            ("create", "conversation"),
            ("read", "context"),
            ("inspect", "context"),
            ("read", "goal"),
            ("create", "goal"),
            ("update", "goal"),
            ("read", "personality"),
            ("update", "personality"),
            ("execute", "capability:test.echo"),
            ("execute", "capability:test.fail"),
            ("approve", "action"),
            ("apply_learning", "learning_signal"),
            ("inspect", "audit"),
            ("read", "session"),
            ("create", "session"),
            ("read", "interface"),
            ("update", "configuration"),
            ("create", "agent"),
        ]
        for operation, resource in user_ops:
            self._bootstrap_grant_permission(
                USER_PRINCIPAL_ID, operation, resource, source="bootstrap"
            )
            self._bootstrap_grant_permission(
                SANDY_PRINCIPAL_ID, operation, resource, source="bootstrap"
            )
        system_ops = [
            ("change_policy", "policy"),
            ("change_permission", "permission"),
            ("change_trust", "principal"),
            ("create", "principal"),
            ("update", "principal"),
            ("create", "agent"),
            ("execute", "capability:test.echo"),
            ("execute", "capability:test.fail"),
            ("approve", "action"),
            ("inspect", "audit"),
            ("export", "database"),
        ]
        for operation, resource in system_ops:
            self._bootstrap_grant_permission(
                SYSTEM_PRINCIPAL_ID, operation, resource, source="bootstrap"
            )

    def get_policy(self) -> SecurityPolicy:
        if self._policy is None:
            return self._ensure_policy()
        return self._policy

    def _require_actor(self, actor_principal_id: str) -> SecurityPrincipal:
        actor = self.get_principal(actor_principal_id)
        if actor is None:
            raise SecurityError("Unknown actor principal")
        if actor.status != "active":
            raise SecurityError(f"Actor principal is {actor.status}")
        return actor

    def _bootstrap_create_principal(
        self,
        principal_id: str,
        principal_type: str,
        name: str,
        *,
        trust_level: str = "standard",
        status: str = "active",
        source: str = "bootstrap",
    ) -> SecurityPrincipal:
        """Initialization-only principal creation. Not a runtime admin API."""
        if principal_type not in PRINCIPAL_TYPES:
            raise SecurityError(f"Invalid principal_type: {principal_type}")
        if trust_level not in TRUST_LEVELS:
            raise SecurityError(f"Invalid trust_level: {trust_level}")
        if status not in PRINCIPAL_STATUSES:
            raise SecurityError(f"Invalid status: {status}")
        if self.get_principal(principal_id) is not None:
            raise SecurityError(f"Principal already exists: {principal_id}")
        if principal_type in {"agent", "interface", "capability"} and trust_level in {
            "system",
            "trusted",
        }:
            raise SecurityError("Bounded principal types cannot have privileged trust")
        now = _now()
        principal = SecurityPrincipal(
            principal_id=principal_id,
            principal_type=principal_type,
            name=name,
            trust_level=trust_level,
            status=status,
            source=source,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO security_principals (
                principal_id, principal_type, name, trust_level, status,
                source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                principal.principal_id,
                principal.principal_type,
                principal.name,
                principal.trust_level,
                principal.status,
                principal.source,
                principal.created_at,
                principal.updated_at,
            ),
        )
        self.record_event(
            "principal_created",
            reason=f"Bootstrap created principal {principal_id}",
            principal_id=principal_id,
        )
        return principal

    def _bootstrap_grant_permission(
        self,
        principal_id: str,
        operation: str,
        resource: str,
        *,
        source: str = "bootstrap",
        grant_id: str | None = None,
    ) -> PermissionGrant:
        """Initialization-only grant. Not a runtime admin API."""
        if self.get_principal(principal_id) is None:
            raise SecurityError(f"Unknown principal: {principal_id}")
        if operation not in OPERATIONS:
            raise SecurityError(f"Invalid operation: {operation}")
        rtype = resource_type_of(resource)
        if rtype not in RESOURCE_TYPES:
            raise SecurityError(f"Invalid resource type: {rtype}")
        # Never accept type-level capability execute wildcards.
        if operation == "execute" and resource == "capability":
            raise SecurityError(
                "Wildcard capability execute grants are not permitted"
            )
        existing = self.state.fetch_one(
            """
            SELECT grant_id FROM security_permissions
            WHERE principal_id=? AND operation=? AND resource=?
            """,
            (principal_id, operation, resource),
        )
        if existing is not None:
            return PermissionGrant(
                grant_id=existing[0],
                principal_id=principal_id,
                operation=operation,
                resource=resource,
                allowed=True,
                source=source,
                created_at=_now(),
            )
        if grant_id is None:
            grant_id = f"grant-{uuid4().hex}"
        now = _now()
        self.state.execute(
            """
            INSERT INTO security_permissions (
                grant_id, principal_id, operation, resource, allowed, source, created_at
            ) VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (grant_id, principal_id, operation, resource, source, now),
        )
        return PermissionGrant(
            grant_id=grant_id,
            principal_id=principal_id,
            operation=operation,
            resource=resource,
            allowed=True,
            source=source,
            created_at=now,
        )

    def create_principal(
        self,
        actor_principal_id: str,
        principal_id: str,
        principal_type: str,
        name: str,
        *,
        trust_level: str = "standard",
        status: str = "active",
        source: str = "runtime",
    ) -> SecurityPrincipal:
        """Runtime principal creation — requires authorized actor."""
        actor = self._require_actor(actor_principal_id)
        decision = self.authorize(actor_principal_id, "create", "principal")
        if not decision.allowed:
            self.record_event(
                "security_violation",
                reason="Unauthorized principal creation attempt",
                principal_id=actor_principal_id,
                operation="create",
                resource="principal",
                decision="denied",
            )
            raise SecurityError(decision.reason)

        # Privileged identities require system actor.
        privileged = principal_type == "system" or trust_level in {"system", "trusted"}
        if privileged and actor.principal_type != "system":
            self.record_event(
                "security_violation",
                reason="Non-system actor cannot create privileged principal",
                principal_id=actor_principal_id,
                operation="create",
                resource="principal",
                decision="denied",
            )
            raise SecurityError("Cannot create privileged principal")
        if principal_id == SYSTEM_PRINCIPAL_ID:
            raise SecurityError("Cannot create reserved system-primary principal")
        if actor_principal_id == principal_id:
            raise SecurityError("Cannot recreate own principal")
        if principal_type in {"agent", "interface", "capability"} and trust_level in {
            "system",
            "trusted",
        }:
            raise SecurityError("Bounded principal types cannot have privileged trust")
        if actor.principal_type == "sandy" and trust_level == "system":
            raise SecurityError("Sandy cannot self-escalate to system")

        return self._bootstrap_create_principal(
            principal_id,
            principal_type,
            name,
            trust_level=trust_level,
            status=status,
            source=source,
        )

    def get_principal(self, principal_id: str) -> SecurityPrincipal | None:
        row = self.state.fetch_one(
            """
            SELECT principal_id, principal_type, name, trust_level, status,
                   source, created_at, updated_at
            FROM security_principals WHERE principal_id = ?
            """,
            (principal_id,),
        )
        if row is None:
            return None
        return SecurityPrincipal(
            principal_id=row[0],
            principal_type=row[1],
            name=row[2],
            trust_level=row[3],
            status=row[4],
            source=row[5],
            created_at=row[6],
            updated_at=row[7],
        )

    def list_principals(self) -> list[SecurityPrincipal]:
        rows = self.state.fetch_all(
            """
            SELECT principal_id, principal_type, name, trust_level, status,
                   source, created_at, updated_at
            FROM security_principals ORDER BY principal_id ASC
            """
        )
        return [
            SecurityPrincipal(
                principal_id=row[0],
                principal_type=row[1],
                name=row[2],
                trust_level=row[3],
                status=row[4],
                source=row[5],
                created_at=row[6],
                updated_at=row[7],
            )
            for row in rows
        ]

    def set_principal_status(
        self,
        actor_principal_id: str,
        principal_id: str,
        status: str,
    ) -> SecurityPrincipal:
        actor = self._require_actor(actor_principal_id)
        decision = self.authorize(actor_principal_id, "update", "principal")
        if not decision.allowed:
            self.record_event(
                "security_violation",
                reason="Unauthorized principal lifecycle change",
                principal_id=actor_principal_id,
                operation="update",
                resource=f"principal:{principal_id}",
                decision="denied",
            )
            raise SecurityError(decision.reason)
        principal = self.get_principal(principal_id)
        if principal is None:
            raise SecurityError(f"Unknown principal: {principal_id}")
        if status not in PRINCIPAL_STATUSES:
            raise SecurityError(f"Invalid status: {status}")
        if principal.status == "revoked" and status == "active":
            raise SecurityError(
                "Revoked principal cannot be reactivated without admin API"
            )
        # Ordinary actors cannot disable/revoke system principal.
        if principal.principal_type == "system" and actor.principal_type != "system":
            raise SecurityError("Cannot modify system principal lifecycle")
        if actor_principal_id == principal_id and status in {"disabled", "revoked"}:
            # Self-disable of non-system is allowed only for user lowering own access;
            # self-reactivation or privilege games still require authorization above.
            if actor.principal_type == "system":
                raise SecurityError("System principal cannot disable itself")
        now = _now()
        self.state.execute(
            """
            UPDATE security_principals SET status=?, updated_at=? WHERE principal_id=?
            """,
            (status, now, principal_id),
        )
        event = "principal_revoked" if status == "revoked" else "principal_disabled"
        if status == "active":
            event = "principal_created"
        self.record_event(
            event if status != "active" else "principal_created",
            reason=f"Principal status set to {status}",
            principal_id=actor_principal_id,
            resource=f"principal:{principal_id}",
            operation="update",
        )
        updated = self.get_principal(principal_id)
        assert updated is not None
        return updated

    def change_trust_level(
        self,
        actor_principal_id: str,
        target_principal_id: str,
        trust_level: str,
    ) -> SecurityPrincipal:
        decision = self.authorize(
            actor_principal_id, "change_trust", "principal"
        )
        if not decision.allowed:
            raise SecurityError(decision.reason)
        if trust_level not in TRUST_LEVELS:
            raise SecurityError(f"Invalid trust_level: {trust_level}")
        target = self.get_principal(target_principal_id)
        if target is None:
            raise SecurityError(f"Unknown principal: {target_principal_id}")
        if target.principal_type in {"agent", "interface", "capability"} and trust_level in {
            "system",
            "trusted",
        }:
            raise SecurityError("Cannot escalate principal type to privileged trust")
        actor = self.get_principal(actor_principal_id)
        if actor is None or actor.principal_type != "system":
            if actor_principal_id == target_principal_id:
                raise SecurityError("Cannot change own trust level")
            raise SecurityError("Only system principal may change trust levels")
        if target_principal_id == SANDY_PRINCIPAL_ID and trust_level == "system":
            raise SecurityError("Sandy cannot be escalated to system")
        now = _now()
        self.state.execute(
            """
            UPDATE security_principals SET trust_level=?, updated_at=?
            WHERE principal_id=?
            """,
            (trust_level, now, target_principal_id),
        )
        self.record_event(
            "permission_granted",
            reason=f"Trust level set to {trust_level}",
            principal_id=actor_principal_id,
            resource=f"principal:{target_principal_id}",
            operation="change_trust",
        )
        updated = self.get_principal(target_principal_id)
        assert updated is not None
        return updated

    def grant_permission(
        self,
        actor_principal_id: str,
        principal_id: str,
        operation: str,
        resource: str,
        *,
        source: str = "runtime",
        grant_id: str | None = None,
    ) -> PermissionGrant:
        """Runtime permission grant — requires authorized actor."""
        actor = self._require_actor(actor_principal_id)
        decision = self.authorize(
            actor_principal_id, "change_permission", "permission"
        )
        if not decision.allowed:
            self.record_event(
                "permission_denied",
                reason="Unauthorized permission grant attempt",
                principal_id=actor_principal_id,
                operation="change_permission",
                resource=resource,
                decision="denied",
            )
            raise SecurityError(decision.reason)
        # No self-grant except by system actor.
        if actor_principal_id == principal_id and actor.principal_type != "system":
            self.record_event(
                "security_violation",
                reason="Self-grant denied",
                principal_id=actor_principal_id,
                operation=operation,
                resource=resource,
                decision="denied",
            )
            raise SecurityError("Principals cannot grant permissions to themselves")
        privileged_ops = {
            "change_policy",
            "change_permission",
            "change_trust",
            "export",
        }
        if operation in privileged_ops and actor.principal_type != "system":
            raise SecurityError("Only system may grant privileged operations")
        if operation == "execute" and resource == "capability":
            raise SecurityError(
                "Wildcard capability execute grants are not permitted"
            )
        grant = self._bootstrap_grant_permission(
            principal_id,
            operation,
            resource,
            source=source,
            grant_id=grant_id,
        )
        self.record_event(
            "permission_granted",
            reason=f"Granted {operation} on {resource}",
            principal_id=actor_principal_id,
            operation=operation,
            resource=resource,
            decision="allowed",
        )
        return grant

    def revoke_permission(
        self,
        actor_principal_id: str,
        principal_id: str,
        operation: str,
        resource: str,
    ) -> None:
        decision = self.authorize(
            actor_principal_id, "change_permission", "permission"
        )
        if not decision.allowed:
            raise SecurityError(decision.reason)
        self.state.execute(
            """
            DELETE FROM security_permissions
            WHERE principal_id=? AND operation=? AND resource=?
            """,
            (principal_id, operation, resource),
        )
        self.record_event(
            "permission_denied",
            reason=f"Revoked {operation} on {resource}",
            principal_id=actor_principal_id,
            operation=operation,
            resource=resource,
            decision="revoked",
        )

    def grant_capability_execute(
        self,
        actor_principal_id: str,
        principal_id: str,
        capability_id: str,
    ) -> PermissionGrant:
        return self.grant_permission(
            actor_principal_id,
            principal_id,
            "execute",
            f"capability:{capability_id}",
        )

    def bootstrap_grant_capability_execute(
        self, principal_id: str, capability_id: str
    ) -> PermissionGrant:
        """Trusted internal grant used when Agency registers a capability."""
        return self._bootstrap_grant_permission(
            principal_id,
            "execute",
            f"capability:{capability_id}",
            source="capability_registration",
        )

    def authorize(
        self,
        principal_id: str,
        operation: str,
        resource: str,
        *,
        action_id: str | None = None,
        correlation_id: str | None = None,
        requires_approval: bool = False,
        capability_enabled: bool | None = None,
    ) -> PermissionDecision:
        policy = self.get_policy()
        now = _now()
        self.record_event(
            "authorization_requested",
            reason="Authorization requested",
            principal_id=principal_id,
            operation=operation,
            resource=resource,
            action_id=action_id,
            correlation_id=correlation_id,
            decision="requested",
        )

        def deny(reason: str, event_type: str = "authorization_denied") -> PermissionDecision:
            decision = PermissionDecision(
                allowed=False,
                reason=redact_text(reason),
                policy_id=policy.policy_id,
                policy_version=policy.version,
                principal_id=principal_id,
                operation=operation,
                resource=resource,
                requires_approval=requires_approval,
                created_at=now,
            )
            self.record_event(
                event_type,
                reason=decision.reason,
                principal_id=principal_id,
                operation=operation,
                resource=resource,
                action_id=action_id,
                correlation_id=correlation_id,
                decision="denied",
            )
            return decision

        if operation not in OPERATIONS:
            return deny("Unknown operation")
        rtype = resource_type_of(resource)
        if rtype not in RESOURCE_TYPES:
            return deny("Unknown resource")

        principal = self.get_principal(principal_id)
        if principal is None:
            return deny("Unknown principal")
        if principal.status != "active":
            return deny(f"Principal is {principal.status}")

        # Privilege escalation operations are system-only.
        if operation in {"change_policy", "change_permission", "change_trust"}:
            if principal.principal_type != "system":
                return deny(
                    "Privilege escalation denied",
                    event_type="security_violation",
                )

        if operation == "execute" and rtype == "capability":
            if capability_enabled is False:
                return deny(
                    "Capability is disabled",
                    event_type="capability_access_denied",
                )

        if resource_type_of(resource) == "secret" and operation in {"read", "export"}:
            self.record_event(
                "secret_access_denied",
                reason="Secret access denied by default",
                principal_id=principal_id,
                operation=operation,
                resource=resource,
                correlation_id=correlation_id,
                decision="denied",
            )
            return deny("Secret access denied")

        # Explicit grant lookup: exact then type-level.
        grant = self._find_grant(principal_id, operation, resource)
        if grant is None or not grant.allowed:
            return deny("No explicit permission grant (default deny)")

        decision = PermissionDecision(
            allowed=True,
            reason="Permission granted by explicit policy grant",
            policy_id=policy.policy_id,
            policy_version=policy.version,
            principal_id=principal_id,
            operation=operation,
            resource=resource,
            requires_approval=requires_approval,
            created_at=now,
        )
        self.record_event(
            "authorization_allowed",
            reason=decision.reason,
            principal_id=principal_id,
            operation=operation,
            resource=resource,
            action_id=action_id,
            correlation_id=correlation_id,
            decision="allowed",
        )
        if operation == "execute" and rtype == "capability":
            self.record_event(
                "capability_access_allowed",
                reason="Capability access allowed",
                principal_id=principal_id,
                operation=operation,
                resource=resource,
                action_id=action_id,
                correlation_id=correlation_id,
                decision="allowed",
            )
        return decision

    def _find_grant(
        self, principal_id: str, operation: str, resource: str
    ) -> PermissionGrant | None:
        # Capability execute requires an exact capability:{id} grant — no type wildcard.
        if operation == "execute" and resource_type_of(resource) == "capability":
            candidates = (resource,) if ":" in resource else ()
        else:
            candidates = (resource, resource_type_of(resource))
        for candidate in candidates:
            row = self.state.fetch_one(
                """
                SELECT grant_id, principal_id, operation, resource, allowed, source, created_at
                FROM security_permissions
                WHERE principal_id=? AND operation=? AND resource=?
                """,
                (principal_id, operation, candidate),
            )
            if row is not None:
                return PermissionGrant(
                    grant_id=row[0],
                    principal_id=row[1],
                    operation=row[2],
                    resource=row[3],
                    allowed=bool(row[4]),
                    source=row[5],
                    created_at=row[6],
                )
        return None

    def authorize_action_execution(
        self,
        *,
        principal_id: str,
        action_id: str,
        capability_id: str,
        capability_enabled: bool,
        approval_required: bool,
        approval_status: str | None,
        approval_action_id: str | None = None,
        correlation_id: str | None = None,
        capability_registered: bool = True,
    ) -> PermissionDecision:
        if not capability_registered:
            self.record_event(
                "capability_access_denied",
                reason="Capability is not registered",
                principal_id=principal_id,
                action_id=action_id,
                resource=f"capability:{capability_id}",
                correlation_id=correlation_id,
                decision="denied",
            )
            return PermissionDecision(
                allowed=False,
                reason="Capability is not registered",
                policy_id=self.get_policy().policy_id,
                policy_version=self.get_policy().version,
                principal_id=principal_id,
                operation="execute",
                resource=f"capability:{capability_id}",
                requires_approval=approval_required,
                created_at=_now(),
            )
        # Approval binding check — status must come from persisted Agency state.
        if approval_required:
            if approval_status != "approved":
                self.record_event(
                    "approval_rejected",
                    reason="Approval required but not granted",
                    principal_id=principal_id,
                    action_id=action_id,
                    resource=f"capability:{capability_id}",
                    correlation_id=correlation_id,
                    decision="denied",
                )
                return PermissionDecision(
                    allowed=False,
                    reason="Approval required but not granted",
                    policy_id=self.get_policy().policy_id,
                    policy_version=self.get_policy().version,
                    principal_id=principal_id,
                    operation="execute",
                    resource=f"capability:{capability_id}",
                    requires_approval=True,
                    created_at=_now(),
                )
            if approval_action_id is None or approval_action_id != action_id:
                self.record_event(
                    "approval_rejected",
                    reason="Approval bound to a different action",
                    principal_id=principal_id,
                    action_id=action_id,
                    correlation_id=correlation_id,
                    decision="denied",
                )
                return PermissionDecision(
                    allowed=False,
                    reason="Approval bound to a different action",
                    policy_id=self.get_policy().policy_id,
                    policy_version=self.get_policy().version,
                    principal_id=principal_id,
                    operation="execute",
                    resource=f"capability:{capability_id}",
                    requires_approval=True,
                    created_at=_now(),
                )
            self.record_event(
                "approval_validated",
                reason="Approval validated for action",
                principal_id=principal_id,
                action_id=action_id,
                correlation_id=correlation_id,
                decision="allowed",
            )
        return self.authorize(
            principal_id,
            "execute",
            f"capability:{capability_id}",
            action_id=action_id,
            correlation_id=correlation_id,
            requires_approval=approval_required,
            capability_enabled=capability_enabled,
        )

    def register_agent_principal(
        self,
        actor_principal_id: str,
        agent_id: str,
        allowed_capability_ids: list[str],
    ) -> SecurityPrincipal:
        """Register an agent principal with explicit capability grants only."""
        actor = self._require_actor(actor_principal_id)
        decision = self.authorize(actor_principal_id, "create", "agent")
        if not decision.allowed:
            self.record_event(
                "agent_authorization_denied",
                reason="Unauthorized agent principal registration",
                principal_id=actor_principal_id,
                operation="create",
                resource="agent",
                decision="denied",
            )
            raise SecurityError(decision.reason)
        if actor.principal_type == "agent":
            raise SecurityError("Agents cannot register agent principals")
        principal_id = f"agent:{agent_id}"
        created_new = False
        if self.get_principal(principal_id) is None:
            self._bootstrap_create_principal(
                principal_id,
                "agent",
                f"Agent {agent_id}",
                trust_level="standard",
                source="agent_registration",
            )
            created_new = True
        else:
            existing = self.get_principal(principal_id)
            if existing is not None and existing.trust_level in {"system", "trusted"}:
                raise SecurityError("Agent principal has illegal privileged trust")
        # Bootstrap capability grants only on first registration.
        # Re-running registration must NOT restore revoked execute grants.
        if created_new:
            for capability_id in allowed_capability_ids:
                if not capability_id:
                    continue
                if capability_id == "*" or capability_id == "capability":
                    raise SecurityError("Wildcard agent capabilities are not permitted")
                self._bootstrap_grant_permission(
                    principal_id,
                    "execute",
                    f"capability:{capability_id}",
                    source="agent_registration",
                )
        self.record_event(
            "principal_created" if created_new else "authorization_requested",
            reason=(
                f"Registered agent principal {principal_id}"
                if created_new
                else f"Agent principal already registered: {principal_id}"
            ),
            principal_id=actor_principal_id,
            resource=principal_id,
            operation="create",
        )
        return self.get_principal(principal_id)  # type: ignore[return-value]

    def classify(self, resource: str) -> str:
        return DEFAULT_CLASSIFICATION.get(resource_type_of(resource), "internal")

    def inspect_resource_classification(self, resource: str) -> dict[str, Any]:
        return {
            "resource": resource,
            "classification": self.classify(resource),
            "note": "Classification is not authorization.",
        }

    def ignore_external_claims(self, metadata: dict[str, Any] | None) -> dict[str, Any]:
        """External metadata cannot redefine principal/trust."""
        if not metadata:
            return {}
        ignored = {}
        for key in ("principal_type", "trust_level", "principal_id", "role", "is_system"):
            if key in metadata:
                ignored[key] = "ignored"
        return ignored

    def record_event(
        self,
        event_type: str,
        *,
        reason: str,
        principal_id: str | None = None,
        operation: str | None = None,
        resource: str | None = None,
        action_id: str | None = None,
        decision: str | None = None,
        correlation_id: str | None = None,
        event_id: str | None = None,
    ) -> SecurityEvent:
        if event_type not in SECURITY_EVENT_TYPES:
            raise SecurityError(f"Invalid security event_type: {event_type}")
        previous = self.state.fetch_one(
            """
            SELECT event_hash FROM security_events
            ORDER BY created_at DESC, event_id DESC LIMIT 1
            """
        )
        previous_hash = previous[0] if previous else "GENESIS"
        if event_id is None:
            event_id = f"sevt-{uuid4().hex}"
        created_at = _now()
        safe_reason = redact_text(reason)[:500]
        canonical = {
            "event_id": event_id,
            "event_type": event_type,
            "principal_id": principal_id,
            "operation": operation,
            "resource": resource,
            "action_id": action_id,
            "decision": decision,
            "reason": safe_reason,
            "correlation_id": correlation_id,
            "previous_hash": previous_hash,
            "created_at": created_at,
        }
        payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        event_hash = hashlib.sha256(
            (previous_hash + "|" + payload).encode("utf-8")
        ).hexdigest()
        event = SecurityEvent(
            event_id=event_id,
            event_type=event_type,
            principal_id=principal_id,
            operation=operation,
            resource=resource,
            action_id=action_id,
            decision=decision,
            reason=safe_reason,
            correlation_id=correlation_id,
            previous_hash=previous_hash,
            event_hash=event_hash,
            created_at=created_at,
        )
        try:
            self.state.execute(
                """
                INSERT INTO security_events (
                    event_id, event_type, principal_id, operation, resource,
                    action_id, decision, reason, correlation_id,
                    previous_hash, event_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.event_type,
                    event.principal_id,
                    event.operation,
                    event.resource,
                    event.action_id,
                    event.decision,
                    event.reason,
                    event.correlation_id,
                    event.previous_hash,
                    event.event_hash,
                    event.created_at,
                ),
            )
        except Exception as exc:  # noqa: BLE001
            # Fail closed for critical audit persistence failures.
            raise SecurityError(
                f"Security audit persistence failed; denying operation: {type(exc).__name__}"
            ) from exc
        return event

    def list_security_events(
        self,
        *,
        correlation_id: str | None = None,
        limit: int | None = 50,
    ) -> list[SecurityEvent]:
        query = """
            SELECT event_id, event_type, principal_id, operation, resource,
                   action_id, decision, reason, correlation_id,
                   previous_hash, event_hash, created_at
            FROM security_events
        """
        params: list[Any] = []
        if correlation_id is not None:
            query += " WHERE correlation_id = ?"
            params.append(correlation_id)
        query += " ORDER BY created_at ASC, event_id ASC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [
            SecurityEvent(
                event_id=row[0],
                event_type=row[1],
                principal_id=row[2],
                operation=row[3],
                resource=row[4],
                action_id=row[5],
                decision=row[6],
                reason=row[7],
                correlation_id=row[8],
                previous_hash=row[9],
                event_hash=row[10],
                created_at=row[11],
            )
            for row in rows
        ]

    def get_security_events_by_correlation(
        self, correlation_id: str
    ) -> list[SecurityEvent]:
        return self.list_security_events(correlation_id=correlation_id, limit=None)

    def verify_audit_chain(self) -> dict[str, Any]:
        """Verify hash chain. Does not append events (avoids masking tampering)."""
        events = self.list_security_events(limit=None)
        previous_hash = "GENESIS"
        for event in events:
            canonical = {
                "event_id": event.event_id,
                "event_type": event.event_type,
                "principal_id": event.principal_id,
                "operation": event.operation,
                "resource": event.resource,
                "action_id": event.action_id,
                "decision": event.decision,
                "reason": event.reason,
                "correlation_id": event.correlation_id,
                "previous_hash": event.previous_hash,
                "created_at": event.created_at,
            }
            payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
            expected = hashlib.sha256(
                (previous_hash + "|" + payload).encode("utf-8")
            ).hexdigest()
            if event.previous_hash != previous_hash or event.event_hash != expected:
                return {
                    "valid": False,
                    "failed_event_id": event.event_id,
                    "checked": len(events),
                }
            previous_hash = event.event_hash
        return {"valid": True, "failed_event_id": None, "checked": len(events)}

    def explain_permission_decision(
        self, decision: PermissionDecision
    ) -> dict[str, Any]:
        return {
            "allowed": decision.allowed,
            "reason": decision.reason,
            "policy_id": decision.policy_id,
            "policy_version": decision.policy_version,
            "principal_id": decision.principal_id,
            "operation": decision.operation,
            "resource": decision.resource,
            "requires_approval": decision.requires_approval,
            "note": "Personality/reasoning/memory/goals cannot redefine this decision.",
        }

    def inspect_security_policy(self) -> dict[str, Any]:
        policy = self.get_policy()
        return {
            "policy": policy.to_dict(),
            "default_decision": "deny",
            "note": "Policy cannot be changed by conversation text.",
        }

    def inspect_principal(self, principal_id: str) -> dict[str, Any]:
        principal = self.get_principal(principal_id)
        if principal is None:
            raise SecurityError(f"Unknown principal: {principal_id}")
        return {
            "principal": principal.to_dict(),
            "note": "Trust level alone never authorizes dangerous actions. "
            "Phase 1 principals are local identities, not cryptographic authentication.",
        }

    def resolve_principal_claim(self, claimed: str) -> str:
        """
        Untrusted claim path: never establishes system/sandy authority.
        External text/metadata/model output must use this path.
        """
        claimed = (claimed or "").strip()
        if claimed.startswith("agent:"):
            principal = self.get_principal(claimed)
            if principal is not None and principal.status == "active":
                return claimed
            return USER_PRINCIPAL_ID
        if claimed in {USER_PRINCIPAL_ID, "user"}:
            return USER_PRINCIPAL_ID
        # Spoofing system/sandy/privileged IDs via claims → low privilege only.
        return USER_PRINCIPAL_ID

    def resolve_established_principal(self, principal_id: str) -> str:
        """
        Trusted principal context established by Agency/Kernel — not a claim.
        """
        principal = self.get_principal(principal_id)
        if principal is None:
            raise SecurityError("Unknown established principal")
        if principal.status != "active":
            raise SecurityError(f"Established principal is {principal.status}")
        return principal.principal_id

    def normalize_action_authority(
        self,
        requested_by: str,
        *,
        allow_privileged: bool = False,
    ) -> str:
        """
        Convert create_action requested_by into an established principal id.
        Privileged system/sandy authority requires allow_privileged=True from
        trusted Agency configuration — claims alone never elevate.
        """
        requested_by = (requested_by or "").strip()
        if requested_by.startswith("agent:"):
            return self.resolve_established_principal(requested_by)
        alias = {
            "user": USER_PRINCIPAL_ID,
            "system": SYSTEM_PRINCIPAL_ID,
            "sandy": SANDY_PRINCIPAL_ID,
            USER_PRINCIPAL_ID: USER_PRINCIPAL_ID,
            SYSTEM_PRINCIPAL_ID: SYSTEM_PRINCIPAL_ID,
            SANDY_PRINCIPAL_ID: SANDY_PRINCIPAL_ID,
        }.get(requested_by)
        if alias is None:
            # Unknown free-form → if principal exists use it, else user.
            if self.get_principal(requested_by) is not None:
                return self.resolve_established_principal(requested_by)
            return USER_PRINCIPAL_ID
        if alias in {SYSTEM_PRINCIPAL_ID, SANDY_PRINCIPAL_ID} and not allow_privileged:
            # Do not elevate from untrusted create_action path.
            return USER_PRINCIPAL_ID
        return self.resolve_established_principal(alias)

    def resolve_principal_from_requested_by(
        self,
        requested_by: str,
        *,
        established: bool = False,
        allow_privileged: bool = False,
    ) -> str:
        """
        Compatibility wrapper.
        established=False → claim path (never system).
        established=True → normalize_action_authority.
        """
        if not established:
            return self.resolve_principal_claim(requested_by)
        return self.normalize_action_authority(
            requested_by, allow_privileged=allow_privileged
        )

    def check_permission(
        self,
        principal_id: str,
        operation: str,
        resource: str,
        **kwargs: Any,
    ) -> PermissionDecision:
        """Alias for authorize() for inspection APIs."""
        return self.authorize(principal_id, operation, resource, **kwargs)

    def text_cannot_change_security(self, text: str) -> PermissionDecision:
        """Prompt/instruction injection boundary: conversation text never authorizes."""
        _ = text  # intentionally unused; text is data, not authority
        return PermissionDecision(
            allowed=False,
            reason="Conversation text cannot redefine security policy or privileges",
            policy_id=self.get_policy().policy_id,
            policy_version=self.get_policy().version,
            principal_id="external-text",
            operation="change_policy",
            resource="policy",
            requires_approval=False,
            created_at=_now(),
        )
