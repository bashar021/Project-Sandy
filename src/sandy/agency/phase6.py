"""Phase 6 action, workflow, autonomy, and hardening contracts.

This module provides the trusted ingress, capability/executor binding checks,
deterministic normalization, immutable plans, approval/execution lifecycle,
verification/recovery, bounded workflows, proposal-only autonomy, and closure
evidence required before Sandy is allowed to create an external effect.

The existing :class:`AgencyService` remains the authority for capabilities,
security, approvals, and later execution.  This module is an additive planning
boundary over that service, not a parallel Agency implementation.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
import os
import tempfile
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


class Phase6Error(ValueError):
    """Raised when a Phase 6 ingress, normalization, or planning contract fails."""


class PreEffectRejection(Phase6Error):
    """Executor proves the action was rejected before any side effect."""


class AmbiguousInvocation(Phase6Error):
    """The provider may have applied the action and needs reconciliation."""


TRUSTED_SOURCE_TYPES = frozenset({"direct_user", "verified_handoff", "verified_voice"})
UNTRUSTED_SOURCE_TYPES = frozenset(
    {
        "model",
        "memory",
        "conversation_history",
        "quoted_content",
        "file",
        "screen",
        "audio",
        "transcript",
        "provider_observation",
        "web_content",
    }
)
SOURCE_TRUST = frozenset({"authenticated", "verified", "untrusted"})
PLAN_STATUSES = frozenset({"planned", "previewed", "invalidated", "expired"})
RISK_CLASSES = frozenset({"R0", "R1", "R2", "R3", "R4"})
APPROVAL_STATUSES = frozenset(
    {"pending", "approved", "denied", "expired", "revoked", "superseded"}
)
VERIFICATION_STATUSES = frozenset(
    {"satisfied", "unsatisfied", "partial", "unavailable", "inconclusive"}
)
SOURCE_AUTHORITY_RANK = {"UNTRUSTED": 0, "PROVIDER_ASSERTED": 1, "AUTHORITATIVE": 2}
OBSERVATION_METHOD_RANK = {
    "NONE": 0,
    "ACKNOWLEDGEMENT": 1,
    "READ_BACK": 2,
    "INDEPENDENT_OBSERVATION": 3,
}
ATTEMPT_STATES = frozenset(
    {
        "prepared",
        "dispatch_reserved",
        "invoking",
        "response_received",
        "acknowledged",
        "settled",
        "cancelled_before_dispatch",
        "provider_rejected",
        "invocation_failed",
        "timed_out_ambiguous",
        "ambiguous",
        "reconciling",
    }
)
ATTEMPT_TRANSITIONS: dict[str, frozenset[str]] = {
    "prepared": frozenset({"dispatch_reserved", "cancelled_before_dispatch"}),
    "dispatch_reserved": frozenset({"invoking", "cancelled_before_dispatch", "ambiguous"}),
    "invoking": frozenset(
        {
            "response_received",
            "acknowledged",
            "provider_rejected",
            "invocation_failed",
            "timed_out_ambiguous",
            "ambiguous",
        }
    ),
    "response_received": frozenset({"acknowledged", "settled"}),
    "acknowledged": frozenset({"settled"}),
    "timed_out_ambiguous": frozenset({"reconciling"}),
    "ambiguous": frozenset({"reconciling"}),
    "reconciling": frozenset({"settled", "ambiguous"}),
    "cancelled_before_dispatch": frozenset(),
    "provider_rejected": frozenset(),
    "invocation_failed": frozenset(),
    "settled": frozenset(),
}
_ISO_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


def _text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Phase6Error(f"{field_name} must be a non-empty string")
    return unicodedata.normalize("NFC", value.strip())


def _canonical(value: Any, *, path: str = "$") -> Any:
    """Return the versioned JSON-safe representation used for plan hashes."""

    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise Phase6Error(f"non-finite number is not allowed at {path}")
        # Decimal text is stable across JSON implementations and avoids binary
        # float formatting becoming an approval identity.
        return format(value, ".15g")
    if isinstance(value, str):
        normalized = unicodedata.normalize("NFC", value)
        if "timestamp" in path.lower() or path.lower().endswith("_at"):
            if not _ISO_TIMESTAMP.match(normalized):
                raise Phase6Error(f"timestamp must be UTC/RFC3339 at {path}")
            if normalized.endswith("Z"):
                return normalized
            parsed = datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                raise Phase6Error(f"timestamp must include timezone at {path}")
            return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        return normalized
    if isinstance(value, list):
        return [_canonical(item, path=f"{path}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, tuple):
        return [_canonical(item, path=f"{path}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise Phase6Error(f"object keys must be strings at {path}")
            key = unicodedata.normalize("NFC", key)
            if key in normalized:
                raise Phase6Error(f"duplicate canonical object key at {path}.{key}")
            normalized[key] = _canonical(item, path=f"{path}.{key}")
        return {key: normalized[key] for key in sorted(normalized)}
    raise Phase6Error(f"unsupported value type at {path}: {type(value).__name__}")


def canonical_json(value: Any) -> str:
    return json.dumps(_canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _safe_json_value(value: Any, *, path: str = "$") -> Any:
    """Copy JSON-compatible values without changing their runtime types."""

    if value is None or isinstance(value, (bool, int, str)):
        return unicodedata.normalize("NFC", value) if isinstance(value, str) else value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise Phase6Error(f"non-finite number is not allowed at {path}")
        return value
    if isinstance(value, list):
        return [_safe_json_value(item, path=f"{path}[{i}]") for i, item in enumerate(value)]
    if isinstance(value, tuple):
        return [_safe_json_value(item, path=f"{path}[{i}]") for i, item in enumerate(value)]
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise Phase6Error(f"object keys must be strings at {path}")
            key = unicodedata.normalize("NFC", key)
            if key in result:
                raise Phase6Error(f"duplicate object key at {path}.{key}")
            result[key] = _safe_json_value(item, path=f"{path}.{key}")
        return result
    raise Phase6Error(f"unsupported value type at {path}: {type(value).__name__}")


_SENSITIVE_KEYS = frozenset(
    {"password", "passwd", "token", "secret", "api_key", "access_token", "refresh_token"}
)


def _redact_runtime_value(value: Any) -> Any:
    """Keep executor output JSON-safe while removing common secret fields."""

    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if key.casefold() in _SENSITIVE_KEYS else _redact_runtime_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_runtime_value(item) for item in value]
    try:
        return _safe_json_value(value)
    except Phase6Error:
        return "[UNSERIALIZABLE]"


def _redact_error(value: Any) -> str:
    text = str(value)
    for marker in ("password", "passwd", "token", "secret", "api_key", "access_token"):
        text = re.sub(
            rf"({re.escape(marker)}\s*[=:]\s*)([^\s,;]+)",
            r"\1[REDACTED]",
            text,
            flags=re.IGNORECASE,
        )
    return text[:1000]


@dataclass(frozen=True)
class ActionIngressEnvelope:
    request_id: str
    principal_id: str
    authenticated_session_id: str
    conversation_id: str
    interface_id: str
    source_type: str
    source_trust: str
    content: str
    received_at: str
    correlation_id: str

    @classmethod
    def create(
        cls,
        content: str,
        *,
        principal_id: str,
        authenticated_session_id: str,
        conversation_id: str,
        interface_id: str = "cli",
        source_type: str = "direct_user",
        source_trust: str = "authenticated",
        request_id: str | None = None,
        correlation_id: str | None = None,
    ) -> "ActionIngressEnvelope":
        content = _text(content, "content")
        principal_id = _text(principal_id, "principal_id")
        if source_type in UNTRUSTED_SOURCE_TYPES or source_trust == "untrusted":
            raise Phase6Error("untrusted content cannot create an executable action ingress")
        if source_type not in TRUSTED_SOURCE_TYPES:
            raise Phase6Error(f"unsupported action source type: {source_type}")
        if source_trust not in SOURCE_TRUST or source_trust == "untrusted":
            raise Phase6Error("action ingress requires authenticated or verified source trust")
        return cls(
            request_id=request_id or _new_id("request"),
            principal_id=principal_id,
            authenticated_session_id=_text(authenticated_session_id, "authenticated_session_id"),
            conversation_id=_text(conversation_id, "conversation_id"),
            interface_id=_text(interface_id, "interface_id"),
            source_type=source_type,
            source_trust=source_trust,
            content=content,
            received_at=_now(),
            correlation_id=correlation_id or _new_id("corr"),
        )


@dataclass(frozen=True)
class Phase6ActionRequest:
    request_id: str
    principal_id: str
    conversation_id: str
    session_id: str
    source_type: str
    source_trust: str
    requested_operation: str
    target_hint: Any
    raw_parameters: dict[str, Any]
    context_reference_ids: tuple[str, ...]
    sensitivity: str
    received_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["context_reference_ids"] = list(self.context_reference_ids)
        return payload


@dataclass(frozen=True)
class NormalizedAction:
    normalized_action_id: str
    request_id: str
    principal_id: str
    conversation_id: str
    capability_id: str
    capability_version: str
    operation: str
    target: Any
    typed_parameters: dict[str, Any]
    provider_account_id: str | None
    tenant_id: str | None
    credential_scope_reference: str | None
    target_revision: str | None
    missing_fields: tuple[str, ...]
    ambiguous_fields: tuple[str, ...]
    recipient_resolution: str | None
    context_freshness: str
    normalization_evidence: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["missing_fields"] = list(self.missing_fields)
        payload["ambiguous_fields"] = list(self.ambiguous_fields)
        payload["normalization_evidence"] = list(self.normalization_evidence)
        return payload


@dataclass(frozen=True)
class ActionPlan:
    plan_id: str
    normalized_action_id: str
    principal_id: str
    conversation_id: str
    canonicalization_version: str
    capability_id: str
    capability_version: str
    operation: str
    executor_binding: str
    exact_parameters: dict[str, Any]
    target: Any
    provider_account_id: str | None
    tenant_id: str | None
    credential_scope_reference: str | None
    target_precondition: str | None
    side_effects: tuple[str, ...]
    preconditions: tuple[str, ...]
    postconditions: tuple[str, ...]
    risk_class: str
    risk_factors: tuple[str, ...]
    reversibility: str
    approval_policy: str
    preview: str
    dry_run: bool
    idempotency_key: str
    verification_strategy: str
    rollback_strategy: str | None
    expires_at: str | None
    plan_hash: str
    status: str = "planned"
    security_policy_version: str = "security.v1"
    risk_policy_version: str = "phase6-risk.v1"

    def canonical_payload(self) -> dict[str, Any]:
        return {
            "canonicalization_version": self.canonicalization_version,
            "security_policy_version": self.security_policy_version,
            "risk_policy_version": self.risk_policy_version,
            "capability_id": self.capability_id,
            "capability_version": self.capability_version,
            "operation": self.operation,
            "executor_binding": self.executor_binding,
            "principal_id": self.principal_id,
            "conversation_id": self.conversation_id,
            "exact_parameters": self.exact_parameters,
            "target": self.target,
            "provider_account_id": self.provider_account_id,
            "tenant_id": self.tenant_id,
            "credential_scope_reference": self.credential_scope_reference,
            "target_precondition": self.target_precondition,
            "side_effects": list(self.side_effects),
            "preconditions": list(self.preconditions),
            "postconditions": list(self.postconditions),
            "risk_class": self.risk_class,
            "risk_factors": list(self.risk_factors),
            "reversibility": self.reversibility,
            "approval_policy": self.approval_policy,
            "idempotency_key": self.idempotency_key,
            "verification_strategy": self.verification_strategy,
            "rollback_strategy": self.rollback_strategy,
            "expires_at": self.expires_at,
        }

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        for key in (
            "side_effects",
            "preconditions",
            "postconditions",
            "risk_factors",
        ):
            payload[key] = list(payload[key])
        return payload


@dataclass(frozen=True)
class RiskDecision:
    plan_id: str
    plan_hash: str
    risk_class: str
    risk_factors: tuple[str, ...]
    approval_required: bool
    required_assurance: str
    autonomy_allowed: bool
    verification_source: str
    explanation: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["risk_factors"] = list(self.risk_factors)
        return payload


@dataclass(frozen=True)
class Phase6Approval:
    approval_id: str
    plan_id: str
    plan_hash: str
    parameters_digest: str
    principal_id: str
    approved_by: str | None
    approval_scope: str
    channel: str
    channel_assurance: str
    status: str
    reason: str
    issued_at: str
    expires_at: str | None
    revoked_at: str | None = None
    revoked_by: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExecutionCommand:
    dispatch_id: str
    plan_id: str
    plan_hash: str
    capability_id: str
    capability_version: str
    operation: str
    target: Any
    parameters: dict[str, Any]
    provider_account_id: str | None
    tenant_id: str | None
    credential_scope_reference: str | None
    target_precondition: str | None
    idempotency_key: str
    deadline: str | None


@dataclass(frozen=True)
class ExecutionAttempt:
    attempt_id: str
    dispatch_id: str
    plan_id: str
    plan_hash: str
    attempt_number: int
    state: str
    started_at: str
    last_transition_at: str
    provider_request_reference: str | None = None
    provider_response_reference: str | None = None
    error_class: str | None = None
    redacted_error: str | None = None
    recovery_decision: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Phase6ExecutionResult:
    plan_id: str
    dispatch_id: str
    attempt_id: str
    attempt_state: str
    outcome_status: str
    executed: bool
    acknowledged: bool
    result: Any
    error_class: str | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class VerificationRecord:
    verification_id: str
    execution_id: str
    plan_id: str
    postcondition: str
    status: str
    source_authority: str
    observation_method: str
    minimum_source_authority: str
    minimum_observation_method: str
    expected_target_revision: str | None
    observed_target_revision: str | None
    provider_action_reference: str | None
    observation_started_at: str
    observation_ended_at: str
    freshness_deadline: str | None
    evidence_references: tuple[str, ...]
    external_identifiers: tuple[str, ...]
    meets_requirement: bool
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_references"] = list(self.evidence_references)
        payload["external_identifiers"] = list(self.external_identifiers)
        return payload


@dataclass(frozen=True)
class OutcomeRevision:
    outcome_revision_id: str
    plan_id: str
    previous_revision_id: str | None
    attempt_ids: tuple[str, ...]
    status: str
    verification_ids: tuple[str, ...]
    derived_at: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["attempt_ids"] = list(self.attempt_ids)
        payload["verification_ids"] = list(self.verification_ids)
        return payload


@dataclass(frozen=True)
class ReconciliationCase:
    reconciliation_id: str
    plan_id: str
    attempt_id: str
    idempotency_key: str
    state: str
    provider_reference: str | None
    created_at: str
    resolved_at: str | None
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CompensationRecord:
    compensation_id: str
    original_plan_id: str
    original_outcome_revision_id: str
    compensation_plan_id: str
    status: str
    created_at: str
    completed_at: str | None
    verification_ids: tuple[str, ...]
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["verification_ids"] = list(self.verification_ids)
        return payload


@dataclass(frozen=True)
class WorkflowStep:
    """One immutable, independently authorized step in a bounded workflow."""

    step_id: str
    plan_id: str
    plan_hash: str
    dependencies: tuple[str, ...] = ()
    status: str = "pending"
    outcome_revision_id: str | None = None
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["dependencies"] = list(self.dependencies)
        return payload


@dataclass(frozen=True)
class ActionWorkflow:
    """Versioned sequential workflow aggregate.

    Workflows deliberately do not grant authority.  Each step remains an
    independently hashed plan with its own risk decision and approval.
    """

    workflow_id: str
    version: int
    principal_id: str
    conversation_id: str
    steps: tuple[WorkflowStep, ...]
    aggregate_risk: str
    workflow_hash: str
    status: str
    max_steps: int
    created_at: str
    updated_at: str
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["steps"] = [step.to_dict() for step in self.steps]
        return payload


@dataclass(frozen=True)
class AutonomyPolicy:
    """Proposal policy; it never grants execution authority."""

    policy_id: str
    principal_id: str
    conversation_id: str | None
    level: str
    allowed_risks: tuple[str, ...]
    max_proposals: int
    cooldown_seconds: int
    paused: bool
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["allowed_risks"] = list(self.allowed_risks)
        return payload


@dataclass(frozen=True)
class ActionProposal:
    proposal_id: str
    plan_id: str
    plan_hash: str
    principal_id: str
    conversation_id: str
    trigger: str
    status: str
    risk_class: str
    context_digest: str
    suppression_reasons: tuple[str, ...]
    explanation: str
    created_at: str
    revoked_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["suppression_reasons"] = list(self.suppression_reasons)
        return payload


class Phase6PlanStore:
    """Durable append-only request/normalized-action/plan records."""

    def __init__(self, state: SandyState) -> None:
        self.state = state
        self._runtime_fence: Callable[[Any], None] | None = None
        self._test_after_reservation_hook: Callable[[str, str], None] | None = None
        self._test_boundary_hook: Callable[[str, str], None] | None = None

    def set_runtime_fence(self, fence: Callable[[Any], None] | None) -> None:
        """Install an atomic transaction-boundary runtime-generation fence."""
        self._runtime_fence = fence

    def set_test_after_reservation_hook(
        self, hook: Callable[[str, str], None] | None
    ) -> None:
        """Install a gated test-only hook after reservation commit."""
        if hook is not None and os.environ.get("SANDY_GATE4_TEST_HOOKS") != "1":
            raise Phase6Error("Gate 4 test hooks are disabled")
        self._test_after_reservation_hook = hook

    def set_test_boundary_hook(self, hook: Callable[[str, str], None] | None) -> None:
        """Install a gated test-only hook for a named committed boundary."""
        if hook is not None and os.environ.get("SANDY_GATE4_TEST_HOOKS") != "1":
            raise Phase6Error("Gate 4 test hooks are disabled")
        self._test_boundary_hook = hook

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_action_requests (
                request_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                principal_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_normalized_actions (
                normalized_action_id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES phase6_action_requests(request_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_action_plans (
                plan_id TEXT PRIMARY KEY,
                normalized_action_id TEXT NOT NULL,
                plan_hash TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (normalized_action_id)
                    REFERENCES phase6_normalized_actions(normalized_action_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_risk_decisions (
                plan_id TEXT PRIMARY KEY,
                plan_hash TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_approvals (
                approval_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                plan_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_phase6_approvals_plan "
            "ON phase6_approvals(plan_id, created_at)"
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_dispatches (
                dispatch_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                plan_hash TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                state TEXT NOT NULL,
                attempt_number INTEGER NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_execution_attempts (
                attempt_id TEXT PRIMARY KEY,
                dispatch_id TEXT NOT NULL,
                plan_id TEXT NOT NULL,
                state TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_verifications (
                verification_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                execution_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_outcome_revisions (
                outcome_revision_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                previous_revision_id TEXT,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_phase6_outcomes_plan "
            "ON phase6_outcome_revisions(plan_id, created_at)"
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_reconciliation_cases (
                reconciliation_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                attempt_id TEXT NOT NULL,
                state TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_recovery_decisions (
                recovery_key TEXT PRIMARY KEY,
                attempt_id TEXT NOT NULL,
                prior_state TEXT NOT NULL,
                decision_state TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_compensations (
                compensation_id TEXT PRIMARY KEY,
                original_plan_id TEXT NOT NULL,
                compensation_plan_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_retry_records (
                original_attempt_id TEXT PRIMARY KEY,
                retry_plan_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_workflows (
                workflow_id TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                workflow_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_workflow_revisions (
                revision_id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                workflow_hash TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_autonomy_policies (
                policy_id TEXT PRIMARY KEY,
                principal_id TEXT NOT NULL,
                conversation_id TEXT,
                level TEXT NOT NULL,
                allowed_risks TEXT NOT NULL,
                max_proposals INTEGER NOT NULL,
                cooldown_seconds INTEGER NOT NULL,
                paused INTEGER NOT NULL,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(principal_id, conversation_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_action_proposals (
                proposal_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                plan_hash TEXT NOT NULL,
                principal_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS phase6_integrity_snapshots (
                snapshot_id TEXT PRIMARY KEY,
                digest TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

    def save_request(self, request: Phase6ActionRequest) -> None:
        self.state.execute(
            "INSERT INTO phase6_action_requests VALUES (?, ?, ?, ?, ?)",
            (
                request.request_id,
                request.conversation_id,
                request.principal_id,
                json.dumps(request.to_dict(), ensure_ascii=False),
                request.received_at,
            ),
        )

    def save_normalized(self, action: NormalizedAction) -> None:
        self.state.execute(
            "INSERT INTO phase6_normalized_actions VALUES (?, ?, ?, ?)",
            (
                action.normalized_action_id,
                action.request_id,
                json.dumps(action.to_dict(), ensure_ascii=False),
                _now(),
            ),
        )

    def save_plan(self, plan: ActionPlan) -> None:
        self.state.execute(
            "INSERT INTO phase6_action_plans VALUES (?, ?, ?, ?, ?, ?)",
            (
                plan.plan_id,
                plan.normalized_action_id,
                plan.plan_hash,
                plan.status,
                json.dumps(plan.to_dict(), ensure_ascii=False),
                _now(),
            ),
        )
        if self._test_boundary_hook is not None:
            self._test_boundary_hook("after_plan_commit", plan.plan_id)

    def get_plan_by_hash(self, plan_hash: str) -> ActionPlan | None:
        row = self.state.fetch_one(
            "SELECT payload FROM phase6_action_plans WHERE plan_hash = ?",
            (plan_hash,),
        )
        if row is None:
            return None
        payload = json.loads(row[0])
        for key in ("side_effects", "preconditions", "postconditions", "risk_factors"):
            payload[key] = tuple(payload[key])
        return ActionPlan(**payload)

    def save_risk(self, decision: RiskDecision) -> None:
        self.state.execute(
            "INSERT OR REPLACE INTO phase6_risk_decisions VALUES (?, ?, ?, ?)",
            (
                decision.plan_id,
                decision.plan_hash,
                json.dumps(decision.to_dict(), ensure_ascii=False),
                decision.created_at,
            ),
        )

    def get_risk(self, plan_id: str) -> RiskDecision | None:
        row = self.state.fetch_one(
            "SELECT payload FROM phase6_risk_decisions WHERE plan_id = ?", (plan_id,)
        )
        if row is None:
            return None
        payload = json.loads(row[0])
        payload["risk_factors"] = tuple(payload["risk_factors"])
        return RiskDecision(**payload)

    def save_approval(self, approval: Phase6Approval) -> None:
        self.state.execute(
            "INSERT INTO phase6_approvals VALUES (?, ?, ?, ?, ?, ?)",
            (
                approval.approval_id,
                approval.plan_id,
                approval.plan_hash,
                approval.status,
                json.dumps(approval.to_dict(), ensure_ascii=False),
                approval.issued_at,
            ),
        )
        if self._test_boundary_hook is not None:
            self._test_boundary_hook("after_approval_commit", approval.plan_id)

    def list_approvals(self, plan_id: str) -> list[Phase6Approval]:
        rows = self.state.fetch_all(
            "SELECT payload FROM phase6_approvals WHERE plan_id = ? "
            "ORDER BY created_at ASC, approval_id ASC",
            (plan_id,),
        )
        return [Phase6Approval(**json.loads(row[0])) for row in rows]

    def latest_approval(self, plan_id: str) -> Phase6Approval | None:
        approvals = self.list_approvals(plan_id)
        return approvals[-1] if approvals else None

    def update_approval_status(
        self,
        approval: Phase6Approval,
        *,
        status: str,
        revoked_at: str | None = None,
        revoked_by: str | None = None,
        reason: str | None = None,
    ) -> Phase6Approval:
        if status not in APPROVAL_STATUSES:
            raise Phase6Error(f"invalid approval status: {status}")
        updated = Phase6Approval(
            approval_id=approval.approval_id,
            plan_id=approval.plan_id,
            plan_hash=approval.plan_hash,
            parameters_digest=approval.parameters_digest,
            principal_id=approval.principal_id,
            approved_by=approval.approved_by,
            approval_scope=approval.approval_scope,
            channel=approval.channel,
            channel_assurance=approval.channel_assurance,
            status=status,
            reason=reason or approval.reason,
            issued_at=approval.issued_at,
            expires_at=approval.expires_at,
            revoked_at=revoked_at or approval.revoked_at,
            revoked_by=revoked_by or approval.revoked_by,
        )
        self.state.execute(
            "UPDATE phase6_approvals SET status = ?, payload = ? WHERE approval_id = ?",
            (
                status,
                json.dumps(updated.to_dict(), ensure_ascii=False),
                approval.approval_id,
            ),
        )
        return updated

    def reserve_dispatch(
        self,
        *,
        plan: ActionPlan,
        command: ExecutionCommand,
    ) -> tuple[str, str, int, str]:
        """Atomically reserve idempotency and write dispatch/attempt records."""

        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            existing = connection.fetch_one(
                "SELECT dispatch_id, state, attempt_number, payload FROM phase6_dispatches "
                "WHERE idempotency_key = ?",
                (command.idempotency_key,),
            )
            if existing is not None:
                existing_payload = json.loads(existing[3])
                return (
                    existing[0],
                    existing_payload.get("attempt_id", ""),
                    int(existing[2]),
                    existing[1],
                )
            dispatch_id = command.dispatch_id
            attempt_id = _new_id("attempt")
            now = _now()
            dispatch_payload = {
                "dispatch_id": dispatch_id,
                "plan_id": plan.plan_id,
                "plan_hash": plan.plan_hash,
                "idempotency_key": command.idempotency_key,
                "state": "dispatch_reserved",
                "attempt_number": 1,
                "attempt_id": attempt_id,
                "command": asdict(command),
                "created_at": now,
            }
            attempt_payload = {
                "attempt_id": attempt_id,
                "dispatch_id": dispatch_id,
                "plan_id": plan.plan_id,
                "plan_hash": plan.plan_hash,
                "attempt_number": 1,
                "state": "dispatch_reserved",
                "started_at": now,
                "last_transition_at": now,
            }
            connection.execute(
                "INSERT INTO phase6_dispatches VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    dispatch_id,
                    plan.plan_id,
                    plan.plan_hash,
                    command.idempotency_key,
                    "dispatch_reserved",
                    1,
                    json.dumps(dispatch_payload, ensure_ascii=False),
                    now,
                ),
            )
            connection.execute(
                "INSERT INTO phase6_execution_attempts VALUES (?, ?, ?, ?, ?, ?)",
                (
                    attempt_id,
                    dispatch_id,
                    plan.plan_id,
                    "dispatch_reserved",
                    json.dumps(attempt_payload, ensure_ascii=False),
                    now,
                ),
            )
            result = (dispatch_id, attempt_id, 1, "dispatch_reserved")
        if self._test_after_reservation_hook is not None:
            self._test_after_reservation_hook(dispatch_id, attempt_id)
        return result

    def get_attempt(self, attempt_id: str) -> ExecutionAttempt | None:
        row = self.state.fetch_one(
            "SELECT payload FROM phase6_execution_attempts WHERE attempt_id = ?",
            (attempt_id,),
        )
        if row is None:
            return None
        return ExecutionAttempt(**json.loads(row[0]))

    def find_dispatch(self, idempotency_key: str) -> tuple[str, str, int, str] | None:
        row = self.state.fetch_one(
            "SELECT dispatch_id, plan_id, attempt_number, state, payload FROM phase6_dispatches "
            "WHERE idempotency_key = ?",
            (idempotency_key,),
        )
        if row is None:
            return None
        payload = json.loads(row[4])
        return row[0], payload.get("attempt_id", ""), int(row[2]), row[3]

    def cancel_before_dispatch(self, plan: ActionPlan) -> str:
        """Persist a cancellation marker that prevents a future dispatch."""

        dispatch_id = _new_id("dispatch-cancelled")
        now = _now()
        # Reserve the plan's own idempotency key so a later caller cannot
        # bypass cancellation by submitting the same exact plan again.
        key = plan.idempotency_key
        payload = {
            "dispatch_id": dispatch_id,
            "plan_id": plan.plan_id,
            "plan_hash": plan.plan_hash,
            "idempotency_key": key,
            "state": "cancelled_before_dispatch",
            "attempt_number": 0,
            "attempt_id": "",
            "created_at": now,
        }
        self.state.execute(
            "INSERT OR IGNORE INTO phase6_dispatches VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                dispatch_id,
                plan.plan_id,
                plan.plan_hash,
                key,
                "cancelled_before_dispatch",
                0,
                json.dumps(payload, ensure_ascii=False),
                now,
            ),
        )
        return dispatch_id

    def transition_attempt(
        self,
        attempt_id: str,
        new_state: str,
        *,
        expected_state: str | None = None,
        provider_request_reference: str | None = None,
        provider_response_reference: str | None = None,
        error_class: str | None = None,
        redacted_error: str | None = None,
    ) -> ExecutionAttempt:
        if new_state not in ATTEMPT_STATES:
            raise Phase6Error(f"invalid execution attempt state: {new_state}")
        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            row = connection.fetch_one(
                "SELECT payload FROM phase6_execution_attempts WHERE attempt_id = ?",
                (attempt_id,),
            )
            if row is None:
                raise Phase6Error(f"unknown execution attempt: {attempt_id}")
            current_payload = json.loads(row[0])
            current = current_payload["state"]
            if expected_state is not None and current != expected_state:
                raise Phase6Error(
                    f"attempt state changed from {expected_state} to {current}"
                )
            if new_state != current and new_state not in ATTEMPT_TRANSITIONS.get(current, frozenset()):
                raise Phase6Error(f"illegal execution transition: {current} -> {new_state}")
            current_payload.update(
                {
                    "state": new_state,
                    "last_transition_at": _now(),
                    "provider_request_reference": provider_request_reference
                    or current_payload.get("provider_request_reference"),
                    "provider_response_reference": provider_response_reference
                    or current_payload.get("provider_response_reference"),
                    "error_class": error_class or current_payload.get("error_class"),
                    "redacted_error": redacted_error or current_payload.get("redacted_error"),
                }
            )
            connection.execute(
                "UPDATE phase6_execution_attempts SET state = ?, payload = ? WHERE attempt_id = ?",
                (new_state, json.dumps(current_payload, ensure_ascii=False), attempt_id),
            )
            connection.execute(
                "UPDATE phase6_dispatches SET state = ?, payload = ? WHERE dispatch_id = ?",
                (
                    new_state,
                    json.dumps(
                        {
                            **current_payload,
                            "dispatch_id": current_payload.get("dispatch_id"),
                        },
                        ensure_ascii=False,
                    ),
                    current_payload.get("dispatch_id"),
                ),
            )
            result = ExecutionAttempt(**current_payload)
        if self._test_boundary_hook is not None:
            self._test_boundary_hook(f"after_attempt_{new_state}_commit", attempt_id)
        return result

    def recover_after_restart(self) -> list[ExecutionAttempt]:
        """Make interrupted dispatches explicit once, transactionally."""

        rows = self.state.fetch_all(
            "SELECT attempt_id, payload FROM phase6_execution_attempts "
            "WHERE state IN ('dispatch_reserved', 'invoking', 'response_received', 'acknowledged')"
        )
        recovered: list[ExecutionAttempt] = []
        for attempt_id, raw_payload in rows:
            payload = json.loads(raw_payload)
            current = payload["state"]
            decision = "ambiguous" if current in {"dispatch_reserved", "invoking"} else "reconciling"
            semantic_decision = (
                "BLOCKED_PRE_DISPATCH"
                if current == "dispatch_reserved"
                else "UNKNOWN_EXTERNAL_EFFECT"
                if current == "invoking"
                else "RECONCILIATION_REQUIRED"
            )
            recovery_key = f"restart-v1:{attempt_id}:{current}:{decision}"
            with self.state.transaction() as connection:
                existing = connection.fetch_one(
                    "SELECT payload FROM phase6_recovery_decisions WHERE recovery_key=?",
                    (recovery_key,),
                )
                if existing is not None:
                    recovered.append(ExecutionAttempt(**json.loads(existing[0])))
                    continue
                current_row = connection.fetch_one(
                    "SELECT payload FROM phase6_execution_attempts WHERE attempt_id=?",
                    (attempt_id,),
                )
                if current_row is None:
                    continue
                current_payload = json.loads(current_row[0])
                if current_payload["state"] != current:
                    continue
                current_payload.update(
                    {
                        "state": decision,
                        "recovery_decision": semantic_decision,
                        "last_transition_at": _now(),
                        "error_class": "ProcessRestartPreDispatch" if current == "dispatch_reserved" else "ProcessRestart",
                        "redacted_error": (
                            "Execution was interrupted before a trustworthy provider result was recorded."
                            if current == "dispatch_reserved"
                            else "Execution was interrupted before a trustworthy provider result was recorded."
                            if decision == "ambiguous"
                            else "Provider response existed but verification was interrupted."
                        ),
                    }
                )
                connection.execute(
                    "UPDATE phase6_execution_attempts SET state=?, payload=? WHERE attempt_id=? AND state=?",
                    (decision, json.dumps(current_payload, ensure_ascii=False), attempt_id, current),
                )
                connection.execute(
                    "UPDATE phase6_dispatches SET state=?, payload=? WHERE dispatch_id=? AND state=?",
                    (
                        decision,
                        json.dumps({**current_payload, "dispatch_id": current_payload.get("dispatch_id")}, ensure_ascii=False),
                        current_payload.get("dispatch_id"),
                        current,
                    ),
                )
                connection.execute(
                    "INSERT INTO phase6_recovery_decisions VALUES (?, ?, ?, ?, ?, ?)",
                    (recovery_key, attempt_id, current, decision, json.dumps(current_payload, ensure_ascii=False), _now()),
                )
                recovered.append(ExecutionAttempt(**current_payload))
        return recovered

    def save_verification(self, verification: VerificationRecord) -> None:
        self.state.execute(
            "INSERT INTO phase6_verifications VALUES (?, ?, ?, ?, ?, ?)",
            (
                verification.verification_id,
                verification.plan_id,
                verification.execution_id,
                verification.status,
                json.dumps(verification.to_dict(), ensure_ascii=False),
                verification.observation_ended_at,
            ),
        )

    def list_verifications(self, plan_id: str) -> list[VerificationRecord]:
        rows = self.state.fetch_all(
            "SELECT payload FROM phase6_verifications WHERE plan_id = ? "
            "ORDER BY created_at ASC, verification_id ASC",
            (plan_id,),
        )
        payloads = [json.loads(row[0]) for row in rows]
        for payload in payloads:
            payload["evidence_references"] = tuple(payload["evidence_references"])
            payload["external_identifiers"] = tuple(payload["external_identifiers"])
        return [VerificationRecord(**payload) for payload in payloads]

    def save_outcome(self, outcome: OutcomeRevision) -> None:
        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            connection.execute(
                "INSERT INTO phase6_outcome_revisions VALUES (?, ?, ?, ?, ?, ?)",
                (
                    outcome.outcome_revision_id,
                    outcome.plan_id,
                    outcome.previous_revision_id,
                    outcome.status,
                    json.dumps(outcome.to_dict(), ensure_ascii=False),
                    outcome.derived_at,
                ),
            )
        if self._test_boundary_hook is not None:
            self._test_boundary_hook("after_outcome_commit", outcome.plan_id)

    def list_outcomes(self, plan_id: str) -> list[OutcomeRevision]:
        rows = self.state.fetch_all(
            "SELECT payload FROM phase6_outcome_revisions WHERE plan_id = ? "
            "ORDER BY created_at ASC, outcome_revision_id ASC",
            (plan_id,),
        )
        payloads = [json.loads(row[0]) for row in rows]
        for payload in payloads:
            payload["attempt_ids"] = tuple(payload["attempt_ids"])
            payload["verification_ids"] = tuple(payload["verification_ids"])
        return [OutcomeRevision(**payload) for payload in payloads]

    def latest_outcome(self, plan_id: str) -> OutcomeRevision | None:
        outcomes = self.list_outcomes(plan_id)
        return outcomes[-1] if outcomes else None

    def save_reconciliation(self, case: ReconciliationCase) -> None:
        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            connection.execute(
                "INSERT OR REPLACE INTO phase6_reconciliation_cases VALUES (?, ?, ?, ?, ?, ?)",
                (
                    case.reconciliation_id,
                    case.plan_id,
                    case.attempt_id,
                    case.state,
                    json.dumps(case.to_dict(), ensure_ascii=False),
                    case.created_at,
                ),
            )

    def save_compensation(self, record: CompensationRecord) -> None:
        self.state.execute(
            "INSERT INTO phase6_compensations VALUES (?, ?, ?, ?, ?, ?)",
            (
                record.compensation_id,
                record.original_plan_id,
                record.compensation_plan_id,
                record.status,
                json.dumps(record.to_dict(), ensure_ascii=False),
                record.created_at,
            ),
        )

    def claim_retry(self, original_attempt_id: str, retry_plan_id: str) -> None:
        try:
            self.state.execute(
                "INSERT INTO phase6_retry_records VALUES (?, ?, ?)",
                (original_attempt_id, retry_plan_id, _now()),
            )
        except Exception as exc:  # sqlite unique constraint, normalized here
            raise Phase6Error("a retry has already been created for this attempt") from exc

    def save_workflow(self, workflow: ActionWorkflow) -> None:
        payload = json.dumps(workflow.to_dict(), ensure_ascii=False)
        self.state.execute(
            "INSERT INTO phase6_workflows VALUES (?, ?, ?, ?, ?, ?, ?)",
            (workflow.workflow_id, workflow.version, workflow.workflow_hash,
             workflow.status, payload, workflow.created_at, workflow.updated_at),
        )
        self.state.execute(
            "INSERT INTO phase6_workflow_revisions VALUES (?, ?, ?, ?, ?, ?)",
            (_new_id("workflow-revision"), workflow.workflow_id, workflow.version,
             workflow.workflow_hash, payload, workflow.created_at),
        )

    def update_workflow(self, workflow: ActionWorkflow) -> None:
        self.state.execute(
            "UPDATE phase6_workflows SET version = ?, workflow_hash = ?, status = ?, "
            "payload = ?, updated_at = ? WHERE workflow_id = ?",
            (workflow.version, workflow.workflow_hash, workflow.status,
             json.dumps(workflow.to_dict(), ensure_ascii=False), workflow.updated_at,
             workflow.workflow_id),
        )

    @staticmethod
    def _workflow_from_payload(raw: str) -> ActionWorkflow:
        payload = json.loads(raw)
        payload["steps"] = tuple(
            WorkflowStep(**{**step, "dependencies": tuple(step.get("dependencies", ()))})
            for step in payload["steps"]
        )
        return ActionWorkflow(**payload)

    def get_workflow(self, workflow_id: str) -> ActionWorkflow | None:
        row = self.state.fetch_one(
            "SELECT payload FROM phase6_workflows WHERE workflow_id = ?", (workflow_id,)
        )
        return self._workflow_from_payload(row[0]) if row else None

    def list_workflow_revisions(self, workflow_id: str) -> list[ActionWorkflow]:
        rows = self.state.fetch_all(
            "SELECT payload FROM phase6_workflow_revisions WHERE workflow_id = ? "
            "ORDER BY version ASC, created_at ASC",
            (workflow_id,),
        )
        return [self._workflow_from_payload(row[0]) for row in rows]

    def save_autonomy_policy(self, policy: AutonomyPolicy) -> None:
        self.state.execute(
            "INSERT OR REPLACE INTO phase6_autonomy_policies VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (policy.policy_id, policy.principal_id, policy.conversation_id, policy.level,
             json.dumps(list(policy.allowed_risks)), policy.max_proposals,
             policy.cooldown_seconds, int(policy.paused),
             json.dumps(policy.to_dict(), ensure_ascii=False), policy.updated_at),
        )

    def get_autonomy_policy(self, principal_id: str, conversation_id: str | None) -> AutonomyPolicy | None:
        row = self.state.fetch_one(
            "SELECT payload FROM phase6_autonomy_policies WHERE principal_id = ? "
            "AND conversation_id IS ?",
            (principal_id, conversation_id),
        )
        if row is None and conversation_id is not None:
            row = self.state.fetch_one(
                "SELECT payload FROM phase6_autonomy_policies WHERE principal_id = ? "
                "AND conversation_id IS NULL", (principal_id,)
            )
        return AutonomyPolicy(**{**json.loads(row[0]), "allowed_risks": tuple(json.loads(row[0])["allowed_risks"])}) if row else None

    def save_proposal(self, proposal: ActionProposal) -> None:
        self.state.execute(
            "INSERT INTO phase6_action_proposals VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (proposal.proposal_id, proposal.plan_id, proposal.plan_hash,
             proposal.principal_id, proposal.conversation_id, proposal.status,
             json.dumps(proposal.to_dict(), ensure_ascii=False), proposal.created_at),
        )

    def list_proposals(self, principal_id: str, conversation_id: str | None = None) -> list[ActionProposal]:
        if conversation_id is None:
            rows = self.state.fetch_all(
                "SELECT payload FROM phase6_action_proposals WHERE principal_id = ? "
                "ORDER BY created_at ASC, proposal_id ASC", (principal_id,)
            )
        else:
            rows = self.state.fetch_all(
                "SELECT payload FROM phase6_action_proposals WHERE principal_id = ? "
                "AND conversation_id = ? ORDER BY created_at ASC, proposal_id ASC",
                (principal_id, conversation_id),
            )
        return [ActionProposal(**{**json.loads(row[0]), "suppression_reasons": tuple(json.loads(row[0])["suppression_reasons"])}) for row in rows]

    def update_proposal_status(self, proposal: ActionProposal, status: str) -> ActionProposal:
        if status not in {"proposed", "suppressed", "revoked"}:
            raise Phase6Error(f"invalid proposal status: {status}")
        updated = replace(proposal, status=status, revoked_at=_now() if status == "revoked" else proposal.revoked_at)
        self.state.execute(
            "UPDATE phase6_action_proposals SET status = ?, payload = ? WHERE proposal_id = ?",
            (status, json.dumps(updated.to_dict(), ensure_ascii=False), proposal.proposal_id),
        )
        return updated

    def save_integrity_snapshot(self, snapshot_id: str, digest: str, payload: dict[str, Any], created_at: str) -> None:
        self.state.execute(
            "INSERT INTO phase6_integrity_snapshots VALUES (?, ?, ?, ?)",
            (snapshot_id, digest, json.dumps(payload, ensure_ascii=False, sort_keys=True), created_at),
        )


@dataclass(frozen=True)
class ExecutorBinding:
    capability_id: str
    executor_id: str
    executor_version: str
    health_status: str
    registered_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CapabilityRegistry:
    """Stage 1 registry facade over the existing Agency capability authority."""

    def __init__(self, agency: Any) -> None:
        self.agency = agency

    def get(self, capability_id: str) -> Any | None:
        return self.agency.get_capability(capability_id)

    def list_available(self) -> list[Any]:
        return self.agency.list_available_capabilities()

    def inspect(self, capability_id: str) -> dict[str, Any]:
        return self.agency.inspect_capability(capability_id)

    def validate(self, capability_id: str) -> Any:
        return self.agency.check_capability_available(capability_id)


class ExecutorRegistry:
    """Explicit Phase 6 executor binding registry.

    The actual executor map remains owned by AgencyService.  This registry
    exposes a typed, health-aware view and registers only named capability
    bindings; it never executes an adapter.
    """

    def __init__(self, agency: Any) -> None:
        self.agency = agency
        self._bindings: dict[str, ExecutorBinding] = {}

    def register(
        self,
        capability_id: str,
        executor: Any,
        *,
        executor_id: str | None = None,
        executor_version: str = "1.0",
        health_status: str = "available",
    ) -> ExecutorBinding:
        capability = self.agency.get_capability(capability_id)
        if capability is None:
            raise Phase6Error(f"Unknown capability: {capability_id}")
        if not callable(getattr(executor, "execute", None)):
            raise Phase6Error("executor must expose callable execute(action)")
        if health_status not in {"available", "degraded", "unavailable"}:
            raise Phase6Error(f"invalid executor health_status: {health_status}")
        self.agency.register_executor(capability_id, executor)
        binding = ExecutorBinding(
            capability_id=capability_id,
            executor_id=executor_id or getattr(executor, "name", capability_id),
            executor_version=_text(executor_version, "executor_version"),
            health_status=health_status,
            registered_at=_now(),
        )
        self._bindings[capability_id] = binding
        return binding

    def get(self, capability_id: str) -> ExecutorBinding | None:
        binding = self._bindings.get(capability_id)
        if binding is not None:
            return binding
        executor = getattr(self.agency, "_executors", {}).get(capability_id)
        if executor is None:
            return None
        binding = ExecutorBinding(
            capability_id=capability_id,
            executor_id=getattr(executor, "name", capability_id),
            executor_version="legacy",
            health_status="available",
            registered_at="legacy",
        )
        self._bindings[capability_id] = binding
        return binding

    def is_available(self, capability_id: str) -> bool:
        binding = self.get(capability_id)
        return bool(binding and binding.health_status == "available")

    def list(self) -> list[ExecutorBinding]:
        for capability_id in getattr(self.agency, "_executors", {}):
            self.get(capability_id)
        return [self._bindings[key] for key in sorted(self._bindings)]


class _LocalPathBoundary:
    """Scope-bound path resolver shared by the real local adapters."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        if not self.root.exists() or not self.root.is_dir():
            raise Phase6Error("local adapter root must be an existing directory")

    def resolve(self, value: Any) -> Path:
        if not isinstance(value, str) or not value.strip():
            raise PreEffectRejection("local path must be a non-empty relative path")
        requested = Path(value)
        if requested.is_absolute():
            raise PreEffectRejection("local adapter accepts only relative paths")
        target = (self.root / requested).resolve(strict=False)
        if target == self.root or self.root not in target.parents:
            raise PreEffectRejection("local path escapes the registered adapter root")
        return target


