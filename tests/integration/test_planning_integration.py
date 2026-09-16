from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from src.sandy.cognition.context import ContextService
from src.sandy.self.goals import GoalsService
from src.sandy.cognition.planning import PlanningService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_context_includes_planning_slice(
    context_service: ContextService,
    planning_service: PlanningService,
    goals_service: GoalsService,
):
    goal = goals_service.create_goal(
        "Planning Goal",
        goal_id="goal-plan",
        priority=85,
        temporal_class="current",
    )
    plan = planning_service.create_plan_from_goal(goal.goal_id, plan_id="plan-ctx")
    planning_service.plans.update_plan(plan.plan_id, status="active")
    planning_service.plans.add_step(plan.plan_id, "Ready step", step_id="step-ready")
    planning_service.decisions.create_decision("Open?", decision_id="decision-open")
    planning_service.predictions.create_prediction(
        "Plan success",
        "Plan likely succeeds if steps complete",
        "Plan completes",
        related_plan_id=plan.plan_id,
        prediction_id="prediction-ctx",
    )
    snapshot = context_service.build_context_snapshot()
    assert any(item.plan_id == "plan-ctx" for item in snapshot.active_plans)
    assert any(item.step_id == "step-ready" for item in snapshot.active_plan_steps)
    assert any(item.decision_id == "decision-open" for item in snapshot.open_decisions)
    assert any(
        item.prediction_id == "prediction-ctx" for item in snapshot.active_predictions
    )
    payload = snapshot.to_dict()
    assert "active_plans" in payload
    assert "planning_blockers" in payload


def test_no_autonomous_execution_or_invention(
    planning_service: PlanningService,
    conversation_service,
    context_service: ContextService,
):
    conversation = conversation_service.create_conversation(conversation_id="plan-chat")
    conversation_service.send_message(
        conversation.conversation_id,
        "Please finish Project A and call the vendor.",
    )
    snapshot = context_service.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    assert planning_service.plans.list_plans() == []
    assert snapshot.active_plans == []
    # Layer APIs are representational only; no side-effect helpers beyond state.
    assert hasattr(planning_service, "evaluate_plan")
    assert not hasattr(planning_service, "execute_plan")
    assert not hasattr(planning_service, "execute_step")


PROCESS_ONE = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
goal = kernel.goals.create_goal("Persist Planning", goal_id="goal-pp", priority=70)
plan = kernel.planning.create_plan_from_goal(goal.goal_id, plan_id="plan-pp")
kernel.planning.plans.update_plan(plan.plan_id, status="active")
a = kernel.planning.plans.add_step(plan.plan_id, "A", step_id="step-a")
b = kernel.planning.plans.add_step(plan.plan_id, "B", step_id="step-b")
kernel.planning.plans.add_dependency(b.step_id, a.step_id)
decision = kernel.planning.decisions.create_decision(
    "Choose A or B path?", decision_id="decision-pp", goal_ids=[goal.goal_id]
)
option = kernel.planning.decisions.add_option(decision.decision_id, "Path A")
kernel.planning.decisions.add_factor(
    decision.decision_id, option.option_id, "fit", 2.0, 8.0
)
kernel.planning.predictions.create_prediction(
    "Path A outcome",
    "Path A expected to finish sooner",
    "Earlier completion",
    related_plan_id=plan.plan_id,
    related_decision_id=decision.decision_id,
    prediction_id="prediction-pp",
    assumptions=["No new blockers"],
)
print("PROCESS_ONE_OK")
"""


PROCESS_TWO = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
plan = kernel.plan_store.get_plan("plan-pp")
assert plan is not None and plan.status == "active"
steps = kernel.plan_store.list_steps(plan.plan_id)
assert [step.step_id for step in steps] == ["step-a", "step-b"]
deps = kernel.plan_store.list_dependencies(plan.plan_id)
assert deps == [("step-b", "step-a")]
decision = kernel.decision_store.get_decision("decision-pp")
assert decision is not None
options = kernel.decision_store.list_options(decision.decision_id)
assert len(options) == 1
prediction = kernel.prediction_store.get_prediction("prediction-pp")
assert prediction is not None
assert prediction.assumptions == ("No new blockers",)
print("RESTART_PLANNING_OK")
"""


def test_planning_survives_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    first = subprocess.run(
        [sys.executable, "-c", PROCESS_ONE.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout

    second = subprocess.run(
        [sys.executable, "-c", PROCESS_TWO.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "RESTART_PLANNING_OK" in second.stdout
