from __future__ import annotations

import pytest

from src.sandy.cognition.context import EntityNotFoundError, WorldModelError, WorldStore


def test_create_retrieve_and_list_relationship(world_store: WorldStore):
    person = world_store.create_entity("person", "Bashar", entity_id="entity-person")
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-project"
    )

    relationship = world_store.create_relationship(
        person.entity_id,
        "owns",
        project.entity_id,
        relationship_id="relationship-owns",
    )
    assert relationship.relationship_type == "owns"
    assert world_store.get_relationship("relationship-owns") == relationship

    listed = world_store.list_relationships(entity_id=person.entity_id)
    assert len(listed) == 1
    assert listed[0].target_entity_id == project.entity_id


def test_relationship_between_two_entities(world_store: WorldStore):
    a = world_store.create_entity("person", "A", entity_id="entity-a")
    b = world_store.create_entity("person", "B", entity_id="entity-b")
    world_store.create_relationship(a.entity_id, "knows", b.entity_id)
    links = world_store.list_relationships(entity_id=a.entity_id)
    assert links[0].source_entity_id == a.entity_id
    assert links[0].target_entity_id == b.entity_id


def test_missing_source_rejected(world_store: WorldStore):
    target = world_store.create_entity("project", "P", entity_id="entity-p")
    with pytest.raises(EntityNotFoundError):
        world_store.create_relationship("missing", "owns", target.entity_id)


def test_missing_target_rejected(world_store: WorldStore):
    source = world_store.create_entity("person", "P", entity_id="entity-p")
    with pytest.raises(EntityNotFoundError):
        world_store.create_relationship(source.entity_id, "owns", "missing")


def test_duplicate_relationship_rejected(world_store: WorldStore):
    a = world_store.create_entity("person", "A", entity_id="entity-a")
    b = world_store.create_entity("project", "B", entity_id="entity-b")
    world_store.create_relationship(a.entity_id, "owns", b.entity_id)
    with pytest.raises(WorldModelError, match="Duplicate relationship"):
        world_store.create_relationship(a.entity_id, "owns", b.entity_id)


def test_delete_entity_cascades_relationships(world_store: WorldStore):
    a = world_store.create_entity("person", "A", entity_id="entity-a")
    b = world_store.create_entity("project", "B", entity_id="entity-b")
    c = world_store.create_entity("goal", "C", entity_id="entity-c")
    world_store.create_relationship(
        a.entity_id, "owns", b.entity_id, relationship_id="rel-ab"
    )
    world_store.create_relationship(
        b.entity_id, "supports", c.entity_id, relationship_id="rel-bc"
    )

    world_store.delete_entity(b.entity_id)

    assert world_store.get_relationship("rel-ab") is None
    assert world_store.get_relationship("rel-bc") is None
    assert world_store.get_entity(a.entity_id) is not None
    assert world_store.get_entity(c.entity_id) is not None
    assert world_store.list_relationships(entity_id=a.entity_id) == []


def test_cross_entity_retrieval_remains_correct(world_store: WorldStore):
    p1 = world_store.create_entity("project", "One", entity_id="entity-p1")
    p2 = world_store.create_entity("project", "Two", entity_id="entity-p2")
    t1 = world_store.create_entity("task", "T1", entity_id="entity-t1")
    t2 = world_store.create_entity("task", "T2", entity_id="entity-t2")
    world_store.create_relationship(p1.entity_id, "contains", t1.entity_id)
    world_store.create_relationship(p2.entity_id, "contains", t2.entity_id)

    links_p1 = world_store.list_relationships(entity_id=p1.entity_id)
    assert len(links_p1) == 1
    assert links_p1[0].target_entity_id == t1.entity_id
    assert all(link.target_entity_id != t2.entity_id for link in links_p1)


def test_empty_relationship_type_rejected(world_store: WorldStore):
    a = world_store.create_entity("person", "A", entity_id="entity-a")
    b = world_store.create_entity("person", "B", entity_id="entity-b")
    with pytest.raises(WorldModelError, match="Relationship type"):
        world_store.create_relationship(a.entity_id, "  ", b.entity_id)
