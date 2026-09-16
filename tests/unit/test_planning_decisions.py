from __future__ import annotations

import pytest

from src.sandy.cognition.planning import PlanningError, PlanningService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest


def test_decision_options_factors_evaluation_and_selection(
    planning_service: PlanningService,
    goals_service,
    context_service,
    reasoning_engine: ReasoningEngine,
):
    goal = goals_service.create_goal("Ship layer", goal_id="goal-ship", priority=80)
    value = goals_service.create_value("reliability", importance=90, value_id="value-rel")
    goals_service.attach_value(goal.goal_id, value.value_id)

    decision = planning_service.decisions.create_decision(
        "Which approach?",
        goal_ids=[goal.goal_id],
        constraints=["must remain offline-testable"],
        decision_id="decision-1",
    )
    option_a = planning_service.decisions.add_option(
        decision.decision_id, "Incremental", advantages=["low risk"]
    )
    option_b = planning_service.decisions.add_option(
        decision.decision_id, "Big rewrite", risks=["high risk"]
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_a.option_id, "risk", 2.0, 8.0, reason="safer"
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_a.option_id, "goal_alignment", 3.0, 9.0
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_b.option_id, "risk", 2.0, 2.0
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_b.option_id, "goal_alignment", 3.0, 4.0
    )

    evaluation = planning_service.evaluate_decision(decision.decision_id)
    assert evaluation["recommended_option_id"] == option_a.option_id
    assert evaluation["scores"][option_a.option_id] > evaluation["scores"][option_b.option_id]

    snapshot = context_service.build_context_snapshot()
    reasoning = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Which approach?",
            context=snapshot,
            constraints={
                "options": ["Incremental", "Big rewrite"],
                "prefer": "Incremental",
            },
            reasoning_id="reasoning-decision-1",
        )
    )
    selected = planning_service.select_option(
        decision.decision_id,
        option_a.option_id,
        rationale="Higher weighted score and reasoning preferred Incremental.",
        reasoning_record_id=reasoning.reasoning_id,
        confidence=0.8,
    )
    assert selected.status == "decided"
    assert selected.selected_option_id == option_a.option_id
    assert selected.reasoning_record_id == "reasoning-decision-1"
    explanation = planning_service.explain_decision(decision.decision_id)
    assert explanation["selected_option"] == option_a.option_id
    assert "chain_of_thought" not in explanation


def test_decision_uncertain_and_conflicted(planning_service: PlanningService):
    decision = planning_service.decisions.create_decision(
        "Tied choice?",
        decision_id="decision-tie",
    )
    a = planning_service.decisions.add_option(decision.decision_id, "A")
    b = planning_service.decisions.add_option(decision.decision_id, "B")
    planning_service.decisions.add_factor(
        decision.decision_id, a.option_id, "x", 1.0, 5.0
    )
    planning_service.decisions.add_factor(
        decision.decision_id, b.option_id, "x", 1.0, 5.0
    )
    evaluation = planning_service.evaluate_decision(decision.decision_id)
    assert evaluation["uncertain"] is True
    with pytest.raises(PlanningError, match="uncertain"):
        planning_service.select_option(
            decision.decision_id,
            a.option_id,
            rationale="forced",
        )

    conflicted = planning_service.decisions.create_decision(
        "Conflicted?",
        decision_id="decision-conflict",
        conflicted=True,
    )
    option = planning_service.decisions.add_option(conflicted.decision_id, "X")
    with pytest.raises(PlanningError, match="conflicted"):
        planning_service.select_option(
            conflicted.decision_id,
            option.option_id,
            rationale="no",
            confidence=0.9,
        )
