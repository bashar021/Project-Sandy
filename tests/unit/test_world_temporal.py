from __future__ import annotations

import time

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import WorldStore


def test_timestamps_exist_and_update_changes_updated_at(world_store: WorldStore):
    entity = world_store.create_entity("event", "Kickoff", entity_id="entity-event-1")
    assert entity.created_at
    assert entity.updated_at
    time.sleep(0.01)
    updated = world_store.update_entity(entity.entity_id, description="Updated notes")
    assert updated.updated_at > entity.updated_at
    assert updated.created_at == entity.created_at


def test_deterministic_ordering(world_store: WorldStore):
    world_store.create_entity("person", "A", entity_id="entity-1")
    world_store.create_entity("person", "B", entity_id="entity-2")
    people = world_store.list_entities(entity_type="person")
    assert [item.entity_id for item in people] == ["entity-1", "entity-2"]


def test_recent_events_retrieval(context_service: ContextService, world_store: WorldStore):
    world_store.create_entity(
        "event",
        "E1",
        entity_id="entity-e1",
        observed_at="2026-01-01T00:00:00+00:00",
    )
    world_store.create_entity(
        "event",
        "E2",
        entity_id="entity-e2",
        observed_at="2026-02-01T00:00:00+00:00",
    )
    world_store.create_entity(
        "event",
        "E3",
        entity_id="entity-e3",
        observed_at="2026-03-01T00:00:00+00:00",
    )
    world_store.create_entity(
        "event",
        "E4",
        entity_id="entity-e4",
        observed_at="2026-04-01T00:00:00+00:00",
    )

    recent = context_service.get_recent_events(limit=3)
    assert [item.entity_id for item in recent] == [
        "entity-e2",
        "entity-e3",
        "entity-e4",
    ]
