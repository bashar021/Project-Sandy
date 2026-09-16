from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import WorldStore


def test_end_to_end_world_model_and_snapshot(
    context_service: ContextService,
    world_store: WorldStore,
):
    person = world_store.create_entity(
        "person", "Bashar", entity_id="entity-bashar"
    )
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-sandy"
    )
    goal = world_store.create_entity(
        "goal", "Complete Phase 1", entity_id="entity-goal"
    )
    task = world_store.create_entity(
        "task",
        "Implement Context & World Model",
        entity_id="entity-task",
    )
    preference = world_store.create_entity(
        "preference",
        "Prefers incremental implementation",
        entity_id="entity-pref",
    )
    event = world_store.create_entity(
        "event",
        "Conversation Layer completed",
        entity_id="entity-event",
        observed_at="2026-09-15T18:00:00+00:00",
    )

    world_store.create_relationship(person.entity_id, "owns", project.entity_id)
    world_store.create_relationship(project.entity_id, "supports", goal.entity_id)
    world_store.create_relationship(project.entity_id, "contains", task.entity_id)
    world_store.create_relationship(
        person.entity_id, "has_preference", preference.entity_id
    )

    context_service.set_situation(
        current_focus="Context & World Model",
        active_project_id=project.entity_id,
        active_task_id=task.entity_id,
        active_goal_id=goal.entity_id,
    )

    snapshot = context_service.build_context_snapshot()
    situation = snapshot.current_situation

    assert snapshot.relevant_people[0].name == "Bashar"
    assert snapshot.active_projects[0].name == "Project Sandy"
    assert snapshot.active_goals[0].name == "Complete Phase 1"
    assert snapshot.active_tasks[0].name == "Implement Context & World Model"
    assert snapshot.relevant_preferences[0].name == (
        "Prefers incremental implementation"
    )
    assert snapshot.recent_events[0].entity_id == event.entity_id
    assert situation.current_focus == "Context & World Model"
    assert situation.active_project is not None
    assert situation.active_project.entity_id == project.entity_id

    relationship_types = {
        (rel.source_entity_id, rel.relationship_type, rel.target_entity_id)
        for rel in snapshot.relationships
    }
    assert (person.entity_id, "owns", project.entity_id) in relationship_types
    assert (project.entity_id, "supports", goal.entity_id) in relationship_types
    assert (project.entity_id, "contains", task.entity_id) in relationship_types
    assert (
        person.entity_id,
        "has_preference",
        preference.entity_id,
    ) in relationship_types
