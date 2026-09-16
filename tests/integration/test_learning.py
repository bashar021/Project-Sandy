from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.agency.actions import AgencyService, TEST_ECHO_CAPABILITY_ID
from src.sandy.agency.agents import AgentService
from src.sandy.cognition.context import ContextService
from src.sandy.cognition.learning import LearningError, LearningService
from src.sandy.self.personality import PersonalityService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_experience_and_signal_lifecycle(learning_service: LearningService):
    experience, signal = learning_service.record_correction(
        "That information is wrong."
    )
    assert experience.experience_type == "correction"
    assert signal.status == "observed"
    reviewed = learning_service.review_signal(signal.learning_signal_id)
    assert reviewed.status == "reviewed"
    accepted = learning_service.accept_signal(signal.learning_signal_id)
    assert accepted.status == "accepted"
    applied = learning_service.apply_signal(signal.learning_signal_id, target="memory")
    assert applied.status == "applied"
    assert applied.applied_reference is not None


def test_observed_does_not_auto_apply(learning_service: LearningService):
    experience = learning_service.record_experience(
        "action",
        "Something happened",
        source="action",
        success=True,
    )
    signal = learning_service.create_learning_signal(
        experience.experience_id,
        "positive_outcome",
        "Good result",
        apply_target="memory",
    )
    assert signal.status == "observed"
    with pytest.raises(LearningError, match="accepted"):
        learning_service.apply_signal(signal.learning_signal_id)


def test_rejected_cannot_apply(learning_service: LearningService):
    experience, signal = learning_service.record_correction("Fix this")
    learning_service.reject_signal(signal.learning_signal_id)
    with pytest.raises(LearningError, match="Rejected"):
        learning_service.apply_signal(signal.learning_signal_id)


def test_action_outcome_learning(learning_service: LearningService, agency_service: AgencyService):
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        parameters={"message": "learn"},
        intent_id="intent-learn",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-learn")
    outcome = agency_service.execute_action(action.action_id)
    experience, signal = learning_service.record_action_outcome_experience(
        action_id=action.action_id,
        capability_id=TEST_ECHO_CAPABILITY_ID,
        success=outcome.success,
        outcome=outcome.to_dict(),
    )
    assert experience.action_id == action.action_id
    assert signal.signal_type == "positive_outcome"


def test_prediction_and_decision_feedback(learning_service: LearningService):
    exp_p, sig_p = learning_service.record_prediction_feedback(
        "pred-1",
        "Prediction missed horizon",
        success=False,
        outcome={"expected": "week", "actual": "two weeks"},
    )
    assert sig_p.signal_type == "prediction_feedback"
    exp_d, sig_d = learning_service.record_decision_feedback(
        "decision-1",
        "Selected option underperformed",
        success=False,
    )
    assert exp_d.decision_id == "decision-1"
    assert sig_d.signal_type == "decision_feedback"


def test_learning_cannot_execute_or_mutate_permissions(
    learning_service: LearningService,
    agency_service: AgencyService,
    personality_service: PersonalityService,
):
    assert not hasattr(learning_service, "execute_action")
    assert not hasattr(learning_service, "enable_capability")
    before = agency_service.get_capability(TEST_ECHO_CAPABILITY_ID)
    personality_before = personality_service.get_personality()
    learning_service.record_correction("Be concise")
    after = agency_service.get_capability(TEST_ECHO_CAPABILITY_ID)
    personality_after = personality_service.get_personality()
    assert before.to_dict() == after.to_dict()
    assert personality_before.to_dict() == personality_after.to_dict()


def test_confidence_strength_validation(learning_service: LearningService):
    experience = learning_service.record_experience(
        "conversation", "note", source="conversation"
    )
    with pytest.raises(LearningError, match="confidence"):
        learning_service.create_learning_signal(
            experience.experience_id,
            "user_preference",
            "pref",
            confidence=1.5,
        )
    with pytest.raises(LearningError, match="strength"):
        learning_service.create_learning_signal(
            experience.experience_id,
            "user_preference",
            "pref",
            strength=-0.1,
        )


def test_context_integration(
    context_service: ContextService,
    agent_service: AgentService,
    learning_service: LearningService,
):
    agent_service.register_agent(
        "ctx-agent",
        "Ctx",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    agent_service.create_agent_task("ctx-agent", "Pending task", agent_task_id="task-ctx")
    learning_service.record_correction("Correction for context")
    snapshot = context_service.build_context_snapshot()
    assert any(item.agent_id == "ctx-agent" for item in snapshot.active_agents)
    assert snapshot.recent_experiences
    assert snapshot.pending_learning_signals
    payload = snapshot.to_dict()
    assert "active_agents" in payload
    assert "recent_learning_signals" in payload


def test_no_autonomy_from_goals_plans_decisions(
    goals_service,
    planning_service,
    agent_service: AgentService,
    learning_service: LearningService,
    agency_service: AgencyService,
):
    goal = goals_service.create_goal("No auto", goal_id="goal-noauto")
    plan = planning_service.create_plan_from_goal(goal.goal_id, plan_id="plan-noauto")
    decision = planning_service.decisions.create_decision(
        "Choose?", decision_id="decision-noauto"
    )
    assert agent_service.list_agents() == []
    assert agent_service.store.list_tasks() == []
    assert learning_service.list_experiences() == []
    assert agency_service.store.list_actions() == []
    # Explicit linkage without execution.
    agent_service.register_agent(
        "plan-agent",
        "Plan Agent",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        "plan-agent",
        "Linked",
        goal_ids=[goal.goal_id],
        plan_id=plan.plan_id,
        decision_id=decision.decision_id,
        agent_task_id="task-linked",
    )
    assert task.status == "proposed"
    assert agency_service.store.list_outcomes(executed_only=True) == []


def test_full_flow_and_restart(tmp_path: Path):
    data_dir = tmp_path / "cml-data"
    data_dir.mkdir()
    process_one = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.start()
k.agency.capabilities.create_capability(
    "info.cml",
    "CML Cap",
    category="information",
    risk_level="low",
    enabled=True,
    requires_approval=False,
    version="1.1",
)
k.agency.register_executor("info.cml", k.agency._executors["test.echo"])
k.agents.register_agent(
    "cml-agent",
    "CML Agent",
    "worker",
    allowed_capability_ids=["info.cml", "test.echo"],
)
task = k.agents.create_agent_task(
    "cml-agent",
    "Echo via agent",
    input_data={{"capability_id": "test.echo", "parameters": {{"message": "cml"}}}},
    agent_task_id="task-cml",
)
result = k.agents.run_agent_task(task.agent_task_id)
assert result.success
exp, sig = k.learning.record_action_outcome_experience(
    action_id=result.action_ids[0],
    capability_id="test.echo",
    success=True,
    outcome={{"ok": True}},
    description="Agent action succeeded",
)
k.learning.accept_signal(sig.learning_signal_id)
k.learning.apply_signal(sig.learning_signal_id, target="memory")
print("PROCESS_ONE_OK")
"""
    process_two = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.start()
assert k.agency.get_capability("info.cml") is not None
assert k.agency.get_capability("info.cml").version == "1.1"
assert k.agents.get_agent("cml-agent") is not None
task = k.agents.store.get_task("task-cml")
assert task is not None and task.status == "succeeded"
assert k.agents.store.get_result("task-cml").success is True
assert k.learning.list_experiences()
assert any(s.status == "applied" for s in k.learning.list_learning_signals())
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
