from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.context import WorldStore


def test_snapshot_contains_identity_and_world(
    context_service: ContextService,
    world_store: WorldStore,
    conversation_service: ConversationService,
):
    conversation = conversation_service.create_conversation(
        conversation_id="conversation-snap"
    )
    conversation_service.send_message(conversation.conversation_id, "Hello context")

    world_store.create_entity("person", "Bashar", entity_id="entity-person")
    world_store.create_entity("project", "Sandy", entity_id="entity-project")
    world_store.create_entity("task", "Context layer", entity_id="entity-task")
    world_store.create_entity("goal", "Phase 1", entity_id="entity-goal")
    world_store.create_entity(
        "preference", "Incremental", entity_id="entity-pref"
    )
    world_store.create_entity(
        "event",
        "Conversation done",
        entity_id="entity-event",
        observed_at="2026-09-15T12:00:00+00:00",
    )
    world_store.create_entity("place", "Desk", entity_id="entity-place")
    world_store.create_entity("organization", "Lab", entity_id="entity-org")

    snapshot = context_service.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )

    assert snapshot.identity["identity_id"] == "sandy-primary"
    assert snapshot.conversation_id == conversation.conversation_id
    assert snapshot.current_conversation is not None
    assert len(snapshot.recent_conversation) >= 1
    assert [item.entity_id for item in snapshot.active_projects] == ["entity-project"]
    assert [item.entity_id for item in snapshot.active_tasks] == ["entity-task"]
    assert [item.entity_id for item in snapshot.active_goals] == ["entity-goal"]
    assert [item.entity_id for item in snapshot.relevant_people] == ["entity-person"]
    assert [item.entity_id for item in snapshot.relevant_preferences] == ["entity-pref"]
    assert [item.entity_id for item in snapshot.recent_events] == ["entity-event"]
    assert snapshot.current_situation.active_project is not None
    assert snapshot.created_at


def test_snapshot_is_serializable_and_deterministic(
    context_service: ContextService,
    world_store: WorldStore,
):
    world_store.create_entity("project", "Sandy", entity_id="entity-project")
    first = context_service.build_context_snapshot().to_dict()
    second = context_service.build_context_snapshot().to_dict()

    assert isinstance(first, dict)
    assert first["active_projects"][0]["entity_id"] == "entity-project"
    # created_at may differ by microseconds; compare durable payload.
    first.pop("created_at")
    second.pop("created_at")
    assert first == second


def test_snapshot_excludes_unrelated_conversation_data(
    context_service: ContextService,
    conversation_service: ConversationService,
):
    a = conversation_service.create_conversation(conversation_id="conversation-a")
    b = conversation_service.create_conversation(conversation_id="conversation-b")
    conversation_service.send_message(a.conversation_id, "A-specific message")
    conversation_service.send_message(b.conversation_id, "B-specific message")

    snapshot_a = context_service.build_context_snapshot(conversation_id=a.conversation_id)
    contents = [message.content for message in snapshot_a.recent_conversation]
    assert "A-specific message" in contents
    assert "B-specific message" not in contents
