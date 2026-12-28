from __future__ import annotations

from pathlib import Path

import pytest

from src.sandy.agency.phase6 import (
    Phase6Error,
    PreEffectRejection,
    install_local_filesystem_adapters,
)


def _local_plan(agency_service, *, root: Path, operation: str, path: str, content: str = ""):
    install_local_filesystem_adapters(agency_service, root)
    # Registration is not authorization.  The test grants only the specific
    # capability under test through Sandy's real security service.
    agency_service.security_service.grant_permission(
        "system-primary", "user-primary", "execute",
        f"capability:filesystem.local.{operation}",
        source="stage7-test",
    )
    envelope = agency_service.phase6.ingress(
        f"local {operation}",
        principal_id="user-primary",
        authenticated_session_id="stage78-session",
        conversation_id="stage78-conversation",
    )
    request = agency_service.phase6.request(
        envelope,
        requested_operation=operation,
        raw_parameters={"path": path, **({"content": content} if operation == "create" else {})},
    )
    normalized = agency_service.phase6.normalize(
        request,
        capability_id=f"filesystem.local.{operation}",
        operation=operation,
    )
    return agency_service.phase6.plan(
        normalized,
        idempotency_key=f"stage78-{operation}-{path}",
        side_effects=["file-created"] if operation == "create" else [],
        reversibility="reversible" if operation == "create" else "read-only",
        postconditions=[f"file {operation} is available"],
    )


def _verified_evidence(postcondition: str, execution):
    return [{
        "postcondition": postcondition,
        "status": "satisfied",
        "source_authority": "AUTHORITATIVE",
        "observation_method": "READ_BACK",
        "provider_action_reference": execution.dispatch_id,
    }]


def test_stage7_real_local_provider_is_scoped_and_rejects_escape(agency_service, tmp_path: Path):
    (tmp_path / "note.txt").write_text("hello", encoding="utf-8")
    plan = _local_plan(agency_service, root=tmp_path, operation="read", path="note.txt")
    execution = agency_service.phase6.execute_plan(plan)
    assert execution.result["content"] == "hello"
    with pytest.raises(PreEffectRejection, match="escapes"):
        agency_service.phase6.executor_registry.get("filesystem.local.read")
        executor = agency_service._executors["filesystem.local.read"]
        executor.execute(execution_command(plan, path="../secret"))


def execution_command(plan, *, path: str, content: str | None = None):
    from src.sandy.agency.phase6 import ExecutionCommand

    params = {"path": path}
    if content is not None:
        params["content"] = content
    return ExecutionCommand(
        dispatch_id="test-dispatch",
        plan_id=plan.plan_id,
        plan_hash=plan.plan_hash,
        capability_id=plan.capability_id,
        capability_version=plan.capability_version,
        operation=plan.operation,
        target=plan.target,
        parameters=params,
        provider_account_id=plan.provider_account_id,
        tenant_id=plan.tenant_id,
        credential_scope_reference=plan.credential_scope_reference,
        target_precondition=plan.target_precondition,
        idempotency_key="test-idempotency",
        deadline=None,
    )


def test_stage7_create_requires_exact_approval_and_compensation_is_bound(agency_service, tmp_path: Path):
    plan = _local_plan(agency_service, root=tmp_path, operation="create", path="created.txt", content="safe")
    with pytest.raises(Phase6Error, match="approval"):
        agency_service.phase6.execute_plan(plan)
    agency_service.phase6.approve_plan(plan, approved_by="user-primary", channel_assurance="A2")
    execution = agency_service.phase6.execute_plan(plan)
    assert (tmp_path / "created.txt").read_text(encoding="utf-8") == "safe"
    outcome = agency_service.phase6.verify_execution(
        plan, execution, evidence=_verified_evidence("file create is available", execution)
    )
    compensation, _ = agency_service.phase6.prepare_compensation(plan, outcome=outcome)
    agency_service.phase6.approve_plan(compensation, approved_by="user-primary", channel_assurance="A2")
    restored = agency_service.phase6.execute_compensation(compensation, original_outcome=outcome)
    assert restored.acknowledged is True
    assert not (tmp_path / "created.txt").exists()