class LocalFileReadExecutor:
    """Real read-only local provider used for bounded Stage 7 acceptance."""

    name = "local-file-read"

    def __init__(self, root: str | Path) -> None:
        self.boundary = _LocalPathBoundary(root)

    def execute(self, command: ExecutionCommand) -> dict[str, Any]:
        target = self.boundary.resolve(command.parameters.get("path"))
        if not target.exists() or not target.is_file():
            raise PreEffectRejection("local file does not exist")
        data = target.read_bytes()
        return {
            "path": str(target.relative_to(self.boundary.root)),
            "content": data.decode("utf-8"),
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }


class LocalFileCreateExecutor:
    """Real reversible local provider: atomically creates a new file only.

    It deliberately refuses overwrite. Compensation removes only a file whose
    content still matches the exact content created by this command.
    """

    name = "local-file-create"

    def __init__(self, root: str | Path) -> None:
        self.boundary = _LocalPathBoundary(root)

    def execute(self, command: ExecutionCommand) -> dict[str, Any]:
        target = self.boundary.resolve(command.parameters.get("path"))
        content = command.parameters.get("content")
        if not isinstance(content, str):
            raise PreEffectRejection("local file content must be a string")
        if target.exists():
            raise PreEffectRejection("local file already exists; overwrite is not supported")
        if not target.parent.exists() or not target.parent.is_dir():
            raise PreEffectRejection("local file parent directory does not exist")
        encoded = content.encode("utf-8")
        digest = hashlib.sha256(encoded).hexdigest()
        temporary_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=target.parent, prefix=".sandy-create-", delete=False
            ) as handle:
                temporary_name = handle.name
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, target)
            temporary_name = None
        finally:
            if temporary_name:
                try:
                    os.unlink(temporary_name)
                except FileNotFoundError:
                    pass
        return {
            "path": str(target.relative_to(self.boundary.root)),
            "sha256": digest,
            "bytes": len(encoded),
            "created": True,
        }

    def compensate(self, command: ExecutionCommand, outcome: dict[str, Any]) -> dict[str, Any]:
        target = self.boundary.resolve(command.parameters.get("path"))
        content = command.parameters.get("content")
        if not isinstance(content, str):
            raise PreEffectRejection("compensation content is not bound to the original command")
        expected = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if not target.exists():
            return {"path": str(target.relative_to(self.boundary.root)), "deleted": False, "reason": "already absent"}
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise PreEffectRejection("created file changed; safe compensation is blocked")
        target.unlink()
        return {"path": str(target.relative_to(self.boundary.root)), "deleted": True, "sha256": expected}


