from __future__ import annotations

import pytest

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import WorldModelError, WorldStore


def test_provenance_preserved(world_store: WorldStore):
    entity = world_store.create_entity(
        "goal",
        "Ship Phase 1",
        entity_id="entity-goal",
        source="knowledge",
    )
    assert entity.source == "knowledge"
    relationship_person = world_store.create_entity(
        "person", "Bashar", entity_id="entity-person"
    )
    relationship = world_store.create_relationship(
        relationship_person.entity_id,
        "has_goal",
        entity.entity_id,
        source="memory",
    )
    assert relationship.source == "memory"


def test_invalid_provenance_rejected(world_store: WorldStore):
    with pytest.raises(WorldModelError, match="Invalid provenance source"):
        world_store.create_entity("person", "X", source="telepathy")


def test_context_snapshot_retains_provenance(
    context_service: ContextService,
    world_store: WorldStore,
):
    world_store.create_entity(
        "preference",
        "Concise answers",
        entity_id="entity-pref",
        source="conversation",
    )
    snapshot = context_service.build_context_snapshot()
    assert snapshot.relevant_preferences[0].source == "conversation"
    assert snapshot.to_dict()["relevant_preferences"][0]["source"] == "conversation"