def test_stage7_create_never_overwrites_or_deletes_changed_content(agency_service, tmp_path: Path):
    existing = tmp_path / "existing.txt"
    existing.write_text("original", encoding="utf-8")
    plan = _local_plan(agency_service, root=tmp_path, operation="create", path="existing.txt", content="new")
    agency_service.phase6.approve_plan(plan, approved_by="user-primary", channel_assurance="A2")
    execution = agency_service.phase6.execute_plan(plan)
    assert execution.outcome_status == "failed"


def test_stage8_rejects_cycles_and_preserves_per_step_approval(agency_service, tmp_path: Path):
    first = _local_plan(agency_service, root=tmp_path, operation="create", path="one.txt", content="1")
    second = _local_plan(agency_service, root=tmp_path, operation="create", path="two.txt", content="2")
    with pytest.raises(Phase6Error, match="cycle"):
        agency_service.phase6.create_workflow(
            [first, second],
            dependencies={"step-1": ["step-2"], "step-2": ["step-1"]},
        )
    workflow = agency_service.phase6.create_workflow([first, second], dependencies={"step-2": ["step-1"]})
    waiting = agency_service.phase6.run_workflow(workflow)
    assert waiting.status == "awaiting_approval"
    assert waiting.steps[0].status == "awaiting_approval"
    agency_service.phase6.approve_workflow_step(waiting, "step-1", approved_by="user-primary", channel_assurance="A2")
    running = agency_service.phase6.run_workflow(waiting, evidence_by_step={
        "step-1": _verified_evidence("file create is available", type("E", (), {"dispatch_id": "step1"})()),
    })
    assert running.status == "awaiting_approval"
    assert running.steps[0].status == "succeeded"
    assert running.steps[1].status == "awaiting_approval"
    assert agency_service.phase6.store.latest_approval(second.plan_id) is None


def test_stage8_resume_skips_verified_steps_and_revision_changes_hash(agency_service, tmp_path: Path):
    first = _local_plan(agency_service, root=tmp_path, operation="create", path="one.txt", content="1")
    workflow = agency_service.phase6.create_workflow([first])
    agency_service.phase6.approve_workflow_step(workflow, "step-1", approved_by="user-primary", channel_assurance="A2")
    completed = agency_service.phase6.run_workflow(workflow, evidence_by_step={
        "step-1": _verified_evidence("file create is available", type("E", (), {"dispatch_id": "step1"})()),
    })
    assert completed.status == "succeeded"
    assert agency_service.phase6.run_workflow(completed).status == "succeeded"
    second = _local_plan(agency_service, root=tmp_path, operation="create", path="two.txt", content="2")
    revised = agency_service.phase6.revise_workflow(completed, [second])
    assert revised.version == 2
    assert revised.workflow_hash != completed.workflow_hash
    assert len(agency_service.phase6.store.list_workflow_revisions(revised.workflow_id)) == 2


def test_stage8_pause_and_cancel_are_enforced_boundaries(agency_service, tmp_path: Path):
    plan = _local_plan(agency_service, root=tmp_path, operation="create", path="paused.txt", content="x")
    workflow = agency_service.phase6.create_workflow([plan])
    paused = agency_service.phase6.pause_workflow(workflow)
    assert agency_service.phase6.run_workflow(paused).status == "paused"
    resumed = agency_service.phase6.resume_workflow(paused)
    cancelled = agency_service.phase6.cancel_workflow(resumed)
    assert cancelled.status == "cancelled"
    assert agency_service.phase6.run_workflow(cancelled).status == "cancelled"
    assert not (tmp_path / "paused.txt").exists()


