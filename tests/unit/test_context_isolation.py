from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.context import WorldStore


def test_two_projects_remain_isolated(
    context_service: ContextService,
    world_store: WorldStore,
):
    p1 = world_store.create_entity("project", "Project A", entity_id="entity-pa")
    p2 = world_store.create_entity("project", "Project B", entity_id="entity-pb")
    t1 = world_store.create_entity("task", "Task A", entity_id="entity-ta")
    t2 = world_store.create_entity("task", "Task B", entity_id="entity-tb")
    world_store.create_relationship(p1.entity_id, "contains", t1.entity_id)
    world_store.create_relationship(p2.entity_id, "contains", t2.entity_id)

    links_a = context_service.list_relationships(entity_id=p1.entity_id)
    assert len(links_a) == 1
    assert links_a[0].target_entity_id == t1.entity_id


def test_two_conversations_remain_isolated_in_snapshots(
    context_service: ContextService,
    conversation_service: ConversationService,
):
    a = conversation_service.create_conversation(conversation_id="iso-a")
    b = conversation_service.create_conversation(conversation_id="iso-b")
    conversation_service.send_message(a.conversation_id, "Project A talk")
    conversation_service.send_message(b.conversation_id, "Project B talk")

    snap_a = context_service.build_context_snapshot(conversation_id=a.conversation_id)
    snap_b = context_service.build_context_snapshot(conversation_id=b.conversation_id)

    assert all(
        "Project B talk" not in message.content
        for message in snap_a.recent_conversation
    )
    assert all(
        "Project A talk" not in message.content
        for message in snap_b.recent_conversation
    )


def test_relationship_queries_do_not_leak_unrelated_entities(
    world_store: WorldStore,
):
    a = world_store.create_entity("person", "A", entity_id="entity-a")
    b = world_store.create_entity("person", "B", entity_id="entity-b")
    c = world_store.create_entity("person", "C", entity_id="entity-c")
    world_store.create_relationship(a.entity_id, "knows", b.entity_id)
    world_store.create_relationship(b.entity_id, "knows", c.entity_id)

    links = world_store.list_relationships(entity_id=a.entity_id)
    involved = {
        link.source_entity_id for link in links
    } | {link.target_entity_id for link in links}
    assert c.entity_id not in involved
