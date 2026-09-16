from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.self.goals import GoalsService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest


def test_reasoning_consumes_goal_priority_and_values(
    context_service: ContextService,
    goals_service: GoalsService,
    reasoning_engine: ReasoningEngine,
):
    goals_service.create_goal(
        "Finish Goals Layer",
        goal_id="goal-finish",
        priority=95,
        temporal_class="current",
    )
    goals_service.create_value(
        "reliability",
        importance=88,
        value_id="value-reliability",
    )
    snapshot = context_service.build_context_snapshot()
    assert snapshot.user_goals
    assert snapshot.important_values

    priority = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is most important right now?",
            context=snapshot,
        )
    )
    assert priority.status == "completed"
    assert "Finish Goals Layer" in priority.conclusion
    assert any(item.source_type == "goal" for item in priority.evidence)

    values = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What values are currently important?",
            context=snapshot,
        )
    )
    assert values.status == "completed"
    assert "reliability" in values.conclusion


def test_reasoning_does_not_invent_motivation(
    context_service: ContextService,
    goals_service: GoalsService,
    reasoning_engine: ReasoningEngine,
):
    goals_service.create_goal(
        "Build Sandy",
        goal_id="goal-build",
        temporal_class="current",
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="Why is this goal important?",
            context=snapshot,
            constraints={"goal_id": "goal-build"},
        )
    )
    assert result.status == "needs_information"
    assert "No motivation is currently recorded" in result.conclusion
    lowered = result.conclusion.lower()
    for banned in ("career", "money", "learning", "productivity"):
        assert banned not in lowered


def test_reasoning_uses_goal_conflicts(
    context_service: ContextService,
    goals_service: GoalsService,
    reasoning_engine: ReasoningEngine,
):
    a = goals_service.create_goal("A", goal_id="goal-a", temporal_class="current")
    b = goals_service.create_goal("B", goal_id="goal-b", temporal_class="current")
    goals_service.goals.create_goal_relationship(
        a.goal_id, "conflicts_with", b.goal_id
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Which goal should we pursue?",
            context=snapshot,
            constraints={"options": ["Pursue A", "Pursue B"]},
        )
    )
    assert result.status == "conflicted"
    assert result.contradictions