def test_stage9_proactive_context_creates_proposal_without_authority(agency_service):
    envelope = agency_service.phase6.ingress(
        "Prepare an informational echo", principal_id="user-primary",
        authenticated_session_id="stage9-session", conversation_id="stage9-conversation",
    )
    request = agency_service.phase6.request(
        envelope, requested_operation="echo", raw_parameters={"message": "hello"}
    )
    normalized = agency_service.phase6.normalize(request, capability_id="test.echo", operation="echo")
    plan = agency_service.phase6.plan(normalized, idempotency_key="stage9-proposal")
    agency_service.phase6.set_autonomy_policy(
        "user-primary", conversation_id="stage9-conversation", level="proposal_only",
        allowed_risks=("R0", "R1"), max_proposals=2,
    )
    proposal = agency_service.phase6.propose_action(
        plan, trigger="fresh_context", context={"freshness": "fresh"}
    )
    assert proposal.status == "proposed"
    assert agency_service.phase6.store.latest_approval(plan.plan_id) is None
    assert agency_service.phase6.store.find_dispatch(plan.idempotency_key) is None
    assert agency_service.phase6.inspect_proposal(proposal)["execution_started"] is False


def test_stage9_stale_conflicting_and_paused_context_is_suppressed(agency_service):
    envelope = agency_service.phase6.ingress(
        "Prepare an informational echo", principal_id="user-primary",
        authenticated_session_id="stage9-session", conversation_id="stage9-conversation",
    )
    request = agency_service.phase6.request(
        envelope, requested_operation="echo", raw_parameters={"message": "hello"}
    )
    normalized = agency_service.phase6.normalize(request, capability_id="test.echo", operation="echo")
    plan = agency_service.phase6.plan(normalized, idempotency_key="stage9-suppressed")
    agency_service.phase6.set_autonomy_policy(
        "user-primary", conversation_id="stage9-conversation", level="proposal_only",
        allowed_risks=("R0", "R1"), max_proposals=10,
    )
    proposal = agency_service.phase6.propose_action(
        plan, trigger="context", context={"freshness": "stale", "conflict": True, "meeting_active": True}
    )
    assert proposal.status == "suppressed"
    assert {"context_not_fresh", "conflicting_context", "suppressed_meeting_active"}.issubset(proposal.suppression_reasons)
    paused = agency_service.phase6.pause_autonomy("user-primary", conversation_id="stage9-conversation")
    assert paused.paused is True


def test_stage9_policy_budget_and_revocation_are_durable(agency_service):
    envelope = agency_service.phase6.ingress(
        "Prepare an informational echo", principal_id="user-primary",
        authenticated_session_id="stage9-session", conversation_id="stage9-budget",
    )
    request = agency_service.phase6.request(
        envelope, requested_operation="echo", raw_parameters={"message": "hello"}
    )
    normalized = agency_service.phase6.normalize(request, capability_id="test.echo", operation="echo")
    plan = agency_service.phase6.plan(normalized, idempotency_key="stage9-budget-key")
    agency_service.phase6.set_autonomy_policy(
        "user-primary", conversation_id="stage9-budget", level="proposal_only",
        allowed_risks=("R0", "R1"), max_proposals=1,
    )
    first = agency_service.phase6.propose_action(plan, trigger="budget", context={"freshness": "fresh"})
    second = agency_service.phase6.propose_action(plan, trigger="budget", context={"freshness": "fresh"})
    assert first.status == "proposed"
    assert second.status == "suppressed"
    assert "proposal_budget_exhausted" in second.suppression_reasons
    assert agency_service.phase6.revoke_proposal(first).status == "revoked"


def test_stage10_hardening_snapshot_and_closure_matrix_are_auditable(agency_service):
    snapshot = agency_service.phase6.hardening_snapshot()
    assert snapshot["digest"]
    assert snapshot["snapshot_id"].startswith("integrity-")
    assert agency_service.phase6.verify_hardening_snapshot(snapshot)["status"] == "verified"
    matrix = agency_service.phase6.closure_matrix()
    assert matrix["required_phase6_tables_present"] is True
    assert matrix["proactive_execution"] is False
    assert "phase6_action_plans" in matrix["phase6_tables"]


def test_stage10_workflow_compensation_order_is_reverse_dependency_order(agency_service, tmp_path: Path):
    first = _local_plan(agency_service, root=tmp_path, operation="create", path="first.txt", content="1")
    second = _local_plan(agency_service, root=tmp_path, operation="create", path="second.txt", content="2")
    workflow = agency_service.phase6.create_workflow([first, second], dependencies={"step-2": ["step-1"]})
    assert agency_service.phase6.workflow_compensation_order(workflow) == ("step-2", "step-1")
