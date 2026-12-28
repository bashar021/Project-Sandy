from __future__ import annotations

import pytest

from src.sandy.agency.phase6 import (
    AmbiguousInvocation,
    PreEffectRejection,
    Phase6Error,
)


class RejectBeforeEffect:
    name = "reject-before-effect"

    def execute(self, command):
        raise PreEffectRejection("provider rejected before mutation")


class AmbiguousExecutor:
    name = "ambiguous-provider"

    def execute(self, command):
        raise AmbiguousInvocation("connection lost after provider accepted request")


def _plan(agency_service, *, capability_id="test.echo", principal="user-primary", message="hello", risk=None):
    operation = "timeout" if capability_id == "test.timeout" else "echo"
    envelope = agency_service.phase6.ingress(
        f"Run {capability_id}",
        principal_id=principal,
        authenticated_session_id="session-phase6",
        conversation_id="conversation-phase6",
    )
    request = agency_service.phase6.request(
        envelope,
        requested_operation=operation,
        raw_parameters={"message": message},
    )
    normalized = agency_service.phase6.normalize(
        request,
        capability_id=capability_id,
        operation=operation,
    )
    return agency_service.phase6.plan(
        normalized,
        idempotency_key=f"idem-{capability_id}-{message}",
        risk_class=risk,
        side_effects=["test-side-effect"] if risk else [],
        reversibility="reversible" if risk else "none",
    )


def test_stage3_risk_class_and_exact_approval(agency_service):
    plan = _plan(agency_service)
    decision = agency_service.phase6.assess_risk(plan)
    assert decision.risk_class == "R0"
    assert decision.approval_required is False
    assert decision.autonomy_allowed is True

    high = _plan(agency_service, capability_id="test.echo", message="high", risk="R3")
    high_decision = agency_service.phase6.assess_risk(high)
    assert high_decision.risk_class == "R3"
    assert high_decision.approval_required is True
    pending = agency_service.phase6.request_approval(high)
    assert pending.status == "pending"
    with pytest.raises(Phase6Error, match="approval assurance"):
        agency_service.phase6.approve_plan(
            high, approved_by="user", channel_assurance="A1"
        )
    approved = agency_service.phase6.approve_plan(
        high,
        approved_by="system",
        channel="interactive",
        channel_assurance="A3",
    )
    assert approved.status == "approved"
    assert approved.plan_hash == high.plan_hash
    assert approved.parameters_digest


def test_stage3_untrusted_and_cross_scope_approval_are_denied(agency_service):
    plan = _plan(agency_service, capability_id="test.echo", message="protected", risk="R3")
    with pytest.raises(Phase6Error, match="untrusted"):
        agency_service.phase6.approve_plan(
            plan,
            approved_by="system",
            channel="quoted",
            channel_assurance="A4",
        )
    with pytest.raises(Phase6Error, match="approval assurance"):
        agency_service.phase6.approve_plan(
            plan,
            approved_by="system",
            channel="interactive",
            channel_assurance="A2",
        )


def test_stage3_revocation_blocks_exact_execution(agency_service):
    plan = _plan(agency_service, capability_id="test.echo", message="revoke", risk="R3")
    agency_service.phase6.approve_plan(
        plan, approved_by="system", channel_assurance="A3"
    )
    revoked = agency_service.phase6.revoke_plan(plan, revoked_by="system")
    assert revoked.status == "revoked"
    with pytest.raises(Phase6Error, match="approval"):
        agency_service.phase6.execute_plan(plan)


def test_stage4_exact_approved_command_is_reserved_and_acknowledged(agency_service):
    plan = _plan(agency_service)
    result = agency_service.phase6.execute_plan(plan)
    assert result.attempt_state == "settled"
    assert result.outcome_status == "acknowledged"
    assert result.executed is True
    assert result.acknowledged is True
    assert result.result == {"echo": "hello"}
    assert "completion still requires verification" in result.message

    duplicate = agency_service.phase6.execute_plan(plan)
    assert duplicate.dispatch_id == result.dispatch_id
    assert duplicate.attempt_id == result.attempt_id


def test_stage4_cancellation_reserves_boundary(agency_service):
    plan = _plan(agency_service, message="cancel")
    dispatch_id = agency_service.phase6.cancel_plan(plan)
    assert dispatch_id
    with pytest.raises(Phase6Error, match="cancelled"):
        agency_service.phase6.execute_plan(plan)


def test_stage4_timeout_is_unknown_and_not_retried(agency_service):
    plan = _plan(agency_service, capability_id="test.timeout", message="timeout")
    result = agency_service.phase6.execute_plan(plan)
    assert result.attempt_state == "timed_out_ambiguous"
    assert result.outcome_status == "unknown"
    assert result.executed is True
    assert result.acknowledged is False
    with pytest.raises(Phase6Error, match="idempotency|unknown|dispatch"):
        # The second call reuses the same durable ambiguous dispatch and may
        # not invoke the executor again.
        agency_service.phase6.execute_plan(plan)


def test_stage4_pre_effect_rejection_is_failed_and_not_success(agency_service):
    agency_service.capabilities.create_capability(
        "test.phase6.reject",
        "Reject",
        category="test",
        risk_level="low",
        enabled=True,
        requires_approval=False,
        input_schema={"message": "string"},
        supported_operations=["echo"],
        provider="phase6-test",
        health_status="available",
    )
    agency_service.phase6.executor_registry.register(
        "test.phase6.reject", RejectBeforeEffect()
    )
    plan = _plan(
        agency_service,
        capability_id="test.phase6.reject",
        message="reject",
        principal="system-primary",
    )
    result = agency_service.phase6.execute_plan(plan)
    assert result.attempt_state == "provider_rejected"
    assert result.outcome_status == "failed"
    assert result.executed is False


def test_stage4_ambiguous_provider_failure_never_claims_success(agency_service):
    agency_service.capabilities.create_capability(
        "test.phase6.ambiguous",
        "Ambiguous",
        category="test",
        risk_level="low",
        enabled=True,
        requires_approval=False,
        input_schema={"message": "string"},
        supported_operations=["echo"],
        provider="phase6-test",
        health_status="available",
    )
    agency_service.phase6.executor_registry.register(
        "test.phase6.ambiguous", AmbiguousExecutor()
    )
    plan = _plan(
        agency_service,
        capability_id="test.phase6.ambiguous",
        message="ambiguous",
        principal="system-primary",
    )
    result = agency_service.phase6.execute_plan(plan)
    assert result.outcome_status == "unknown"
    assert result.acknowledged is False
    assert "unknown" in result.message
