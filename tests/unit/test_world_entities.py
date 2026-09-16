from __future__ import annotations

import pytest

from src.sandy.cognition.context import WorldModelError, WorldStore


ENTITY_CASES = [
    ("person", "Bashar"),
    ("project", "Project Sandy"),
    ("task", "Implement Context"),
    ("goal", "Complete Phase 1"),
    ("preference", "Prefers incremental implementation"),
    ("event", "Conversation Layer completed"),
    ("place", "Home Office"),
    ("organization", "Personal Lab"),
]


@pytest.mark.parametrize(("entity_type", "name"), ENTITY_CASES)
def test_create_each_entity_type(world_store: WorldStore, entity_type: str, name: str):
    entity = world_store.create_entity(entity_type, name, entity_id=f"entity-{entity_type}")
    assert entity.entity_type == entity_type
    assert entity.name == name
    assert entity.status == "active"
    assert entity.source == "explicit"
    assert entity.created_at
    assert entity.updated_at


def test_retrieve_entity_by_id(world_store: WorldStore):
    created = world_store.create_entity("person", "Bashar", entity_id="entity-person-1")
    loaded = world_store.get_entity("entity-person-1")
    assert loaded == created


def test_list_and_filter_entities(world_store: WorldStore):
    world_store.create_entity("person", "A", entity_id="entity-a")
    world_store.create_entity("project", "B", entity_id="entity-b")
    world_store.create_entity("project", "C", entity_id="entity-c")

    all_entities = world_store.list_entities()
    assert len(all_entities) == 3

    projects = world_store.list_entities(entity_type="project")
    assert [item.entity_id for item in projects] == ["entity-b", "entity-c"]


def test_update_entity(world_store: WorldStore):
    entity = world_store.create_entity("task", "Draft", entity_id="entity-task-1")
    updated = world_store.update_entity(
        entity.entity_id,
        name="Implement Context & World Model",
        description="Phase 1 layer",
        status="active",
    )
    assert updated.name == "Implement Context & World Model"
    assert updated.description == "Phase 1 layer"
    assert updated.updated_at >= entity.updated_at


def test_delete_entity(world_store: WorldStore):
    world_store.create_entity("place", "Cafe", entity_id="entity-place-1")
    assert world_store.delete_entity("entity-place-1") is True
    assert world_store.get_entity("entity-place-1") is None


def test_duplicate_entity_id_rejected(world_store: WorldStore):
    world_store.create_entity("person", "One", entity_id="entity-dup")
    with pytest.raises(WorldModelError, match="already exists"):
        world_store.create_entity("person", "Two", entity_id="entity-dup")


def test_invalid_entity_type_rejected(world_store: WorldStore):
    with pytest.raises(WorldModelError, match="Invalid entity type"):
        world_store.create_entity("alien", "Zorg")


def test_empty_name_rejected(world_store: WorldStore):
    with pytest.raises(WorldModelError, match="non-empty"):
        world_store.create_entity("person", "   ")
