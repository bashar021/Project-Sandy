from __future__ import annotations

import pytest

from src.sandy.cognition.planning import PlanningError, PlanningService


def test_prediction_create_resolve_and_explain(planning_service: PlanningService):
    plan = planning_service.plans.create_plan("Predictive", plan_id="plan-pred", status="active")
    step = planning_service.plans.add_step(plan.plan_id, "Hard step", step_id="step-hard")
    decision = planning_service.decisions.create_decision(
        "Pick path", decision_id="decision-pred"
    )
    prediction = planning_service.predictions.create_prediction(
        subject="Hard step duration",
        description="Step 1 is likely the largest delay source",
        expected_outcome="Delay concentrated in hard step",
        prediction_type="risk",
        confidence=0.6,
        horizon="short_term",
        assumptions=["No unexpected blockers"],
        related_plan_id=plan.plan_id,
        related_step_id=step.step_id,
        related_decision_id=decision.decision_id,
        prediction_id="prediction-1",
    )
    assert prediction.status == "active"
    explanation = planning_service.explain_prediction(prediction.prediction_id)
    assert explanation["assumptions"] == ["No unexpected blockers"]
    assert explanation["actual_outcome"] is None

    resolved = planning_service.predictions.resolve_prediction(
        prediction.prediction_id,
        "confirmed",
        "Hard step did take longest",
    )
    assert resolved.status == "confirmed"
    assert resolved.actual_outcome == "Hard step did take longest"

    with pytest.raises(PlanningError, match="confidence"):
        planning_service.predictions.create_prediction(
            "x", "y", "z", confidence=1.5
        )
    with pytest.raises(PlanningError, match="horizon"):
        planning_service.predictions.create_prediction(
            "x", "y", "z", horizon="specific_date"
        )
