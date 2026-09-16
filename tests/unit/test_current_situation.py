from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import WorldStore


def test_empty_situation_returns_cleanly(context_service: ContextService):
    situation = context_service.get_current_situation()
    assert situation.current_focus is None
    assert situation.active_project is None
    assert situation.active_task is None
    assert situation.active_goal is None
    assert situation.recent_activity is None
    assert situation.upcoming_event is None
    assert situation.current_location is None
    assert situation.notes is None


def test_active_entities_appear_in_current_situation(
    context_service: ContextService,
    world_store: WorldStore,
):
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-project"
    )
    task = world_store.create_entity(
        "task", "Implement Context", entity_id="entity-task"
    )
    goal = world_store.create_entity(
        "goal", "Complete Phase 1", entity_id="entity-goal"
    )
    event = world_store.create_entity(
        "event",
        "Conversation Layer completed",
        entity_id="entity-event",
        observed_at="2026-09-15T10:00:00+00:00",
    )

    situation = context_service.get_current_situation()
    assert situation.active_project == project
    assert situation.active_task == task
    assert situation.active_goal == goal
    assert situation.recent_activity == event


def test_no_fabricated_information_in_situation(context_service: ContextService):
    situation = context_service.get_current_situation()
    assert situation.active_project is None
    assert situation.active_task is None
    assert situation.active_goal is None


def test_explicit_situation_overrides(
    context_service: ContextService,
    world_store: WorldStore,
):
    world_store.create_entity("project", "A", entity_id="entity-a")
    world_store.create_entity("project", "B", entity_id="entity-b")
    context_service.set_situation(
        current_focus="Context & World Model",
        active_project_id="entity-a",
        notes="Working carefully",
    )
    situation = context_service.get_current_situation()
    assert situation.current_focus == "Context & World Model"
    assert situation.active_project is not None
    assert situation.active_project.entity_id == "entity-a"
    assert situation.notes == "Working carefully"