def install_local_filesystem_adapters(agency: Any, root: str | Path) -> dict[str, Any]:
    """Explicitly register the real local Stage 7 providers.

    Registration is opt-in so merely starting Sandy never grants filesystem
    access. The caller must still provide an authenticated principal and exact
    approval for the mutation capability.
    """

    _LocalPathBoundary(root)
    definitions = {
        "filesystem.local.read": {
            "name": "Read a registered local file",
            "risk_level": "low",
            "requires_approval": False,
            "input_schema": {"path": "string"},
            "supported_operations": ["read"],
            "executor": LocalFileReadExecutor(root),
        },
        "filesystem.local.create": {
            "name": "Create a new file in a registered local root",
            "risk_level": "medium",
            "requires_approval": True,
            "input_schema": {"path": "string", "content": "string"},
            "supported_operations": ["create"],
            "executor": LocalFileCreateExecutor(root),
        },
    }
    for capability_id, definition in definitions.items():
        if agency.get_capability(capability_id) is None:
            agency.capabilities.create_capability(
                capability_id,
                definition["name"],
                category="filesystem",
                risk_level=definition["risk_level"],
                enabled=True,
                requires_approval=definition["requires_approval"],
                source="system",
                input_schema=definition["input_schema"],
                supported_operations=definition["supported_operations"],
                limitations=["registered-root-only", "no-overwrite"],
                provider="local-filesystem",
                version="1.0",
                health_status="available",
            )
        agency.phase6.executor_registry.register(
            capability_id,
            definition["executor"],
            executor_id=definition["executor"].name,
            executor_version="1.0",
        )
    return {
        capability_id: agency.phase6.executor_registry.get(capability_id)
        for capability_id in definitions
    }


