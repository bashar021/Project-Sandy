from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_decide_with_clear_criteria(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity("goal", "Ship Reasoning", entity_id="entity-goal")
    context_service.set_situation(
        active_goal_id="entity-goal",
        current_focus="Reasoning Basic",
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Which option should we choose?",
            context=snapshot,
            constraints={
                "options": [
                    "Implement Reasoning Basic now",
                    "Ignore goals and go shopping",
                ],
                "prefer": "Implement Reasoning Basic now",
            },
        )
    )
    assert result.status == "completed"
    assert "Implement Reasoning Basic now" in result.conclusion
    assert result.decision_factors
    assert 0.0 <= result.confidence <= 1.0


def test_decide_needs_information_without_support(
    context_service: ContextService,
    reasoning_engine: ReasoningEngine,
):
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Which option?",
            context=snapshot,
            constraints={"options": ["Alpha", "Beta"]},
        )
    )
    assert result.status == "needs_information"
    assert result.missing_information


def test_identify_missing_information(
    context_service: ContextService,
    reasoning_engine: ReasoningEngine,
):
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="identify_missing_information",
            question="What is the current project and deadline?",
            context=snapshot,
            constraints={"required_fields": ["active_project", "deadline"]},
        )
    )
    assert result.status == "needs_information"
    assert "active_project" in result.missing_information or any(
        "project" in item for item in result.missing_information
    )
    assert "deadline" in result.missing_information
    assert result.decision_factors
