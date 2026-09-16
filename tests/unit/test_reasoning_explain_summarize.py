from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_explain_from_context(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    project = world_store.create_entity("project", "Sandy", entity_id="entity-p")
    goal = world_store.create_entity("goal", "Finish Phase 1", entity_id="entity-g")
    world_store.create_relationship(project.entity_id, "supports", goal.entity_id)
    context_service.set_situation(
        active_project_id=project.entity_id,
        active_goal_id=goal.entity_id,
        current_focus="Reasoning layer",
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="explain",
            question="Explain the current work situation",
            context=snapshot,
            constraints={"subject": "current work situation"},
        )
    )
    assert result.status == "completed"
    assert "Sandy" in result.conclusion
    assert result.evidence
    assert "chain_of_thought" not in result.to_dict()
    explanation = reasoning_engine.explain_reasoning(result)
    assert "explanation" in explanation
    assert "chain_of_thought" not in explanation
    assert explanation["conclusion"] == result.conclusion


def test_summarize_preserves_facts_without_invention(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity("project", "Project Sandy", entity_id="entity-p")
    world_store.create_entity(
        "event",
        "Conversation complete",
        entity_id="entity-e",
        observed_at="2026-09-15T12:00:00+00:00",
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="summarize",
            question="Summarize current context",
            context=snapshot,
        )
    )
    assert result.status == "completed"
    assert "Project Sandy" in result.conclusion
    assert "Conversation complete" in result.conclusion
    assert "budget" not in result.conclusion.lower()
