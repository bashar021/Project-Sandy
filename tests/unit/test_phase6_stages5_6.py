from __future__ import annotations

import pytest

from src.sandy.agency.phase6 import (
    Phase6Error,
    PreEffectRejection,
)


class RejectExecutor:
    name = "reject-stage56"

    def execute(self, command):
        raise PreEffectRejection("rejected before effect")


class ReversibleExecutor:
    name = "reversible-stage56"

    def execute(self, command):
        return {"provider_id": "resource-1", "state": "changed"}

    def compensate(self, command, outcome):
        return {"provider_id": "resource-1", "state": "restored"}


def _plan(agency_service, *, capability_id="test.echo", operation="echo", message="hello", postconditions=(), risk=None, principal="user-primary"):
    envelope = agency_service.phase6.ingress(
        f"Run {capability_id}",
        principal_id=principal,
        authenticated_session_id="session-stage56",
        conversation_id="conversation-stage56",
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
        idempotency_key=f"stage56-{capability_id}-{message}",
        risk_class=risk,
        side_effects=["controlled-test-effect"] if risk else [],
        reversibility="reversible" if risk else "none",
        postconditions=list(postconditions),
    )


def test_stage5_authoritative_readback_promotes_verified_success(agency_service):
    plan = _plan(
        agency_service,
        postconditions=("echo result is available",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.verify_execution(
        plan,
        execution,
        evidence=[
            {
                "postcondition": "echo result is available",
                "status": "satisfied",
                "source_authority": "AUTHORITATIVE",
                "observation_method": "READ_BACK",
                "provider_action_reference": execution.dispatch_id,
                "evidence_references": ["readback-1"],
                "external_identifiers": ["resource-1"],
            }
        ],
    )
    assert outcome.status == "succeeded"
    assert "completed successfully" in agency_service.phase6.render_outcome(plan)
    assert len(agency_service.phase6.store.list_verifications(plan.plan_id)) == 1


def test_stage5_acknowledgement_alone_cannot_claim_success(agency_service):
    plan = _plan(
        agency_service,
        postconditions=("echo result is available",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.verify_execution(
        plan,
        execution,
        evidence=[
            {
                "postcondition": "echo result is available",
                "status": "satisfied",
                "source_authority": "PROVIDER_ASSERTED",
                "observation_method": "ACKNOWLEDGEMENT",
                "provider_action_reference": execution.dispatch_id,
            }
        ],
    )
    assert outcome.status == "unknown"
    assert "cannot claim" in agency_service.phase6.render_outcome(plan)


def test_stage5_stale_or_wrong_target_evidence_is_inconclusive(agency_service):
    plan = _plan(
        agency_service,
        postconditions=("resource is changed",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.verify_execution(
        plan,
        execution,
        evidence=[
            {
                "postcondition": "resource is changed",
                "status": "satisfied",
                "source_authority": "AUTHORITATIVE",
                "observation_method": "READ_BACK",
                "provider_action_reference": "old-action",
                "observation_ended_at": "2020-01-01T00:00:00Z",
                "freshness_deadline": "2019-01-01T00:00:00Z",
                "observed_target_revision": "wrong-revision",
            }
        ],
    )
    assert outcome.status == "unknown"
    record = agency_service.phase6.store.list_verifications(plan.plan_id)[0]
    assert record.meets_requirement is False
    assert record.status == "inconclusive"


def test_stage5_partial_result_is_preserved(agency_service):
    plan = _plan(
        agency_service,
        postconditions=("first result exists", "second result exists"),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.verify_execution(
        plan,
        execution,
        evidence=[
            {
                "postcondition": "first result exists",
                "status": "satisfied",
                "source_authority": "AUTHORITATIVE",
                "observation_method": "READ_BACK",
                "provider_action_reference": execution.dispatch_id,
            },
            {
                "postcondition": "second result exists",
                "status": "unsatisfied",
                "source_authority": "AUTHORITATIVE",
                "observation_method": "READ_BACK",
                "provider_action_reference": execution.dispatch_id,
            },
        ],
    )
    assert outcome.status == "partially_succeeded"


def test_stage6_timeout_reconciles_to_new_outcome_revision(agency_service):
    plan = _plan(
        agency_service,
        capability_id="test.timeout",
        operation="timeout",
        message="uncertain",
        postconditions=("provider effect exists",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    assert execution.outcome_status == "unknown"
    unknown = agency_service.phase6.verify_execution(plan, execution)
    assert unknown.status == "unknown"
    resolved = agency_service.phase6.reconcile(
        plan,
        attempt_id=execution.attempt_id,
        provider_state="applied",
        provider_reference="provider-request-1",
    )
    assert resolved.status == "succeeded"
    outcomes = agency_service.phase6.store.list_outcomes(plan.plan_id)
    assert [item.status for item in outcomes] == ["unknown", "succeeded"]
    assert outcomes[1].previous_revision_id == outcomes[0].outcome_revision_id


def test_stage6_unknown_reconciliation_remains_unknown_without_blind_retry(agency_service):
    plan = _plan(
        agency_service,
        capability_id="test.timeout",
        operation="timeout",
        message="still-unknown",
        postconditions=("provider effect exists",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.reconcile(
        plan,
        attempt_id=execution.attempt_id,
        provider_state="unknown",
    )
    assert outcome.status == "unknown"
    with pytest.raises(Phase6Error, match="unknown outcome|reconciliation"):
        agency_service.phase6.execute_plan(plan)


def test_stage6_retry_creates_new_plan_only_after_pre_effect_rejection(agency_service):
    agency_service.capabilities.create_capability(
        "test.stage56.reject",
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
    agency_service.phase6.executor_registry.register("test.stage56.reject", RejectExecutor())
    plan = _plan(
        agency_service,
        capability_id="test.stage56.reject",
        message="retryable",
        principal="system-primary",
    )
    execution = agency_service.phase6.execute_plan(plan)
    retry = agency_service.phase6.retry_plan(plan, attempt_id=execution.attempt_id)
    assert retry.plan_id != plan.plan_id
    assert retry.plan_hash != plan.plan_hash
    assert retry.idempotency_key != plan.idempotency_key
    with pytest.raises(Phase6Error, match="retry has already been created"):
        agency_service.phase6.retry_plan(plan, attempt_id=execution.attempt_id)


def test_stage6_compensation_is_separate_and_not_automatic(agency_service):
    agency_service.capabilities.create_capability(
        "test.stage56.reversible",
        "Reversible",
        category="test",
        risk_level="low",
        enabled=True,
        requires_approval=False,
        input_schema={"message": "string"},
        supported_operations=["echo"],
        provider="phase6-test",
        health_status="available",
    )
    agency_service.phase6.executor_registry.register("test.stage56.reversible", ReversibleExecutor())
    plan = _plan(
        agency_service,
        capability_id="test.stage56.reversible",
        message="change",
        principal="system-primary",
        postconditions=("resource is changed",),
    )
    execution = agency_service.phase6.execute_plan(plan)
    outcome = agency_service.phase6.verify_execution(
        plan,
        execution,
        evidence=[
            {
                "postcondition": "resource is changed",
                "status": "satisfied",
                "source_authority": "AUTHORITATIVE",
                "observation_method": "READ_BACK",
                "provider_action_reference": execution.dispatch_id,
            }
        ],
    )
    compensation, record = agency_service.phase6.prepare_compensation(plan, outcome=outcome)
    assert record.status == "proposed"
    assert compensation.plan_id != plan.plan_id
    assert compensation.approval_policy == "separate-exact-plan-approval"
    assert agency_service.phase6.latest_outcome(compensation) is None
    with pytest.raises(Phase6Error, match="separate exact-plan approval"):
        agency_service.phase6.execute_compensation(
            compensation, original_outcome=outcome
        )
    agency_service.phase6.approve_plan(
        compensation, approved_by="system", channel_assurance="A1"
    )
    undo = agency_service.phase6.execute_compensation(
        compensation, original_outcome=outcome
    )
    assert undo.outcome_status == "acknowledged"
    assert undo.result["state"] == "restored"
