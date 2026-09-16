from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_conflicting_current_projects_detected(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity(
        "project",
        "Project A",
        entity_id="entity-a",
        temporal_class="current",
    )
    world_store.create_entity(
        "project",
        "Project B",
        entity_id="entity-b",
        temporal_class="current",
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the user's current project?",
            context=snapshot,
        )
    )
    assert result.status == "conflicted"
    assert result.contradictions
    assert result.confidence <= 0.5


def test_conflicting_statuses_detected(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity(
        "person",
        "Alex",
        entity_id="entity-person-1",
        status="active",
    )
    world_store.create_entity(
        "person",
        "Alex",
        entity_id="entity-person-2",
        status="archived",
    )
    snapshot = context_service.build_context_snapshot()
    contradictions = reasoning_engine._detect_contradictions(snapshot, {})
    assert any("Alex" in item for item in contradictions)


def test_unrelated_facts_do_not_create_false_contradictions(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity("project", "Sandy", entity_id="entity-p")
    world_store.create_entity("task", "Build reasoning", entity_id="entity-t")
    snapshot = context_service.build_context_snapshot()
    contradictions = reasoning_engine._detect_contradictions(snapshot, {})
    assert contradictions == []


def test_completed_situation_project_is_conflict(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    project = world_store.create_entity(
        "project",
        "Old Project",
        entity_id="entity-old",
        status="active",
    )
    context_service.set_situation(active_project_id=project.entity_id)
    world_store.update_entity(project.entity_id, status="completed")
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the current project?",
            context=snapshot,
        )
    )
    assert result.status == "conflicted"
    assert any("completed" in item for item in result.contradictions)
