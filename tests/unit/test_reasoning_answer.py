from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_answer_from_available_context(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-sandy"
    )
    context_service.set_situation(active_project_id=project.entity_id)
    snapshot = context_service.build_context_snapshot()

    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the user's current project?",
            context=snapshot,
            reasoning_id="reasoning-answer-1",
        )
    )

    assert result.status == "completed"
    assert "Project Sandy" in result.conclusion
    assert result.evidence
    assert all(item.source_type in {"current_situation", "world_entity"} for item in result.evidence)
    assert "chain_of_thought" not in result.to_dict()


def test_answer_needs_information_when_no_project(
    context_service: ContextService,
    reasoning_engine: ReasoningEngine,
):
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the user's current project?",
            context=snapshot,
        )
    )
    assert result.status == "needs_information"
    assert result.missing_information
    assert result.evidence == []
    assert "invent" not in result.conclusion.lower()


def test_answer_does_not_infer_unsupported_fields(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    project = world_store.create_entity(
        "project", "Project A", entity_id="entity-a", description=""
    )
    context_service.set_situation(active_project_id=project.entity_id)
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the user's current project?",
            context=snapshot,
        )
    )
    lowered = result.conclusion.lower()
    assert "project a" in lowered
    assert "deadline" not in lowered
    assert "budget" not in lowered
    assert "owner" not in lowered


def test_answer_assumptions_and_uncertainty_when_partial_context(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    project = world_store.create_entity(
        "project",
        "Project One",
        entity_id="entity-one",
    )
    context_service.set_situation(active_project_id=project.entity_id)
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the current task?",
            context=snapshot,
        )
    )
    assert result.status == "needs_information"
    assert result.uncertainties
    assert result.missing_information
    assert result.evidence == []
