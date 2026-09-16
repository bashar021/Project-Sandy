from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import WorldStore


def test_active_project_retrieval_excludes_completed(
    context_service: ContextService,
    world_store: WorldStore,
):
    world_store.create_entity(
        "project", "Active", entity_id="entity-active", status="active"
    )
    world_store.create_entity(
        "project", "Done", entity_id="entity-done", status="completed"
    )
    active = context_service.get_active_projects()
    assert [item.entity_id for item in active] == ["entity-active"]


def test_active_task_and_goal_retrieval(
    context_service: ContextService,
    world_store: WorldStore,
):
    world_store.create_entity("task", "Open", entity_id="entity-task-a", status="active")
    world_store.create_entity(
        "task", "Closed", entity_id="entity-task-c", status="completed"
    )
    world_store.create_entity("goal", "Open", entity_id="entity-goal-a", status="active")
    world_store.create_entity(
        "goal", "Archived", entity_id="entity-goal-z", status="archived"
    )

    assert [item.entity_id for item in context_service.get_active_tasks()] == [
        "entity-task-a"
    ]
    assert [item.entity_id for item in context_service.get_active_goals()] == [
        "entity-goal-a"
    ]


def test_archived_entities_handled(context_service: ContextService, world_store: WorldStore):
    world_store.create_entity(
        "preference", "Old", entity_id="entity-pref", status="archived"
    )
    assert context_service.get_preferences() == []
