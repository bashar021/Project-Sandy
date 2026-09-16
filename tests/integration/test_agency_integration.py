from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.agency.actions import AgencyError, AgencyService
from src.sandy.cognition.context import ContextService
from src.sandy.self.personality import PersonalityService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_no_hidden_autonomy(
    agency_service: AgencyService,
    goals_service,
    planning_service,
    context_service: ContextService,
):
    goal = goals_service.create_goal("Agency Goal", goal_id="goal-agency", priority=70)
    plan = planning_service.create_plan_from_goal(goal.goal_id, plan_id="plan-agency")
    planning_service.plans.update_plan(plan.plan_id, status="active")
    step = planning_service.plans.add_step(plan.plan_id, "Do thing", step_id="step-agency")
    decision = planning_service.decisions.create_decision(
        "Choose?", decision_id="decision-agency"
    )
    option = planning_service.decisions.add_option(decision.decision_id, "Do it")
    planning_service.select_option(
        decision.decision_id,
        option.option_id,
        rationale="ok",
        confidence=0.9,
    )

    intent = agency_service.create_intent(
        "Represent plan step",
        "echo",
        "test.echo",
        goal_ids=[goal.goal_id],
        plan_id=plan.plan_id,
        step_id=step.step_id,
        decision_id=decision.decision_id,
        reasoning_record_id="reasoning-ref-1",
        parameters={"message": "linked"},
        intent_id="intent-linked",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-linked")
    if action.approval_required:
        agency_service.approve_action(action.action_id)

    # Nothing auto-executed from goal/plan/decision/intent/action/approval.
    assert agency_service.store.list_outcomes(executed_only=True) == []
    snapshot = context_service.build_context_snapshot()
    assert all(
        not getattr(item, "executed", False) for item in snapshot.recent_action_outcomes
    )


def test_context_includes_agency_slice(
    agency_service: AgencyService,
    context_service: ContextService,
):
    agency_service.capabilities.create_capability(
        "comm.high",
        "High",
        category="communication",
        risk_level="high",
        enabled=True,
    )
    agency_service.register_executor(
        "comm.high", agency_service._executors["test.echo"]
    )
    intent = agency_service.create_intent(
        "Need approval",
        "notify",
        "comm.high",
        parameters={"message": "x"},
        intent_id="intent-ctx",
    )
    awaiting = agency_service.create_action(intent.intent_id, action_id="action-await")
    assert awaiting.status == "awaiting_approval"

    echo_intent = agency_service.create_intent(
        "Pending echo",
        "echo",
        "test.echo",
        parameters={"message": "p"},
        intent_id="intent-pending",
    )
    pending = agency_service.create_action(echo_intent.intent_id, action_id="action-pending")
    assert pending.status == "proposed"

    ok_intent = agency_service.create_intent(
        "Run",
        "echo",
        "test.echo",
        parameters={"message": "done"},
        intent_id="intent-done",
    )
    ok_action = agency_service.create_action(ok_intent.intent_id, action_id="action-done")
    agency_service.execute_action(ok_action.action_id)

    fail_intent = agency_service.create_intent(
        "Fail",
        "fail",
        "test.fail",
        parameters={"message": "nope"},
        intent_id="intent-fail-ctx",
    )
    fail_action = agency_service.create_action(
        fail_intent.intent_id, action_id="action-fail-ctx"
    )
    agency_service.execute_action(fail_action.action_id)

    snapshot = context_service.build_context_snapshot()
    assert any(item.action_id == "action-pending" for item in snapshot.pending_actions)
    assert any(
        item.action_id == "action-await" for item in snapshot.awaiting_approval_actions
    )
    assert any(
        item.action_id == "action-done" for item in snapshot.recent_action_outcomes
    )
    assert any(
        item.action_id == "action-fail-ctx" for item in snapshot.recent_action_failures
    )
    payload = snapshot.to_dict()
    assert "pending_actions" in payload
    assert "recent_action_failures" in payload


def test_personality_does_not_affect_authorization(
    agency_service: AgencyService,
    personality_service: PersonalityService,
):
    agency_service.capabilities.create_capability(
        "comm.pers",
        "Pers",
        category="communication",
        risk_level="high",
        enabled=True,
    )
    agency_service.register_executor(
        "comm.pers", agency_service._executors["test.echo"]
    )
    intent = agency_service.create_intent(
        "Auth check",
        "notify",
        "comm.pers",
        parameters={"message": "x"},
        intent_id="intent-pers",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-pers")
    before = agency_service.check_permission(action.action_id)
    personality_service.update_personality(
        warmth="warm", initiative="proactive", humor="moderate"
    )
    after = agency_service.check_permission(action.action_id)
    assert before.to_dict() == after.to_dict()
    assert before.allowed is False


def test_security_boundaries(agency_service: AgencyService):
    assert not hasattr(agency_service, "run_shell")
    assert not hasattr(agency_service, "exec_python")
    assert not hasattr(agency_service, "bypass_approval")
    with pytest.raises(AgencyError, match="Unknown capability"):
        agency_service.create_intent("Hack", "shell", "shell.exec")
    # Cannot fabricate approval by mutating status illegally.
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        "test.echo",
        parameters={"message": "x"},
        intent_id="intent-sec",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-sec")
    with pytest.raises(AgencyError, match="Illegal transition"):
        agency_service.store.update_action_status(action.action_id, "succeeded")


def test_explain_action(agency_service: AgencyService):
    intent = agency_service.create_intent(
        "Explain me",
        "echo",
        "test.echo",
        reason="demo",
        goal_ids=["goal-x"],
        parameters={"message": "hi"},
        intent_id="intent-explain",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-explain")
    agency_service.execute_action(action.action_id)
    explanation = agency_service.explain_action(action.action_id)
    assert explanation["why_proposed"]["goal_ids"] == ["goal-x"]
    assert explanation["execution_state"] == "succeeded"
    assert "chain_of_thought" not in explanation
    assert explanation["note"]


def test_bounded_retry(agency_service: AgencyService):
    intent = agency_service.create_intent(
        "Retry fail",
        "fail",
        "test.fail",
        parameters={"message": "retry"},
        intent_id="intent-retry",
    )
    action = agency_service.create_action(
        intent.intent_id, action_id="action-retry", max_attempts=2
    )
    first = agency_service.execute_action(action.action_id)
    assert first.success is False
    second = agency_service.execute_action(action.action_id)
    assert second.success is False
    assert second.attempt_number == 2
    with pytest.raises(AgencyError, match="Maximum attempts"):
        agency_service.execute_action(action.action_id)


def test_agency_restart_persistence(tmp_path: Path):
    data_dir = tmp_path / "agency-data"
    data_dir.mkdir()
    process_one = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}), max_action_attempts=2)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