class Phase6ActionService:
    """Stages 1-2 facade over the existing Agency authority."""

    def __init__(self, agency: Any) -> None:
        self.agency = agency
        self.store = Phase6PlanStore(agency.state)
        self.capability_registry = CapabilityRegistry(agency)
        self.executor_registry = ExecutorRegistry(agency)

    def initialize(self) -> None:
        self.store.initialize()
        # A newly constructed service treats interrupted invocations as
        # ambiguous/reconciling before accepting any new work.
        self.store.recover_after_restart()

    def ingress(self, content: str, **kwargs: Any) -> ActionIngressEnvelope:
        return ActionIngressEnvelope.create(content, **kwargs)

    def request(
        self,
        envelope: ActionIngressEnvelope,
        *,
        requested_operation: str,
        target_hint: Any = None,
        raw_parameters: dict[str, Any] | None = None,
        context_reference_ids: list[str] | tuple[str, ...] = (),
        sensitivity: str = "normal",
    ) -> Phase6ActionRequest:
        operation = _text(requested_operation, "requested_operation")
        parameters = _safe_json_value(raw_parameters or {})
        if not isinstance(parameters, dict):  # defensive; _canonical preserves maps
            raise Phase6Error("raw_parameters must be an object")
        request = Phase6ActionRequest(
            request_id=envelope.request_id,
            principal_id=envelope.principal_id,
            conversation_id=envelope.conversation_id,
            session_id=envelope.authenticated_session_id,
            source_type=envelope.source_type,
            source_trust=envelope.source_trust,
            requested_operation=operation,
            target_hint=_safe_json_value(target_hint),
            raw_parameters=parameters,
            context_reference_ids=tuple(_text(item, "context_reference_id") for item in context_reference_ids),
            sensitivity=_text(sensitivity, "sensitivity"),
            received_at=envelope.received_at,
        )
        self.store.save_request(request)
        return request

    def normalize(
        self,
        request: Phase6ActionRequest,
        *,
        capability_id: str,
        operation: str | None = None,
        target: Any = None,
        parameters: dict[str, Any] | None = None,
        provider_account_id: str | None = None,
        tenant_id: str | None = None,
        credential_scope_reference: str | None = None,
        target_revision: str | None = None,
        missing_fields: list[str] | tuple[str, ...] = (),
        ambiguous_fields: list[str] | tuple[str, ...] = (),
        recipient_resolution: str | None = None,
        context_freshness: str = "unknown",
    ) -> NormalizedAction:
        capability_id = _text(capability_id, "capability_id")
        capability = self.agency.get_capability(capability_id)
        if capability is None:
            raise Phase6Error(f"Unknown capability: {capability_id}")
        selected_operation = _text(operation or request.requested_operation, "operation")
        if capability.supported_operations and selected_operation not in capability.supported_operations:
            raise Phase6Error(
                f"Operation '{selected_operation}' is not supported by capability '{capability_id}'"
            )
        typed = _safe_json_value(parameters if parameters is not None else request.raw_parameters)
        if not isinstance(typed, dict):
            raise Phase6Error("typed parameters must be an object")
        self._validate_schema(capability.input_schema, typed)
        normalized = NormalizedAction(
            normalized_action_id=_new_id("normalized"),
            request_id=request.request_id,
            principal_id=request.principal_id,
            conversation_id=request.conversation_id,
            capability_id=capability.capability_id,
            capability_version=capability.version,
            operation=selected_operation,
            target=_safe_json_value(target if target is not None else request.target_hint),
            typed_parameters=typed,
            provider_account_id=provider_account_id,
            tenant_id=tenant_id,
            credential_scope_reference=credential_scope_reference,
            target_revision=target_revision,
            missing_fields=tuple(_text(item, "missing_field") for item in missing_fields),
            ambiguous_fields=tuple(_text(item, "ambiguous_field") for item in ambiguous_fields),
            recipient_resolution=recipient_resolution,
            context_freshness=_text(context_freshness, "context_freshness"),
            normalization_evidence=("schema_validated", "registered_capability"),
        )
        self.store.save_normalized(normalized)
        return normalized

    def plan(
        self,
        normalized: NormalizedAction,
        *,
        risk_class: str | None = None,
        risk_factors: list[str] | tuple[str, ...] = (),
        reversibility: str = "unknown",
        approval_policy: str = "pending_phase6_approval",
        side_effects: list[str] | tuple[str, ...] = (),
        preconditions: list[str] | tuple[str, ...] = (),
        postconditions: list[str] | tuple[str, ...] = (),
        preview: str | None = None,
        dry_run: bool = True,
        idempotency_key: str | None = None,
        verification_strategy: str = "pending_phase6_verifier",
        rollback_strategy: str | None = None,
        expires_at: str | None = None,
        security_policy_version: str = "security.v1",
        risk_policy_version: str = "phase6-risk.v1",
    ) -> ActionPlan:
        if normalized.missing_fields or normalized.ambiguous_fields:
            raise Phase6Error("cannot create an action plan with missing or ambiguous fields")
        capability = self.agency.get_capability(normalized.capability_id)
        if capability is None:
            raise Phase6Error(f"Unknown capability: {normalized.capability_id}")
        if not self.executor_registry.is_available(normalized.capability_id):
            raise Phase6Error("No executor registered for capability")
        risk = risk_class or capability.risk_level
        if risk not in {"low", "medium", "high", "critical", *RISK_CLASSES}:
            raise Phase6Error(f"invalid risk_class: {risk}")
        key = idempotency_key or _new_id("phase6-idem")
        plan_data = {
            "canonicalization_version": "phase6.v1",
            "security_policy_version": security_policy_version,
            "risk_policy_version": risk_policy_version,
            "capability_id": capability.capability_id,
            "capability_version": capability.version,
            "operation": normalized.operation,
            "executor_binding": normalized.capability_id,
            "principal_id": normalized.principal_id,
            "conversation_id": normalized.conversation_id,
            "exact_parameters": normalized.typed_parameters,
            "target": normalized.target,
            "provider_account_id": normalized.provider_account_id,
            "tenant_id": normalized.tenant_id,
            "credential_scope_reference": normalized.credential_scope_reference,
            "target_precondition": normalized.target_revision,
            "side_effects": list(side_effects),
            "preconditions": list(preconditions),
            "postconditions": list(postconditions),
            "risk_class": risk,
            "risk_factors": list(risk_factors),
            "reversibility": reversibility,
            "approval_policy": approval_policy,
            "idempotency_key": key,
            "verification_strategy": verification_strategy,
            "rollback_strategy": rollback_strategy,
            "expires_at": expires_at,
        }
        digest = canonical_digest(plan_data)
        existing = self.store.get_plan_by_hash(digest)
        if existing is not None:
            return existing
        plan = ActionPlan(
            plan_id=_new_id("plan"),
            normalized_action_id=normalized.normalized_action_id,
            principal_id=normalized.principal_id,
            conversation_id=normalized.conversation_id,
            canonicalization_version="phase6.v1",
            capability_id=capability.capability_id,
            capability_version=capability.version,
            operation=normalized.operation,
            executor_binding=normalized.capability_id,
            exact_parameters=normalized.typed_parameters,
            target=normalized.target,
            provider_account_id=normalized.provider_account_id,
            tenant_id=normalized.tenant_id,
            credential_scope_reference=normalized.credential_scope_reference,
            target_precondition=normalized.target_revision,
            side_effects=tuple(_text(item, "side_effect") for item in side_effects),
            preconditions=tuple(_text(item, "precondition") for item in preconditions),
            postconditions=tuple(_text(item, "postcondition") for item in postconditions),
            risk_class=risk,
            risk_factors=tuple(_text(item, "risk_factor") for item in risk_factors),
            reversibility=_text(reversibility, "reversibility"),
            approval_policy=_text(approval_policy, "approval_policy"),
            preview=preview or self._default_preview(normalized, risk),
            dry_run=bool(dry_run),
            idempotency_key=key,
            verification_strategy=_text(verification_strategy, "verification_strategy"),
            rollback_strategy=rollback_strategy,
            expires_at=expires_at,
            plan_hash=digest,
            security_policy_version=security_policy_version,
            risk_policy_version=risk_policy_version,
        )
        self.store.save_plan(plan)
        return plan

    def assess_risk(self, plan: ActionPlan) -> RiskDecision:
        """Apply deterministic R0-R4 policy to an immutable plan."""

        capability = self.agency.get_capability(plan.capability_id)
        if capability is None:
            raise Phase6Error(f"Unknown capability: {plan.capability_id}")
        raw = str(plan.risk_class).upper()
        risk_map = {"LOW": "R1", "MEDIUM": "R2", "HIGH": "R3", "CRITICAL": "R4"}
        risk = raw if raw in RISK_CLASSES else risk_map.get(raw)
        if risk is None:
            raise Phase6Error(f"invalid plan risk class: {plan.risk_class}")
        factors = list(plan.risk_factors)
        if capability.provider not in {"system", "sandy"}:
            factors.append("external-provider")
        if plan.reversibility.casefold() in {"none", "irreversible", "unknown"}:
            factors.append("reversibility-not-established")
        if plan.target_precondition is None and plan.target is not None:
            factors.append("target-precondition-not-bound")
        if plan.risk_class.casefold() in {"low", "r1"} and not plan.side_effects:
            risk = "R0"
        # A declared high capability floor can never be lowered by caller input.
        floor = {"low": "R1", "medium": "R2", "high": "R3", "critical": "R4"}.get(
            capability.risk_level, "R4"
        )
        no_effect_plan = not plan.side_effects and plan.reversibility.casefold() in {"none", "read-only"}
        if risk != "R0" and int(risk[1]) < int(floor[1]):
            risk = floor
            factors.append("capability-risk-floor")
        if risk == "R0" and not no_effect_plan:
            risk = floor
            factors.append("capability-risk-floor")
        assurance = {"R0": "A1", "R1": "A1", "R2": "A2", "R3": "A3", "R4": "A4"}[risk]
        approval_required = risk in {"R2", "R3", "R4"} or capability.requires_approval
        decision = RiskDecision(
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            risk_class=risk,
            risk_factors=tuple(dict.fromkeys(factors)),
            approval_required=approval_required,
            required_assurance=assurance,
            autonomy_allowed=risk in {"R0", "R1"} and not approval_required,
            verification_source="capability-declared-verifier",
            explanation=(
                f"Risk {risk} determined from capability floor, side effects, "
                "provider scope, reversibility, and target binding."
            ),
            created_at=_now(),
        )
        self.store.save_risk(decision)
        return decision

    def get_risk_decision(self, plan: ActionPlan) -> RiskDecision | None:
        decision = self.store.get_risk(plan.plan_id)
        if decision is not None and decision.plan_hash != plan.plan_hash:
            raise Phase6Error("risk decision does not match the current plan hash")
        return decision

    def request_approval(
        self,
        plan: ActionPlan,
        *,
        reason: str = "",
        approval_scope: str = "exact-plan",
    ) -> Phase6Approval:
        decision = self.get_risk_decision(plan) or self.assess_risk(plan)
        if approval_scope not in {"exact-plan", "bounded-task", "temporary", "recurring"}:
            raise Phase6Error(f"invalid approval scope: {approval_scope}")
        if decision.risk_class in {"R3", "R4"} and approval_scope != "exact-plan":
            raise Phase6Error("high-impact actions require exact-plan approval")
        current = self.store.latest_approval(plan.plan_id)
        if current is not None and current.status == "approved":
            return current
        approval = Phase6Approval(
            approval_id=_new_id("approval"),
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            parameters_digest=canonical_digest(plan.exact_parameters),
            principal_id=plan.principal_id,
            approved_by=None,
            approval_scope=approval_scope,
            channel="pending",
            channel_assurance="none",
            status="pending",
            reason=reason or f"Approval required for {decision.risk_class} action",
            issued_at=_now(),
            expires_at=plan.expires_at,
        )
        self.store.save_approval(approval)
        return approval

    def approve_plan(
        self,
        plan: ActionPlan,
        *,
        approved_by: str = "user",
        channel: str = "interactive",
        channel_assurance: str | None = None,
        reason: str = "",
        expires_at: str | None = None,
        approval_scope: str = "exact-plan",
    ) -> Phase6Approval:
        decision = self.get_risk_decision(plan) or self.assess_risk(plan)
        if approval_scope not in {"exact-plan", "bounded-task", "temporary", "recurring"}:
            raise Phase6Error(f"invalid approval scope: {approval_scope}")
        if decision.risk_class in {"R3", "R4"} and approval_scope != "exact-plan":
            raise Phase6Error("high-impact actions require exact-plan approval")
        if approval_scope in {"temporary", "recurring"} and not (expires_at or plan.expires_at):
            raise Phase6Error(f"{approval_scope} approval requires expiry")
        assurance = channel_assurance or decision.required_assurance
        assurance_levels = {"none": 0, "A1": 1, "A2": 2, "A3": 3, "A4": 4}
        if channel.casefold() in {"untrusted", "quoted", "transcript", "model", "memory"}:
            raise Phase6Error("untrusted approval channel is never valid")
        if assurance_levels.get(assurance, 0) < assurance_levels[decision.required_assurance]:
            raise Phase6Error(
                f"approval assurance {assurance} is insufficient; "
                f"{decision.required_assurance} is required"
            )
        authority = approved_by
        security = getattr(self.agency, "security_service", None)
        if security is not None:
            try:
                authority = security.normalize_action_authority(
                    approved_by,
                    allow_privileged=getattr(self.agency, "allow_privileged_authority", False),
                )
                permission = security.authorize(authority, "approve", "action")
            except Exception as exc:  # noqa: BLE001
                raise Phase6Error(str(exc)) from exc
            if not permission.allowed:
                raise Phase6Error(permission.reason)
        prior = self.store.latest_approval(plan.plan_id)
        if prior is not None and prior.status == "approved":
            self.store.update_approval_status(prior, status="superseded")
        approval = Phase6Approval(
            approval_id=_new_id("approval"),
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            parameters_digest=canonical_digest(plan.exact_parameters),
            principal_id=plan.principal_id,
            approved_by=authority,
            approval_scope=approval_scope,
            channel=_text(channel, "channel"),
            channel_assurance=assurance,
            status="approved",
            reason=reason or "Exact action plan approved",
            issued_at=_now(),
            expires_at=expires_at or plan.expires_at,
        )
        self.store.save_approval(approval)
        return approval

    def deny_plan(self, plan: ActionPlan, *, reason: str = "Denied") -> Phase6Approval:
        pending = self.store.latest_approval(plan.plan_id) or self.request_approval(plan)
        return self.store.update_approval_status(pending, status="denied", reason=reason)

    def revoke_plan(self, plan: ActionPlan, *, revoked_by: str = "user") -> Phase6Approval:
        approval = self.store.latest_approval(plan.plan_id)
        if approval is None or approval.status != "approved":
            raise Phase6Error("no active approval exists for plan")
        return self.store.update_approval_status(
            approval, status="revoked", revoked_at=_now(), revoked_by=revoked_by
        )

    def inspect_plan(self, plan: ActionPlan) -> dict[str, Any]:
        decision = self.get_risk_decision(plan)
        return {
            "plan": plan.to_dict(),
            "risk": decision.to_dict() if decision else None,
            "approvals": [item.to_dict() for item in self.store.list_approvals(plan.plan_id)],
            "dispatch": self.store.find_dispatch(plan.idempotency_key),
        }

    def cancel_plan(self, plan: ActionPlan) -> str:
        existing = self.store.find_dispatch(plan.idempotency_key)
        if existing is not None and existing[3] not in {"prepared", "dispatch_reserved"}:
            raise Phase6Error("plan has already crossed the cancellation boundary")
        return self.store.cancel_before_dispatch(plan)

    def execute_plan(self, plan: ActionPlan, *, deadline: str | None = None) -> Phase6ExecutionResult:
        """Reserve and invoke exactly one approved command.

        This method reports provider acknowledgement, not verified completion;
        Stage 5 owns postcondition verification and success promotion.
        """

        if getattr(self.agency, "runtime_readiness", "READY") != "READY":
            raise Phase6Error(
                f"runtime is not ready for mutation or dispatch: {self.agency.runtime_readiness}"
            )
        if plan.status in {"invalidated", "expired"}:
            raise Phase6Error(f"plan cannot execute in status {plan.status}")
        if canonical_digest(plan.canonical_payload()) != plan.plan_hash:
            raise Phase6Error("plan hash mismatch; execution is denied")
        decision = self.get_risk_decision(plan) or self.assess_risk(plan)
        approval = self.store.latest_approval(plan.plan_id)
        if decision.approval_required:
            if approval is None or approval.status != "approved":
                raise Phase6Error("exact plan approval is required")
            if approval.plan_hash != plan.plan_hash or approval.parameters_digest != canonical_digest(plan.exact_parameters):
                raise Phase6Error("approval no longer matches exact plan parameters")
            if approval.expires_at and approval.expires_at <= _now():
                self.store.update_approval_status(approval, status="expired")
                raise Phase6Error("approval has expired")
        capability_check = self.agency.check_capability_available(plan.capability_id)
        if not capability_check.available:
            raise Phase6Error(capability_check.reason)
        binding = self.executor_registry.get(plan.capability_id)
        if binding is None or binding.health_status != "available":
            raise Phase6Error("executor is unavailable")
        security = getattr(self.agency, "security_service", None)
        if security is not None:
            principal = security.resolve_established_principal(plan.principal_id)
            permission = security.authorize(
                principal,
                "execute",
                f"capability:{plan.capability_id}",
                action_id=plan.plan_id,
                requires_approval=decision.approval_required,
                capability_enabled=True,
            )
            if not permission.allowed:
                raise Phase6Error(permission.reason)
        dispatch_id = _new_id("dispatch")
        command = ExecutionCommand(
            dispatch_id=dispatch_id,
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            capability_id=plan.capability_id,
            capability_version=plan.capability_version,
            operation=plan.operation,
            target=plan.target,
            parameters=plan.exact_parameters,
            provider_account_id=plan.provider_account_id,
            tenant_id=plan.tenant_id,
            credential_scope_reference=plan.credential_scope_reference,
            target_precondition=plan.target_precondition,
            idempotency_key=plan.idempotency_key,
            deadline=deadline,
        )
        dispatch_id, attempt_id, _, dispatch_state = self.store.reserve_dispatch(
            plan=plan, command=command
        )
        if dispatch_state == "settled":
            attempt = self.store.get_attempt(attempt_id)
            return Phase6ExecutionResult(
                plan.plan_id, dispatch_id, attempt_id, "settled", "acknowledged", True, True,
                None, None, "Existing idempotent dispatch was already settled."
            )
        if dispatch_state in {"timed_out_ambiguous", "ambiguous", "reconciling"}:
            raise Phase6Error(
                "existing dispatch has an unknown outcome; reconciliation is required and blind retry is denied"
            )
        if dispatch_state == "cancelled_before_dispatch":
            raise Phase6Error("plan was cancelled before dispatch")
        self.store.transition_attempt(attempt_id, "invoking", expected_state="dispatch_reserved")
        executor = getattr(self.agency, "_executors", {}).get(plan.capability_id)
        if executor is None:
            raise Phase6Error("executor binding disappeared before invocation")
        try:
            raw_result = executor.execute(command)
            result = _redact_runtime_value(raw_result)
            self.store.transition_attempt(
                attempt_id,
                "response_received",
                expected_state="invoking",
            )
            self.store.transition_attempt(attempt_id, "acknowledged", expected_state="response_received")
            self.store.transition_attempt(attempt_id, "settled", expected_state="acknowledged")
            return Phase6ExecutionResult(
                plan.plan_id,
                dispatch_id,
                attempt_id,
                "settled",
                "acknowledged",
                True,
                True,
                result,
                None,
                "Provider acknowledged the command; completion still requires verification.",
            )
        except PreEffectRejection as exc:
            self.store.transition_attempt(
                attempt_id,
                "provider_rejected",
                expected_state="invoking",
                error_class=type(exc).__name__,
                redacted_error=_redact_error(exc),
            )
            return Phase6ExecutionResult(
                plan.plan_id, dispatch_id, attempt_id, "provider_rejected", "failed", False,
                False, None, type(exc).__name__, "Provider rejected the action before effect."
            )
        except (TimeoutError, AmbiguousInvocation) as exc:
            self.store.transition_attempt(
                attempt_id,
                "timed_out_ambiguous",
                expected_state="invoking",
                error_class=type(exc).__name__,
                redacted_error=_redact_error(exc),
            )
            return Phase6ExecutionResult(
                plan.plan_id, dispatch_id, attempt_id, "timed_out_ambiguous", "unknown", True,
                False, None, type(exc).__name__,
                "The provider outcome is unknown and requires reconciliation; no retry was performed.",
            )
        except Exception as exc:  # noqa: BLE001
            self.store.transition_attempt(
                attempt_id,
                "invocation_failed",
                expected_state="invoking",
                error_class=type(exc).__name__,
                redacted_error=_redact_error(exc),
            )
            return Phase6ExecutionResult(
                plan.plan_id, dispatch_id, attempt_id, "invocation_failed", "failed", False,
                False, None, type(exc).__name__, "Executor failed without a verified completion."
            )

    def verify_execution(
        self,
        plan: ActionPlan,
        execution: Phase6ExecutionResult,
        *,
        evidence: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    ) -> OutcomeRevision:
        """Evaluate trusted postcondition evidence and append an outcome revision.

        Evidence must be supplied by an adapter/verifier boundary.  This method
        never treats a process return value or model assertion as completion.
        """

        if execution.plan_id != plan.plan_id:
            raise Phase6Error("verification execution does not belong to this plan")
        if execution.attempt_id == "":
            raise Phase6Error("verification requires a persisted execution attempt")
        postconditions = plan.postconditions
        evidence_items = list(evidence)
        verification_records: list[VerificationRecord] = []
        if not postconditions:
            # A command without a declared postcondition cannot be promoted to
            # success; retain the acknowledgement/unknown fact explicitly.
            status = "failed" if execution.outcome_status == "failed" else "unknown"
            explanation = (
                "No declared postcondition exists; execution cannot be promoted to verified success."
            )
        else:
            for postcondition in postconditions:
                item = next(
                    (
                        candidate
                        for candidate in evidence_items
                        if candidate.get("postcondition", postcondition) == postcondition
                    ),
                    None,
                )
                verification_records.append(
                    self._build_verification_record(plan, execution, postcondition, item)
                )
            meets = [item.meets_requirement for item in verification_records]
            statuses = [item.status for item in verification_records]
            if all(meets):
                status = "succeeded"
                explanation = "All required postconditions were satisfied by sufficiently fresh bound evidence."
            elif any(item.meets_requirement for item in verification_records) and any(
                item.status == "unsatisfied" for item in verification_records
            ):
                status = "partially_succeeded"
                explanation = "Some postconditions were verified and at least one was unsatisfied."
            elif all(item.status == "unsatisfied" for item in verification_records):
                status = "failed"
                explanation = "Authoritative evidence shows the required postconditions were not satisfied."
            else:
                status = "unknown"
                explanation = "Verification evidence is missing, stale, weak, or inconclusive."
        for verification in verification_records:
            self.store.save_verification(verification)
        previous = self.store.latest_outcome(plan.plan_id)
        outcome = OutcomeRevision(
            outcome_revision_id=_new_id("outcome"),
            plan_id=plan.plan_id,
            previous_revision_id=previous.outcome_revision_id if previous else None,
            attempt_ids=(execution.attempt_id,),
            status=status,
            verification_ids=tuple(item.verification_id for item in verification_records),
            derived_at=_now(),
            explanation=explanation,
        )
        self.store.save_outcome(outcome)
        return outcome

    def _build_verification_record(
        self,
        plan: ActionPlan,
        execution: Phase6ExecutionResult,
        postcondition: str,
        item: dict[str, Any] | None,
    ) -> VerificationRecord:
        item = item or {}
        status = str(item.get("status", "unavailable")).casefold()
        if status not in VERIFICATION_STATUSES:
            raise Phase6Error(f"invalid verification status: {status}")
        source_authority = str(item.get("source_authority", "UNTRUSTED")).upper()
        observation_method = str(item.get("observation_method", "NONE")).upper()
        min_source = str(item.get("minimum_source_authority", "AUTHORITATIVE")).upper()
        min_method = str(item.get("minimum_observation_method", "READ_BACK")).upper()
        if source_authority not in SOURCE_AUTHORITY_RANK or min_source not in SOURCE_AUTHORITY_RANK:
            raise Phase6Error("invalid verification source authority")
        if observation_method not in OBSERVATION_METHOD_RANK or min_method not in OBSERVATION_METHOD_RANK:
            raise Phase6Error("invalid verification observation method")
        started = str(item.get("observation_started_at", _now()))
        ended = str(item.get("observation_ended_at", started))
        deadline = item.get("freshness_deadline")
        target_revision = item.get("observed_target_revision")
        target_ok = plan.target_precondition is None or target_revision == plan.target_precondition
        action_reference = item.get("provider_action_reference")
        causal_ok = bool(action_reference) or observation_method == "INDEPENDENT_OBSERVATION"
        fresh_ok = deadline is None or ended <= str(deadline)
        meets = (
            status == "satisfied"
            and SOURCE_AUTHORITY_RANK[source_authority] >= SOURCE_AUTHORITY_RANK[min_source]
            and OBSERVATION_METHOD_RANK[observation_method] >= OBSERVATION_METHOD_RANK[min_method]
            and target_ok
            and causal_ok
            and fresh_ok
        )
        explanation_parts = []
        if not target_ok:
            explanation_parts.append("target revision does not match")
        if not causal_ok:
            explanation_parts.append("evidence is not causally bound to the action")
        if not fresh_ok:
            explanation_parts.append("evidence is stale")
        if status == "satisfied" and not meets and not explanation_parts:
            explanation_parts.append("evidence strength is below the declared minimum")
        effective_status = status
        if status == "satisfied" and not meets:
            effective_status = "inconclusive"
        return VerificationRecord(
            verification_id=_new_id("verification"),
            execution_id=execution.attempt_id,
            plan_id=plan.plan_id,
            postcondition=postcondition,
            status=effective_status,
            source_authority=source_authority,
            observation_method=observation_method,
            minimum_source_authority=min_source,
            minimum_observation_method=min_method,
            expected_target_revision=plan.target_precondition,
            observed_target_revision=target_revision,
            provider_action_reference=action_reference,
            observation_started_at=started,
            observation_ended_at=ended,
            freshness_deadline=deadline,
            evidence_references=tuple(str(value) for value in item.get("evidence_references", ())),
            external_identifiers=tuple(str(value) for value in item.get("external_identifiers", ())),
            meets_requirement=meets,
            explanation=("Verification satisfied." if meets else "; ".join(explanation_parts) or "Verification not satisfied."),
        )

    def latest_outcome(self, plan: ActionPlan) -> OutcomeRevision | None:
        return self.store.latest_outcome(plan.plan_id)

    def render_outcome(self, plan: ActionPlan) -> str:
        """Render only the strongest claim supported by the latest outcome."""

        outcome = self.latest_outcome(plan)
        if outcome is None:
            return "No verified outcome is available."
        messages = {
            "succeeded": "The action completed successfully and its required postconditions were verified.",
            "failed": "The action failed; Sandy has not recorded it as completed.",
            "partially_succeeded": "The action partially succeeded; Sandy has not reported it as fully completed.",
            "unknown": "The action outcome is unknown; Sandy cannot claim that it completed.",
        }
        return messages.get(outcome.status, f"The action outcome is {outcome.status}.")

    def reconcile(
        self,
        plan: ActionPlan,
        *,
        attempt_id: str,
        provider_state: str,
        evidence: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
        provider_reference: str | None = None,
    ) -> OutcomeRevision:
        """Resolve an ambiguous attempt from trusted provider state."""

        attempt = self.store.get_attempt(attempt_id)
        if attempt is None or attempt.plan_id != plan.plan_id:
            raise Phase6Error("unknown or mismatched reconciliation attempt")
        if attempt.state not in {"timed_out_ambiguous", "ambiguous", "reconciling"}:
            raise Phase6Error(f"attempt is not awaiting reconciliation: {attempt.state}")
        if attempt.state != "reconciling":
            self.store.transition_attempt(attempt_id, "reconciling", expected_state=attempt.state)
        state = provider_state.casefold()
        if state not in {"applied", "succeeded", "not_applied", "rejected", "unknown"}:
            raise Phase6Error(f"invalid provider reconciliation state: {provider_state}")
        evidence_items = list(evidence)
        if state in {"applied", "succeeded", "not_applied", "rejected"} and not evidence_items:
            evidence_items = [
                {
                    "postcondition": postcondition,
                    "status": "satisfied" if state in {"applied", "succeeded"} else "unsatisfied",
                    "source_authority": "AUTHORITATIVE",
                    "observation_method": "READ_BACK",
                    "provider_action_reference": provider_reference,
                    "evidence_references": tuple(filter(None, (provider_reference,))),
                    "external_identifiers": tuple(filter(None, (provider_reference,))),
                    "observed_target_revision": plan.target_precondition,
                    "observation_ended_at": _now(),
                }
                for postcondition in plan.postconditions
            ]
        execution = Phase6ExecutionResult(
            plan_id=plan.plan_id,
            dispatch_id=attempt.dispatch_id,
            attempt_id=attempt_id,
            attempt_state=attempt.state,
            outcome_status="unknown" if state == "unknown" else "acknowledged",
            executed=True,
            acknowledged=state in {"applied", "succeeded"},
            result=None,
            error_class=None,
            message="Reconciled provider state.",
        )
        outcome = self.verify_execution(plan, execution, evidence=evidence_items)
        if outcome.status == "unknown":
            self.store.transition_attempt(attempt_id, "ambiguous", expected_state="reconciling")
        else:
            self.store.transition_attempt(attempt_id, "settled", expected_state="reconciling")
        case = ReconciliationCase(
            reconciliation_id=_new_id("reconcile"),
            plan_id=plan.plan_id,
            attempt_id=attempt_id,
            idempotency_key=plan.idempotency_key,
            state="resolved" if outcome.status != "unknown" else "unresolved",
            provider_reference=provider_reference,
            created_at=_now(),
            resolved_at=_now() if outcome.status != "unknown" else None,
            explanation=outcome.explanation,
        )
        self.store.save_reconciliation(case)
        return outcome

    def retry_plan(self, plan: ActionPlan, *, attempt_id: str) -> ActionPlan:
        """Create a new plan only for a proven pre-effect/invocation failure."""

        attempt = self.store.get_attempt(attempt_id)
        if attempt is None or attempt.plan_id != plan.plan_id:
            raise Phase6Error("unknown retry attempt")
        if attempt.state not in {"provider_rejected", "invocation_failed"}:
            raise Phase6Error("retry is denied unless no side effect is proven")
        new_plan_id = _new_id("plan-retry")
        new_key = _new_id("phase6-idem-retry")
        replacement = replace(plan, plan_id=new_plan_id, idempotency_key=new_key, status="planned", plan_hash="")
        replacement = replace(replacement, plan_hash=canonical_digest(replacement.canonical_payload()))
        self.store.claim_retry(attempt_id, replacement.plan_id)
        self.store.save_plan(replacement)
        return replacement

    def prepare_compensation(
        self,
        plan: ActionPlan,
        *,
        outcome: OutcomeRevision | None = None,
    ) -> tuple[ActionPlan, CompensationRecord]:
        """Prepare, but never authorize or execute, a separately governed undo."""

        outcome = outcome or self.latest_outcome(plan)
        if outcome is None or outcome.status not in {"succeeded", "partially_succeeded"}:
            raise Phase6Error("compensation requires a recorded succeeded or partial outcome")
        executor = getattr(self.agency, "_executors", {}).get(plan.capability_id)
        if executor is None or not callable(getattr(executor, "compensate", None)):
            raise Phase6Error("executor does not support compensation")
        compensation = replace(
            plan,
            plan_id=_new_id("plan-compensation"),
            operation=f"compensate:{plan.operation}",
            exact_parameters={
                **plan.exact_parameters,
                "original_plan_id": plan.plan_id,
                "original_outcome_revision_id": outcome.outcome_revision_id,
            },
            side_effects=("compensation",),
            approval_policy="separate-exact-plan-approval",
            idempotency_key=_new_id("phase6-compensation-idem"),
            status="planned",
            plan_hash="",
        )
        compensation = replace(compensation, plan_hash=canonical_digest(compensation.canonical_payload()))
        self.store.save_plan(compensation)
        record = CompensationRecord(
            compensation_id=_new_id("compensation"),
            original_plan_id=plan.plan_id,
            original_outcome_revision_id=outcome.outcome_revision_id,
            compensation_plan_id=compensation.plan_id,
            status="proposed",
            created_at=_now(),
            completed_at=None,
            verification_ids=(),
            explanation="Compensation is a new action and requires separate approval.",
        )
        self.store.save_compensation(record)
        return compensation, record

    def execute_compensation(
        self,
        compensation_plan: ActionPlan,
        *,
        original_outcome: OutcomeRevision,
    ) -> Phase6ExecutionResult:
        """Execute an undo only after separate exact-plan approval."""

        if getattr(self.agency, "runtime_readiness", "READY") != "READY":
            raise Phase6Error(
                f"runtime is not ready for mutation or dispatch: {self.agency.runtime_readiness}"
            )
        approval = self.store.latest_approval(compensation_plan.plan_id)
        if approval is None or approval.status != "approved":
            raise Phase6Error("compensation requires separate exact-plan approval")
        if approval.plan_hash != compensation_plan.plan_hash:
            raise Phase6Error("compensation approval does not match its exact plan")
        executor = getattr(self.agency, "_executors", {}).get(compensation_plan.capability_id)
        if executor is None or not callable(getattr(executor, "compensate", None)):
            raise Phase6Error("executor does not support compensation")
        capability_check = self.agency.check_capability_available(compensation_plan.capability_id)
        if not capability_check.available:
            raise Phase6Error(capability_check.reason)
        security = getattr(self.agency, "security_service", None)
        if security is not None:
            principal = security.resolve_established_principal(compensation_plan.principal_id)
            permission = security.authorize(
                principal,
                "execute",
                f"capability:{compensation_plan.capability_id}",
                action_id=compensation_plan.plan_id,
                requires_approval=True,
                capability_enabled=True,
            )
            if not permission.allowed:
                raise Phase6Error(permission.reason)
        dispatch_id = _new_id("dispatch-compensation")
        command = ExecutionCommand(
            dispatch_id=dispatch_id,
            plan_id=compensation_plan.plan_id,
            plan_hash=compensation_plan.plan_hash,
            capability_id=compensation_plan.capability_id,
            capability_version=compensation_plan.capability_version,
            operation=compensation_plan.operation,
            target=compensation_plan.target,
            parameters=compensation_plan.exact_parameters,
            provider_account_id=compensation_plan.provider_account_id,
            tenant_id=compensation_plan.tenant_id,
            credential_scope_reference=compensation_plan.credential_scope_reference,
            target_precondition=compensation_plan.target_precondition,
            idempotency_key=compensation_plan.idempotency_key,
            deadline=None,
        )
        dispatch_id, attempt_id, _, dispatch_state = self.store.reserve_dispatch(
            plan=compensation_plan, command=command
        )
        if dispatch_state in {"timed_out_ambiguous", "ambiguous", "reconciling"}:
            raise Phase6Error("compensation outcome is unknown and requires reconciliation")
        if dispatch_state == "settled":
            return Phase6ExecutionResult(
                compensation_plan.plan_id, dispatch_id, attempt_id, "settled", "acknowledged",
                True, True, None, None, "Existing idempotent compensation dispatch was settled."
            )
        self.store.transition_attempt(attempt_id, "invoking", expected_state="dispatch_reserved")
        try:
            result = _redact_runtime_value(executor.compensate(command, original_outcome.to_dict()))
            self.store.transition_attempt(attempt_id, "response_received", expected_state="invoking")
            self.store.transition_attempt(attempt_id, "acknowledged", expected_state="response_received")
            self.store.transition_attempt(attempt_id, "settled", expected_state="acknowledged")
            return Phase6ExecutionResult(
                compensation_plan.plan_id,
                dispatch_id,
                attempt_id,
                "settled",
                "acknowledged",
                True,
                True,
                result,
                None,
                "Compensation was acknowledged; restoration still requires verification.",
            )
        except (TimeoutError, AmbiguousInvocation) as exc:
            self.store.transition_attempt(
                attempt_id,
                "timed_out_ambiguous",
                expected_state="invoking",
                error_class=type(exc).__name__,
                redacted_error=_redact_error(exc),
            )
            return Phase6ExecutionResult(
                compensation_plan.plan_id, dispatch_id, attempt_id, "timed_out_ambiguous", "unknown",
                True, False, None, type(exc).__name__, "Compensation outcome is unknown and requires reconciliation."
            )
        except Exception as exc:  # noqa: BLE001
            self.store.transition_attempt(
                attempt_id,
                "invocation_failed",
                expected_state="invoking",
                error_class=type(exc).__name__,
                redacted_error=_redact_error(exc),
            )
            return Phase6ExecutionResult(
                compensation_plan.plan_id, dispatch_id, attempt_id, "invocation_failed", "failed",
                False, False, None, type(exc).__name__, "Compensation failed and was not verified."
            )

    # ------------------------------------------------------------------
    # Stage 8: bounded, sequential workflows

    @staticmethod
    def _workflow_order(steps: tuple[WorkflowStep, ...]) -> tuple[str, ...]:
        by_id = {step.step_id: step for step in steps}
        if len(by_id) != len(steps):
            raise Phase6Error("workflow step ids must be unique")
        for step in steps:
            if step.step_id in step.dependencies:
                raise Phase6Error("workflow step cannot depend on itself")
            missing = set(step.dependencies) - set(by_id)
            if missing:
                raise Phase6Error(f"workflow has unknown dependencies: {sorted(missing)}")
        visiting: set[str] = set()
        visited: set[str] = set()
        order: list[str] = []

        def visit(step_id: str) -> None:
            if step_id in visiting:
                raise Phase6Error("workflow dependency cycle detected")
            if step_id in visited:
                return
            visiting.add(step_id)
            for dependency in by_id[step_id].dependencies:
                visit(dependency)
            visiting.remove(step_id)
            visited.add(step_id)
            order.append(step_id)

        for step in steps:
            visit(step.step_id)
        return tuple(order)

    @staticmethod
    def _workflow_risk(plans: list[ActionPlan]) -> str:
        ranks = {"R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4}
        return max((Phase6ActionService._risk_label(plan) for plan in plans), key=ranks.get)

    @staticmethod
    def _risk_label(plan: ActionPlan) -> str:
        raw = str(plan.risk_class).upper()
        return raw if raw in RISK_CLASSES else {"LOW": "R1", "MEDIUM": "R2", "HIGH": "R3", "CRITICAL": "R4"}[raw]

    def _workflow_digest(
        self,
        workflow_id: str,
        version: int,
        principal_id: str,
        conversation_id: str,
        steps: tuple[WorkflowStep, ...],
        aggregate_risk: str,
    ) -> str:
        return canonical_digest({
            "workflow_id": workflow_id,
            "version": version,
            "principal_id": principal_id,
            "conversation_id": conversation_id,
            "aggregate_risk": aggregate_risk,
            "steps": [step.to_dict() for step in steps],
        })

    def create_workflow(
        self,
        plans: list[ActionPlan] | tuple[ActionPlan, ...],
        *,
        dependencies: dict[str, list[str] | tuple[str, ...]] | None = None,
        workflow_id: str | None = None,
        max_steps: int = 32,
    ) -> ActionWorkflow:
        """Create a bounded workflow without widening any plan authority."""

        plan_list = list(plans)
        if not plan_list:
            raise Phase6Error("workflow must contain at least one step")
        if len(plan_list) > max_steps or max_steps <= 0 or max_steps > 128:
            raise Phase6Error("workflow exceeds its bounded step limit")
        principals = {plan.principal_id for plan in plan_list}
        conversations = {plan.conversation_id for plan in plan_list}
        if len(principals) != 1 or len(conversations) != 1:
            raise Phase6Error("workflow steps must share principal and conversation scope")
        dependencies = dependencies or {}
        step_ids = tuple(f"step-{index + 1}" for index in range(len(plan_list)))
        steps = tuple(
            WorkflowStep(
                step_id=step_id,
                plan_id=plan.plan_id,
                plan_hash=plan.plan_hash,
                dependencies=tuple(str(item) for item in dependencies.get(step_id, ())),
            )
            for step_id, plan in zip(step_ids, plan_list)
        )
        self._workflow_order(steps)
        workflow_id = workflow_id or _new_id("workflow")
        aggregate = self._workflow_risk(plan_list)
        now = _now()
        workflow = ActionWorkflow(
            workflow_id=workflow_id,
            version=1,
            principal_id=next(iter(principals)),
            conversation_id=next(iter(conversations)),
            steps=steps,
            aggregate_risk=aggregate,
            workflow_hash=self._workflow_digest(workflow_id, 1, next(iter(principals)), next(iter(conversations)), steps, aggregate),
            status="ready",
            max_steps=max_steps,
            created_at=now,
            updated_at=now,
            explanation="Bounded sequential workflow created; each step retains independent authority.",
        )
        self.store.save_workflow(workflow)
        return workflow

    def approve_workflow_step(self, workflow: ActionWorkflow, step_id: str, **kwargs: Any) -> Phase6Approval:
        step = next((item for item in workflow.steps if item.step_id == step_id), None)
        if step is None:
            raise Phase6Error(f"unknown workflow step: {step_id}")
        plan = self.store.get_plan_by_hash(step.plan_hash)
        if plan is None or plan.plan_id != step.plan_id:
            raise Phase6Error("workflow step plan is missing or has changed")
        return self.approve_plan(plan, **kwargs)

    def _save_workflow_state(
        self, workflow: ActionWorkflow, *, status: str, steps: tuple[WorkflowStep, ...], explanation: str
    ) -> ActionWorkflow:
        updated = replace(workflow, steps=steps, status=status, explanation=explanation, updated_at=_now())
        self.store.update_workflow(updated)
        return updated

    def run_workflow(
        self,
        workflow: ActionWorkflow,
        *,
        evidence_by_step: dict[str, list[dict[str, Any]]] | None = None,
    ) -> ActionWorkflow:
        """Run ready steps sequentially, stopping at approval or uncertainty."""

        current = self.store.get_workflow(workflow.workflow_id) or workflow
        if current.status in {"cancelled", "succeeded", "paused"}:
            return current
        evidence_by_step = evidence_by_step or {}
        by_id = {step.step_id: step for step in current.steps}
        order = self._workflow_order(current.steps)
        for step_id in order:
            step = by_id[step_id]
            if step.status == "succeeded":
                continue
            if any(by_id[dependency].status != "succeeded" for dependency in step.dependencies):
                blocked = replace(step, status="blocked", explanation="A dependency did not succeed.")
                by_id[step_id] = blocked
                current = self._save_workflow_state(current, status="blocked", steps=tuple(by_id.values()), explanation="Workflow is blocked by an unsuccessful dependency.")
                return current
            plan = self.store.get_plan_by_hash(step.plan_hash)
            if plan is None or plan.plan_id != step.plan_id:
                blocked = replace(step, status="invalidated", explanation="The exact step plan is unavailable or changed.")
                by_id[step_id] = blocked
                return self._save_workflow_state(current, status="invalidated", steps=tuple(by_id.values()), explanation="Workflow authority no longer matches its step plan.")
            decision = self.get_risk_decision(plan) or self.assess_risk(plan)
            approval = self.store.latest_approval(plan.plan_id)
            if decision.approval_required and (approval is None or approval.status != "approved"):
                by_id[step_id] = replace(step, status="awaiting_approval", explanation="This exact step requires its own approval.")
                return self._save_workflow_state(current, status="awaiting_approval", steps=tuple(by_id.values()), explanation=f"Waiting for exact approval of {step_id}; workflow approval cannot authorize it.")
            execution = self.execute_plan(plan)
            outcome = self.verify_execution(plan, execution, evidence=evidence_by_step.get(step_id, ()))
            step_status = "succeeded" if outcome.status == "succeeded" else outcome.status
            by_id[step_id] = replace(step, status=step_status, outcome_revision_id=outcome.outcome_revision_id, explanation=outcome.explanation)
            if outcome.status != "succeeded":
                for later_id in order[order.index(step_id) + 1:]:
                    if by_id[later_id].status == "pending":
                        by_id[later_id] = replace(by_id[later_id], status="blocked", explanation=f"Blocked by {step_id} outcome {outcome.status}.")
                return self._save_workflow_state(current, status=outcome.status, steps=tuple(by_id.values()), explanation=f"Workflow stopped at {step_id}: {outcome.explanation}")
        return self._save_workflow_state(current, status="succeeded", steps=tuple(by_id.values()), explanation="All workflow steps completed and were independently verified.")

    def pause_workflow(self, workflow: ActionWorkflow, *, reason: str = "Paused by user") -> ActionWorkflow:
        current = self.store.get_workflow(workflow.workflow_id) or workflow
        if current.status in {"succeeded", "cancelled"}:
            raise Phase6Error("workflow is terminal")
        return self._save_workflow_state(current, status="paused", steps=current.steps, explanation=reason)

    def resume_workflow(self, workflow: ActionWorkflow) -> ActionWorkflow:
        current = self.store.get_workflow(workflow.workflow_id) or workflow
        if current.status not in {"paused", "awaiting_approval", "blocked", "unknown", "failed", "partially_succeeded", "ready"}:
            raise Phase6Error(f"workflow cannot resume from {current.status}")
        return self._save_workflow_state(current, status="ready", steps=current.steps, explanation="Workflow resumed from persisted step state.")

    def cancel_workflow(self, workflow: ActionWorkflow, *, reason: str = "Cancelled by user") -> ActionWorkflow:
        current = self.store.get_workflow(workflow.workflow_id) or workflow
        if current.status == "succeeded":
            raise Phase6Error("completed workflow cannot be cancelled")
        return self._save_workflow_state(current, status="cancelled", steps=current.steps, explanation=reason)

    def revise_workflow(
        self,
        workflow: ActionWorkflow,
        plans: list[ActionPlan] | tuple[ActionPlan, ...],
        *,
        dependencies: dict[str, list[str] | tuple[str, ...]] | None = None,
    ) -> ActionWorkflow:
        current = self.store.get_workflow(workflow.workflow_id) or workflow
        if len(plans) > current.max_steps or not plans:
            raise Phase6Error("workflow revision exceeds its bounded step limit")
        steps = tuple(
            WorkflowStep(
                step_id=f"step-{index + 1}",
                plan_id=plan.plan_id,
                plan_hash=plan.plan_hash,
                dependencies=tuple(str(item) for item in (dependencies or {}).get(f"step-{index + 1}", ())),
            )
            for index, plan in enumerate(plans)
        )
        self._workflow_order(steps)
        principal = {plan.principal_id for plan in plans}
        conversation = {plan.conversation_id for plan in plans}
        if principal != {current.principal_id} or conversation != {current.conversation_id}:
            raise Phase6Error("workflow revision cannot change principal or conversation scope")
        version = current.version + 1
        aggregate = self._workflow_risk(list(plans))
        revised = replace(
            current,
            version=version,
            steps=steps,
            aggregate_risk=aggregate,
            workflow_hash=self._workflow_digest(current.workflow_id, version, current.principal_id, current.conversation_id, steps, aggregate),
            status="ready",
            explanation="Workflow revised; changed steps require their own current approvals.",
            updated_at=_now(),
        )
        self.store.update_workflow(revised)
        self.store.state.execute(
            "INSERT INTO phase6_workflow_revisions VALUES (?, ?, ?, ?, ?, ?)",
            (_new_id("workflow-revision"), revised.workflow_id, revised.version, revised.workflow_hash,
             json.dumps(revised.to_dict(), ensure_ascii=False), revised.updated_at),
        )
        return revised

    def workflow_compensation_order(self, workflow: ActionWorkflow) -> tuple[str, ...]:
        """Return reverse dependency order for explicit, separately approved undo."""

        order = self._workflow_order(workflow.steps)
        return tuple(reversed(order))

    # ------------------------------------------------------------------
    # Stage 9: proposal-only proactive/autonomy controls

    def set_autonomy_policy(
        self,
        principal_id: str,
        *,
        conversation_id: str | None = None,
        level: str = "proposal_only",
        allowed_risks: tuple[str, ...] = ("R0", "R1"),
        max_proposals: int = 10,
        cooldown_seconds: int = 0,
        paused: bool = False,
    ) -> AutonomyPolicy:
        if level not in {"disabled", "proposal_only", "prepare_only"}:
            raise Phase6Error("invalid autonomy level")
        if not principal_id or max_proposals < 1 or max_proposals > 1000:
            raise Phase6Error("invalid autonomy budget")
        if cooldown_seconds < 0 or cooldown_seconds > 86400:
            raise Phase6Error("invalid autonomy cooldown")
        risks = tuple(str(item).upper() for item in allowed_risks)
        if any(item not in RISK_CLASSES for item in risks):
            raise Phase6Error("invalid autonomy risk class")
        policy = AutonomyPolicy(
            policy_id=_new_id("autonomy-policy"),
            principal_id=principal_id,
            conversation_id=conversation_id,
            level=level,
            allowed_risks=risks,
            max_proposals=max_proposals,
            cooldown_seconds=cooldown_seconds,
            paused=bool(paused),
            updated_at=_now(),
        )
        self.store.save_autonomy_policy(policy)
        return policy

    def pause_autonomy(self, principal_id: str, *, conversation_id: str | None = None) -> AutonomyPolicy:
        current = self.store.get_autonomy_policy(principal_id, conversation_id)
        if current is None:
            current = self.set_autonomy_policy(principal_id, conversation_id=conversation_id)
        return self.set_autonomy_policy(
            principal_id,
            conversation_id=conversation_id,
            level=current.level,
            allowed_risks=current.allowed_risks,
            max_proposals=current.max_proposals,
            cooldown_seconds=current.cooldown_seconds,
            paused=True,
        )

    def resume_autonomy(self, principal_id: str, *, conversation_id: str | None = None) -> AutonomyPolicy:
        current = self.store.get_autonomy_policy(principal_id, conversation_id)
        if current is None:
            return self.set_autonomy_policy(principal_id, conversation_id=conversation_id)
        return self.set_autonomy_policy(
            principal_id,
            conversation_id=conversation_id,
            level=current.level,
            allowed_risks=current.allowed_risks,
            max_proposals=current.max_proposals,
            cooldown_seconds=current.cooldown_seconds,
            paused=False,
        )

    def propose_action(
        self,
        plan: ActionPlan,
        *,
        trigger: str,
        context: dict[str, Any] | None = None,
    ) -> ActionProposal:
        """Create a proposal only; this method never approves or executes a plan."""

        context = _safe_json_value(context or {})
        if not isinstance(context, dict):
            raise Phase6Error("autonomy context must be an object")
        policy = self.store.get_autonomy_policy(plan.principal_id, plan.conversation_id)
        if policy is None:
            policy = AutonomyPolicy(
                policy_id="implicit-disabled",
                principal_id=plan.principal_id,
                conversation_id=plan.conversation_id,
                level="disabled",
                allowed_risks=(),
                max_proposals=0,
                cooldown_seconds=0,
                paused=True,
                updated_at=_now(),
            )
        decision = self.get_risk_decision(plan) or self.assess_risk(plan)
        reasons: list[str] = []
        if policy.level == "disabled":
            reasons.append("autonomy_disabled")
        if policy.paused:
            reasons.append("autonomy_paused")
        freshness = str(context.get("freshness", context.get("context_freshness", "unknown"))).casefold()
        if freshness in {"stale", "unknown", "expired"}:
            reasons.append("context_not_fresh")
        if bool(context.get("conflict", context.get("conflicting_evidence", False))):
            reasons.append("conflicting_context")
        for field_name in ("meeting_active", "sleep", "travel", "public", "sensitive"):
            if bool(context.get(field_name, False)):
                reasons.append(f"suppressed_{field_name}")
        if decision.risk_class not in policy.allowed_risks:
            reasons.append("risk_not_allowed_for_proactive_policy")
        existing = self.store.list_proposals(plan.principal_id, plan.conversation_id)
        if len([item for item in existing if item.status == "proposed"]) >= policy.max_proposals:
            reasons.append("proposal_budget_exhausted")
        if policy.cooldown_seconds and existing:
            try:
                last = datetime.fromisoformat(existing[-1].created_at)
                age = (datetime.now(timezone.utc) - last).total_seconds()
                if age < policy.cooldown_seconds:
                    reasons.append("proposal_cooldown")
            except ValueError:
                reasons.append("proposal_timestamp_invalid")
        status = "suppressed" if reasons else "proposed"
        explanation = (
            "Proposal created for user review; no approval or execution was performed."
            if status == "proposed"
            else "Proactive proposal suppressed: " + ", ".join(dict.fromkeys(reasons))
        )
        proposal = ActionProposal(
            proposal_id=_new_id("proposal"),
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            principal_id=plan.principal_id,
            conversation_id=plan.conversation_id,
            trigger=_text(trigger, "trigger"),
            status=status,
            risk_class=decision.risk_class,
            context_digest=canonical_digest(context),
            suppression_reasons=tuple(dict.fromkeys(reasons)),
            explanation=explanation,
            created_at=_now(),
        )
        self.store.save_proposal(proposal)
        return proposal

    def revoke_proposal(self, proposal: ActionProposal) -> ActionProposal:
        return self.store.update_proposal_status(proposal, "revoked")

    def inspect_proposal(self, proposal: ActionProposal) -> dict[str, Any]:
        return {
            "proposal": proposal.to_dict(),
            "authority": "proposal_only",
            "approval_created": False,
            "execution_started": False,
            "next_safe_option": "review the exact plan and separately approve it if intentional",
        }

    # ------------------------------------------------------------------
    # Stage 10: deterministic hardening and closure evidence

    def hardening_snapshot(self) -> dict[str, Any]:
        """Hash authoritative Phase 6 rows for audit/backup validation."""

        tables = (
            "phase6_action_requests", "phase6_normalized_actions", "phase6_action_plans",
            "phase6_risk_decisions", "phase6_approvals", "phase6_dispatches",
            "phase6_execution_attempts", "phase6_verifications", "phase6_outcome_revisions",
            "phase6_reconciliation_cases", "phase6_compensations", "phase6_retry_records",
            "phase6_workflows", "phase6_workflow_revisions", "phase6_autonomy_policies",
            "phase6_action_proposals",
        )
        payload: dict[str, Any] = {"tables": {}, "captured_at": _now()}
        for table in tables:
            rows = self.store.state.fetch_all(f"SELECT * FROM {table} ORDER BY rowid")
            payload["tables"][table] = {
                "rows": len(rows),
                "digest": canonical_digest([[str(value) for value in row] for row in rows]),
            }
        digest = canonical_digest(payload)
        snapshot_id = _new_id("integrity")
        self.store.save_integrity_snapshot(snapshot_id, digest, payload, payload["captured_at"])
        return {"snapshot_id": snapshot_id, "digest": digest, **payload}

    def verify_hardening_snapshot(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Compare a prior snapshot with current authoritative Phase 6 rows."""

        expected = snapshot.get("tables", {})
        mismatches: list[str] = []
        for table, record in expected.items():
            rows = self.store.state.fetch_all(f"SELECT * FROM {table} ORDER BY rowid")
            current = {
                "rows": len(rows),
                "digest": canonical_digest([[str(value) for value in row] for row in rows]),
            }
            if current != record:
                mismatches.append(table)
        return {
            "status": "verified" if not mismatches else "changed",
            "snapshot_id": snapshot.get("snapshot_id"),
            "mismatched_tables": mismatches,
        }

    def closure_matrix(self) -> dict[str, Any]:
        capabilities = []
        for capability in self.agency.capabilities.list_capabilities():
            binding = self.executor_registry.get(capability.capability_id)
            capabilities.append({
                "capability_id": capability.capability_id,
                "risk_floor": capability.risk_level,
                "requires_approval": capability.requires_approval,
                "health": capability.health_status,
                "executor_bound": binding is not None,
                "executor_health": binding.health_status if binding else "unbound",
            })
        tables = self.store.state.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'phase6_%' ORDER BY name"
        )
        return {
            "status": "ready_for_review",
            "required_phase6_tables_present": len(tables) >= 16,
            "capabilities": capabilities,
            "phase6_tables": [row[0] for row in tables],
            "proactive_execution": False,
            "note": "External live-provider and manual acceptance evidence must be recorded separately.",
        }

    def preview(self, plan: ActionPlan) -> dict[str, Any]:
        """Return an exact preview; this method cannot invoke an executor."""

        return {
            "plan_id": plan.plan_id,
            "plan_hash": plan.plan_hash,
            "status": plan.status,
            "dry_run": plan.dry_run,
            "would_execute": True,
            "executed": False,
            "capability_id": plan.capability_id,
            "operation": plan.operation,
            "target": plan.target,
            "parameters": plan.exact_parameters,
            "risk_class": plan.risk_class,
            "risk_factors": list(plan.risk_factors),
            "side_effects": list(plan.side_effects),
            "approval_policy": plan.approval_policy,
            "verification_strategy": plan.verification_strategy,
            "note": "Preview only. Approval and execution are later Phase 6 stages.",
        }

    def dry_run(self, plan: ActionPlan) -> dict[str, Any]:
        return self.preview(plan) | {"dry_run": True, "would_execute": True}

    @staticmethod
    def _default_preview(normalized: NormalizedAction, risk: str) -> str:
        return (
            f"Would invoke {normalized.capability_id}.{normalized.operation} "
            f"for the resolved target with {risk} risk; no external effect is performed."
        )

    @staticmethod
    def _validate_schema(schema: dict[str, Any], values: dict[str, Any]) -> None:
        """Validate the intentionally small descriptor schema used in Stages 1-2."""

        if not schema:
            return
        for name, expected in schema.items():
            if name not in values:
                raise Phase6Error(f"missing required parameter: {name}")
            if expected in {"string", "str"} and not isinstance(values[name], str):
                raise Phase6Error(f"parameter '{name}' must be a string")
            if expected in {"integer", "int"} and (not isinstance(values[name], int) or isinstance(values[name], bool)):
                raise Phase6Error(f"parameter '{name}' must be an integer")
            if expected in {"boolean", "bool"} and not isinstance(values[name], bool):
                raise Phase6Error(f"parameter '{name}' must be a boolean")
            if expected in {"object", "dict"} and not isinstance(values[name], dict):
                raise Phase6Error(f"parameter '{name}' must be an object")
