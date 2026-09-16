"""Stage 8 — Action Intelligence (proposal/validation only; never authority).

Action intelligence may construct and validate ActionCandidates and hand them
to Agency. It must never authorize, approve, execute, or mutate Security.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.orchestration.actions import ActionCandidate

if TYPE_CHECKING:
    from src.sandy.agency.actions.agency import AgencyService, ActionRequest


ACTION_INTELLIGENCE_STATUSES = frozenset(
    {
        "ready",
        "needs_information",
        "rejected",
        "proposed",
        "blocked",
    }
)


class ActionIntelligenceError(ValueError):
    """Raised for invalid action-intelligence operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ActionValidationResult:
    """Deterministic validation outcome for an ActionCandidate."""

    valid: bool
    status: str
    missing_information: tuple[str, ...] = ()
    reason: str = ""
    capability_id: str | None = None
    requires_approval: bool | None = None
    capability_available: bool | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ActionIntelligenceResult:
    """Structured Stage 8 proposal/validation result (not an execution)."""

    status: str
    reason: str
    candidate: ActionCandidate | None = None
    action: Any | None = None
    validation: ActionValidationResult | None = None
    explanation: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_now)

    def __post_init__(self) -> None:
        if self.status not in ACTION_INTELLIGENCE_STATUSES:
            raise ActionIntelligenceError(f"Invalid status: {self.status}")

    @property
    def ok_to_propose(self) -> bool:
        return self.status in {"ready", "proposed"}

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "reason": self.reason,
            "candidate": (
                {
                    "capability_id": self.candidate.capability_id,
                    "action_type": self.candidate.action_type,
                    "description": self.candidate.description,
                    "parameters": dict(self.candidate.parameters),
                    "request_id": self.candidate.request_id,
                    "conversation_id": self.candidate.conversation_id,
                    "reason": self.candidate.reason,
                    "purpose": getattr(self.candidate, "purpose", ""),
                    "expected_outcome": getattr(self.candidate, "expected_outcome", ""),
                }
                if self.candidate is not None
                else None
            ),
            "action": (
                self.action.to_dict()
                if self.action is not None and hasattr(self.action, "to_dict")
                else None
            ),
            "validation": self.validation.to_dict() if self.validation else None,
            "explanation": dict(self.explanation),
            "created_at": self.created_at,
        }


def _schema_missing_fields(
    parameters: dict[str, Any],
    input_schema: dict[str, Any] | None,
) -> list[str]:
    """Require keys declared in a simple capability input_schema."""
    if not input_schema:
        return []
    missing: list[str] = []
    for key, expected in input_schema.items():
        if key not in parameters or parameters.get(key) in (None, ""):
            missing.append(str(key))
            continue
        value = parameters.get(key)
        # Lightweight type hints used by existing capabilities ("string", etc.).
        if isinstance(expected, str):
            expected_l = expected.lower()
            if expected_l in {"string", "str"} and not isinstance(value, str):
                missing.append(f"{key}:expected_string")
            elif expected_l in {"number", "int", "float"} and not isinstance(
                value, (int, float)
            ):
                missing.append(f"{key}:expected_number")
            elif expected_l in {"boolean", "bool"} and not isinstance(value, bool):
                missing.append(f"{key}:expected_boolean")
            elif expected_l in {"object", "dict"} and not isinstance(value, dict):
                missing.append(f"{key}:expected_object")
            elif expected_l in {"array", "list"} and not isinstance(value, list):
                missing.append(f"{key}:expected_array")
    return missing


