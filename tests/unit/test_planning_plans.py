from __future__ import annotations

import pytest

from src.sandy.cognition.planning import PlanStore, PlanningError, PlanningService


def test_plan_create_validate_serialize(planning_service: PlanningService):
    plan = planning_service.plans.create_plan(
        "Phase 1 Plan",
        description="Complete foundation",
        priority=80,
        constraints=["time_limit"],
        assumptions=["User remains available"],
        plan_id="plan-1",
    )
    assert plan.status == "draft"
    assert plan.to_dict()["constraints"] == ["time_limit"]
    with pytest.raises(PlanningError, match="name"):
        planning_service.plans.create_plan("  ")
    with pytest.raises(PlanningError, match="priority"):
        planning_service.plans.create_plan("X", priority=120)


def test_steps_ordering_progress_and_ready(
    planning_service: PlanningService,
):
    plan = planning_service.plans.create_plan("Ordered", plan_id="plan-ord", status="active")
    a = planning_service.plans.add_step(plan.plan_id, "A", step_id="step-a")
    b = planning_service.plans.add_step(plan.plan_id, "B", step_id="step-b")
    c = planning_service.plans.add_step(plan.plan_id, "C", step_id="step-c")
    planning_service.plans.add_dependency(b.step_id, a.step_id)
    planning_service.plans.add_dependency(c.step_id, b.step_id)

    ready = planning_service.plans.ready_steps(plan.plan_id)
    assert [step.step_id for step in ready] == ["step-a"]
    assert planning_service.plans.progress(plan.plan_id) == 0.0

    planning_service.plans.update_step(a.step_id, status="completed")
    ready = planning_service.plans.ready_steps(plan.plan_id)
    assert [step.step_id for step in ready] == ["step-b"]
    assert abs(planning_service.plans.progress(plan.plan_id) - (1 / 3)) < 1e-9

    steps = planning_service.plans.list_steps(plan.plan_id)
    assert [step.sequence for step in steps] == [1, 2, 3]


def test_dependency_validation(planning_service: PlanningService):
    plan = planning_service.plans.create_plan("Deps", plan_id="plan-deps")
    a = planning_service.plans.add_step(plan.plan_id, "A", step_id="step-a")
    b = planning_service.plans.add_step(plan.plan_id, "B", step_id="step-b")
    c = planning_service.plans.add_step(plan.plan_id, "C", step_id="step-c")

    with pytest.raises(PlanningError, match="itself"):
        planning_service.plans.add_dependency(a.step_id, a.step_id)
    planning_service.plans.add_dependency(b.step_id, a.step_id)
    with pytest.raises(PlanningError, match="Duplicate"):
        planning_service.plans.add_dependency(b.step_id, a.step_id)
    planning_service.plans.add_dependency(c.step_id, b.step_id)
    with pytest.raises(PlanningError, match="Circular"):
        planning_service.plans.add_dependency(a.step_id, c.step_id)
    with pytest.raises(PlanningError, match="Unknown step"):
        planning_service.plans.add_dependency(a.step_id, "missing")


def test_plan_from_goal_and_evaluation(
    planning_service: PlanningService,
    goals_service,
):
    goal = goals_service.create_goal("Build Sandy", goal_id="goal-build", priority=90)
    plan = planning_service.create_plan_from_goal(goal.goal_id, plan_id="plan-goal")
    assert plan.goal_ids == ("goal-build",)
    planning_service.plans.update_plan(plan.plan_id, status="active")
    step = planning_service.plans.add_step(
        plan.plan_id,
        "Implement planning",
        constraints=["requires_information"],
        assumptions=["Spec is stable"],
    )
    evaluation = planning_service.evaluate_plan(plan.plan_id)
    assert evaluation["progress"] == 0.0
    assert any("requires_information" in item for item in evaluation["blockers"])
    explanation = planning_service.explain_plan(plan.plan_id)
    assert explanation["goal_references"] == ["goal-build"]
    assert explanation["assumptions"] == []
    assert step.assumptions == ("Spec is stable",)