kernel.agency.capabilities.create_capability(
    "info.note",
    "Note",
    category="information",
    risk_level="low",
    enabled=True,
    requires_approval=False,
)
kernel.agency.register_executor("info.note", kernel.agency._executors["test.echo"])
intent = kernel.agency.create_intent(
    "Persist note",
    "echo",
    "info.note",
    parameters={{"message": "persist"}},
    intent_id="intent-persist",
    goal_ids=["goal-persist"],
)
action = kernel.agency.create_action(
    intent.intent_id,
    action_id="action-persist",
    idempotency_key="idem-persist",
)
outcome = kernel.agency.execute_action(action.action_id)
assert outcome.success and outcome.executed
print("PROCESS_ONE_OK")
"""
    process_two = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
assert kernel.agency.capabilities.get_capability("info.note") is not None
action = kernel.agency.store.get_action("action-persist")
assert action is not None
assert action.status == "succeeded"
assert action.idempotency_key == "idem-persist"
outcome = kernel.agency.get_outcome("action-persist")
assert outcome is not None and outcome.success and outcome.executed
events = [e.event_type for e in kernel.agency.list_action_history("action-persist")]
assert "action_created" in events
assert "execution_succeeded" in events
intent = kernel.agency.store.get_intent("intent-persist")
assert intent is not None
assert intent.goal_ids == ("goal-persist",)
print("PROCESS_TWO_OK")
"""
    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
    first = subprocess.run(
        [sys.executable, "-c", process_one],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout
    second = subprocess.run(
        [sys.executable, "-c", process_two],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "PROCESS_TWO_OK" in second.stdout