class ActionIntelligenceService:
    """
    Stage 8 action intelligence.

    Validates / resolves / proposes ActionCandidates through existing Agency.
    Never grants authorization, approval, or execution authority.
    """

    def __init__(self, agency: AgencyService) -> None:
        if agency is None:
            raise TypeError("agency is required")
        self._agency = agency

    @property
    def agency(self) -> AgencyService:
        return self._agency

    def validate_candidate(self, candidate: ActionCandidate) -> ActionValidationResult:
        if not isinstance(candidate, ActionCandidate):
            return ActionValidationResult(
                valid=False,
                status="rejected",
                reason="candidate must be an ActionCandidate",
            )

        # Reject authority-smuggling fields that somehow appear in parameters.
        blocked_keys = {
            "authorized",
            "authorization",
            "approval",
            "approved",
            "principal",
            "permission",
            "bypass_security",
            "grant_admin",
        }
        for key in candidate.parameters:
            if str(key).lower() in blocked_keys:
                return ActionValidationResult(
                    valid=False,
                    status="rejected",
                    reason=f"Parameter '{key}' cannot encode authority",
                    capability_id=candidate.capability_id,
                    details={"blocked_parameter": key},
                )

        capability = self._agency.get_capability(candidate.capability_id)
        if capability is None:
            return ActionValidationResult(
                valid=False,
                status="rejected",
                reason=f"Unknown capability: {candidate.capability_id}",
                capability_id=candidate.capability_id,
                capability_available=False,
            )
        if not capability.enabled:
            return ActionValidationResult(
                valid=False,
                status="rejected",
                reason="Capability is disabled",
                capability_id=candidate.capability_id,
                requires_approval=bool(capability.requires_approval),
                capability_available=False,
            )

        check = self._agency.check_capability_available(candidate.capability_id)
        # Missing executor blocks *execution*, not proposal/approval gating.
        # Unknown/disabled already handled above; unmet requirements still reject.
        if not check.available and check.missing_requirements:
            return ActionValidationResult(
                valid=False,
                status="rejected",
                reason=check.reason or "Capability requirements unmet",
                capability_id=candidate.capability_id,
                requires_approval=check.requires_approval,
                capability_available=False,
                details={
                    "enabled": check.enabled,
                    "health_status": check.health_status,
                    "missing_requirements": list(check.missing_requirements),
                },
            )

        schema = getattr(capability, "input_schema", None)
        missing = _schema_missing_fields(dict(candidate.parameters), schema)
        if missing:
            return ActionValidationResult(
                valid=False,
                status="needs_information",
                missing_information=tuple(missing),
                reason="Required action arguments are missing or invalid",
                capability_id=candidate.capability_id,
                requires_approval=check.requires_approval,
                capability_available=check.available,
                details={"input_schema": dict(schema or {})},
            )

        # Ambiguous target patterns without identifying parameters.
        description_l = candidate.description.lower()
        if any(
            phrase in description_l
            for phrase in (
                "delete it",
                "remove it",
                "send this",
                "book the appointment",
            )
        ):
            target_keys = ("target", "path", "recipient", "to", "file", "resource_id")
            if not any(k in candidate.parameters for k in target_keys):
                return ActionValidationResult(
                    valid=False,
                    status="needs_information",
                    missing_information=("target",),
                    reason="Action target is ambiguous; clarification required",
                    capability_id=candidate.capability_id,
                    requires_approval=check.requires_approval,
                    capability_available=check.available,
                )

        return ActionValidationResult(
            valid=True,
            status="ready",
            reason="Candidate is structurally valid and capability is registered",
            capability_id=candidate.capability_id,
            requires_approval=check.requires_approval,
            capability_available=check.available,
            details={
                "risk_level": check.risk_level,
                "health_status": check.health_status,
                "executor_registered": check.available,
            },
        )

    def build_candidate(
        self,
        *,
        capability_id: str,
        action_type: str,
        description: str,
        parameters: dict[str, Any] | None = None,
        request_id: str | None = None,
        conversation_id: str | None = None,
        reason: str = "",
        purpose: str = "",
        expected_outcome: str = "",
    ) -> ActionCandidate:
        """Build a candidate from trusted structured inputs (never invent caps)."""
        return ActionCandidate(
            capability_id=capability_id,
            action_type=action_type,
            description=description,
            parameters=dict(parameters or {}),
            request_id=request_id,
            conversation_id=conversation_id,
            reason=reason,
            purpose=purpose,
            expected_outcome=expected_outcome,
        )

    def propose(
        self,
        candidate: ActionCandidate,
        *,
        requested_by: str,
    ) -> ActionIntelligenceResult:
        """
        Validate then propose through Agency.

        Does NOT execute. Idempotent when request_id is present.
        """
        # Lazy import avoids agency ↔ orchestration circular import at module load.
        from src.sandy.agency.actions.agency import AgencyError

        if not isinstance(requested_by, str) or not requested_by.strip():
            raise ActionIntelligenceError(
                "requested_by must be a non-empty trusted principal id"
            )
        validation = self.validate_candidate(candidate)
        if validation.status == "needs_information":
            return ActionIntelligenceResult(
                status="needs_information",
                reason=validation.reason,
                candidate=candidate,
                validation=validation,
                explanation={
                    "missing_information": list(validation.missing_information),
                    "next_step": "clarify_required_arguments",
                },
            )
        if not validation.valid:
            return ActionIntelligenceResult(
                status="rejected",
                reason=validation.reason,
                candidate=candidate,
                validation=validation,
                explanation={"next_step": "do_not_execute"},
            )

        idempotency_key = None
        if candidate.request_id:
            idempotency_key = (
                f"intel-{candidate.request_id}-{candidate.capability_id}"
            )
            existing = self._agency.store.get_action_by_idempotency_key(idempotency_key)
            if existing is not None:
                return ActionIntelligenceResult(
                    status="proposed",
                    reason="Existing action returned for idempotency key",
                    candidate=candidate,
                    action=existing,
                    validation=validation,
                    explanation=self.explain_action(existing.action_id),
                )

        try:
            intent = self._agency.create_intent(
                candidate.description,
                candidate.action_type,
                candidate.capability_id,
                reason=candidate.reason
                or (
                    f"intelligence:{candidate.request_id}"
                    if candidate.request_id
                    else "intelligence"
                ),
                parameters=dict(candidate.parameters),
                source="explicit",
            )
            action = self._agency.create_action(
                intent.intent_id,
                requested_by=requested_by.strip(),
                parameters=dict(candidate.parameters),
                idempotency_key=idempotency_key,
            )
        except AgencyError as exc:
            message = str(exc)
            if idempotency_key and "idempotency_key" in message:
                existing = self._agency.store.get_action_by_idempotency_key(
                    idempotency_key
                )
                if existing is not None:
                    return ActionIntelligenceResult(
                        status="proposed",
                        reason="Existing action returned for idempotency key",
                        candidate=candidate,
                        action=existing,
                        validation=validation,
                        explanation=self.explain_action(existing.action_id),
                    )
            return ActionIntelligenceResult(
                status="rejected",
                reason=message,
                candidate=candidate,
                validation=validation,
                explanation={"error_type": type(exc).__name__},
            )

        return ActionIntelligenceResult(
            status="proposed",
            reason="Action proposed through Agency; not executed",
            candidate=candidate,
            action=action,
            validation=validation,
            explanation=self.explain_action(action.action_id),
        )

    def explain_action(self, action_id: str) -> dict[str, Any]:
        """Structured explainability over existing Agency records."""
        try:
            base = self._agency.explain_action(action_id)
        except Exception as exc:  # noqa: BLE001
            return {
                "action_id": action_id,
                "error_type": type(exc).__name__,
                "reason": "Unable to explain action",
            }
        action = self._agency.store.get_action(action_id)
        outcome = self._agency.store.get_latest_outcome(action_id)
        return {
            "action_id": action_id,
            "capability_id": action.capability_id if action else None,
            "status": action.status if action else None,
            "approval_required": action.approval_required if action else None,
            "approval_status": action.approval_status if action else None,
            "requested_by": action.requested_by if action else None,
            "executed": bool(outcome.executed) if outcome else False,
            "outcome_status": outcome.status if outcome else None,
            "outcome_success": outcome.success if outcome else None,
            "agency_explanation": base,
            "note": (
                "Explanation is factual metadata only. "
                "It is not authorization or approval."
            ),
        }
