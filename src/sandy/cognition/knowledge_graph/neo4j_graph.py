"""Neo4j-backed personal graph used by the Mem0 memory release.

This module deliberately contains no SQLite graph fallback.  The small in-memory
store is only an injectable test double and is never selected by production
configuration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from src.sandy.cognition.memory.memory import Memory

USER_ENTITY_ID = "personal-entity-user"
_TOKEN = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def _normal(value: str) -> str:
    return " ".join(_TOKEN.findall(str(value or "").casefold()))


@dataclass(frozen=True)
class Neo4jEntity:
    entity_id: str
    entity_type: str
    name: str


@dataclass(frozen=True)
class Neo4jRelationship:
    relationship_id: str
    source_entity_id: str
    relationship_type: str
    target_entity_id: str


@dataclass(frozen=True)
class EntityResolution:
    status: str
    entity: Neo4jEntity | None
    candidates: tuple[Neo4jEntity, ...] = ()


@dataclass(frozen=True)
class GraphFact:
    entity_id: str
    content: str
    source: str
    confidence: float
    memory_id: str | None = None
    relationship_id: str | None = None


class Neo4jKnowledgeGraph:
    """Small provider-neutral graph boundary backed by Neo4j.

    ``driver`` is injectable for deterministic tests.  With no configured
    provider the object is an unavailable boundary, not a SQLite fallback.
    """

    def __init__(
        self,
        *,
        provider: str = "",
        url: str = "",
        username: str = "",
        password: str | None = None,
        database: str = "neo4j",
        driver: Any | None = None,
    ) -> None:
        self.provider = provider.strip().lower()
        self.url = url.strip()
        self.username = username.strip()
        self.password = password
        self.database = database.strip() or "neo4j"
        self._driver = driver
        self._test_entities: dict[str, Neo4jEntity] = {}
        self._test_relationships: dict[str, Neo4jRelationship] = {}
        self._test_aliases: dict[str, set[str]] = {}

    @property
    def available(self) -> bool:
        return self._driver is not None or bool(self.provider and self.url and self.username and self.password)

    def initialize(self) -> None:
        if self._driver is None and self.provider:
            if self.provider != "neo4j":
                raise RuntimeError("SANDY_MEM0_GRAPH_PROVIDER must be neo4j")
            if not all((self.url, self.username, self.password)):
                raise RuntimeError("Neo4j graph requires URL, username, and password")
            try:
                from neo4j import GraphDatabase
            except ImportError as exc:
                raise RuntimeError("neo4j driver is required for graph memory") from exc
            self._driver = GraphDatabase.driver(
                self.url, auth=(self.username, self.password)
            )
        if self._driver is not None:
            self._run(
                "CREATE CONSTRAINT sandy_entity_id IF NOT EXISTS "
                "FOR (e:SandyEntity) REQUIRE e.entity_id IS UNIQUE"
            )
            self._run(
                "CREATE INDEX sandy_entity_normalized IF NOT EXISTS "
                "FOR (e:SandyEntity) ON (e.entity_type, e.normalized)"
            )
            self._run(
                "MERGE (u:SandyEntity {entity_id:$id}) "
                "SET u.entity_type='person', u.name='User', "
                "u.normalized='user', u.status='active'",
                {"id": USER_ENTITY_ID},
            )

    def close(self) -> None:
        if self._driver is not None and hasattr(self._driver, "close"):
            self._driver.close()

    def _run(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        if self._driver is None:
            return []
        with self._driver.session(database=self.database) as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]

    def _entity(self, entity_type: str, name: str) -> Neo4jEntity:
        normalized = _normal(name)
        rows = self._run(
            "MATCH (e:SandyEntity) WHERE e.entity_type=$type AND e.normalized=$normalized "
            "RETURN e.entity_id AS entity_id, e.entity_type AS entity_type, e.name AS name "
            "ORDER BY e.entity_id",
            {"type": entity_type, "normalized": normalized},
        )
        if rows:
            row = rows[0]
            return Neo4jEntity(str(row["entity_id"]), str(row["entity_type"]), str(row["name"]))
        for entity in self._test_entities.values():
            if entity.entity_type == entity_type and _normal(entity.name) == normalized:
                return entity
        entity = Neo4jEntity(f"entity-{uuid4().hex}", entity_type, name.strip())
        if self._driver is None:
            self._test_entities[entity.entity_id] = entity
        else:
            self._run(
                "CREATE (e:SandyEntity {entity_id:$id, entity_type:$type, name:$name, "
                "normalized:$normalized, status:'active'})",
                {"id": entity.entity_id, "type": entity_type, "name": name.strip(), "normalized": normalized},
            )
        return entity

    def ensure_entity(self, entity_type: str, name: str, *, aliases: tuple[str, ...] = (), **_: Any) -> Neo4jEntity:
        entity = self._entity(entity_type, name)
        if self._driver is not None:
            for alias in aliases:
                self._run(
                    "MATCH (e:SandyEntity {entity_id:$id}) SET e.aliases=coalesce(e.aliases, []) + $alias",
                    {"id": entity.entity_id, "alias": _normal(alias)},
                )
        else:
            self._test_aliases.setdefault(entity.entity_id, set()).update(
                {_normal(entity.name), *(_normal(alias) for alias in aliases)}
            )
        return entity

    def resolve_entity(self, query: str, *, entity_type: str = "person") -> EntityResolution:
        normalized = _normal(query)
        rows = self._run(
            "MATCH (e:SandyEntity) WHERE e.entity_type=$type AND "
            "(e.normalized=$normalized OR $normalized IN coalesce(e.aliases, [])) "
            "RETURN e.entity_id AS entity_id, e.entity_type AS entity_type, e.name AS name "
            "ORDER BY e.entity_id",
            {"type": entity_type, "normalized": normalized},
        )
        candidates = tuple(Neo4jEntity(str(r["entity_id"]), str(r["entity_type"]), str(r["name"])) for r in rows)
        if not candidates and self._driver is None:
            candidates = tuple(
                e for e in self._test_entities.values()
                if e.entity_type == entity_type and normalized in self._test_aliases.get(e.entity_id, {_normal(e.name)})
            )
        if len(candidates) == 1:
            return EntityResolution("resolved", candidates[0], candidates)
        if len(candidates) > 1:
            return EntityResolution("ambiguous", None, candidates)
        return EntityResolution("missing", None)

    def add_relationship(self, source_entity_id: str, relationship_type: str, target_entity_id: str, *, memory_id: str | None = None, qualifier: str | None = None, **_: Any) -> Neo4jRelationship:
        relationship_id = f"relationship-{uuid4().hex}"
        rows = self._run(
            "MATCH (a:SandyEntity {entity_id:$source}), (b:SandyEntity {entity_id:$target}) "
            "MERGE (a)-[r:SANDY_REL {relationship_type:$type}]->(b) "
            "ON CREATE SET r.relationship_id=$relationship_id "
            "SET r.memory_id=$memory_id, r.qualifier=$qualifier "
            "RETURN coalesce(r.relationship_id, '') AS relationship_id",
            {"source": source_entity_id, "target": target_entity_id, "type": relationship_type, "memory_id": memory_id, "qualifier": qualifier, "relationship_id": relationship_id},
        )
        relationship_id = str(rows[0].get("relationship_id") or relationship_id) if rows else relationship_id
        relationship = Neo4jRelationship(relationship_id, source_entity_id, relationship_type, target_entity_id)
        if self._driver is None:
            self._test_relationships[relationship_id] = relationship
        return relationship

    def ingest_confirmed_memory(self, memory: Memory) -> list[GraphFact]:
        if memory.status != "active" or memory.source == "system":
            return []
        text = memory.content.strip()
        employment = re.match(
            r"(?i)^(?P<name>[A-Za-z][A-Za-z .'-]{1,100}?)\s+works\s+at\s+"
            r"(?P<organization>[^.!?]+)[.!?]?$",
            text,
        )
        if employment:
            person_name = employment.group("name").strip()
            person = self.ensure_entity(
                "person", person_name, aliases=(person_name.split()[0],)
            )
            organization = self.ensure_entity(
                "organization", employment.group("organization").strip()
            )
            rel = self.add_relationship(
                person.entity_id,
                "works_at",
                organization.entity_id,
                memory_id=memory.memory_id,
            )
            return [
                GraphFact(
                    person.entity_id,
                    f"{person.name} works at {organization.name}.",
                    "neo4j_graph",
                    1.0,
                    memory.memory_id,
                    rel.relationship_id,
                )
            ]
        historical = re.search(r"(?i)(?P<name>[A-Za-z][A-Za-z .'-]+?)\s+(?:also\s+)?worked\s+(?:with\s+me\s+)?on\s+(?P<project>Project\s+[A-Za-z0-9 .'-]+)", text)
        if historical:
            person = self.ensure_entity("person", historical.group("name").strip(), aliases=(historical.group("name").strip().split()[0],))
            project = self.ensure_entity("project", historical.group("project").strip())
            rel = self.add_relationship(person.entity_id, "worked_on", project.entity_id, memory_id=memory.memory_id)
            return [GraphFact(person.entity_id, f"{person.name} previously worked with you on {project.name}.", "neo4j_graph", 1.0, memory.memory_id, rel.relationship_id)]
        match = re.match(r"^(?P<name>[^.!?]+?)\s+is\s+(?P<fact>.+?)[.!?]?$", text, re.I)
        if not match:
            project = re.match(r"^my current project is (?P<name>[^.!?]+)", text, re.I)
            if project:
                entity = self.ensure_entity("project", project.group("name"))
                rel = self.add_relationship(USER_ENTITY_ID, "works_on", entity.entity_id, memory_id=memory.memory_id)
                return [GraphFact(entity.entity_id, f"You work on {entity.name}.", "neo4j_graph", 1.0, memory.memory_id, rel.relationship_id)]
            return []
        name, fact = match.group("name").strip(), match.group("fact")
        if not any(token in fact.casefold() for token in ("friend", "colleague", "roommate")):
            return []
        person = self.ensure_entity("person", name, aliases=(name.split()[0],))
        facts: list[GraphFact] = []
        for token, relation_type in (("friend", "friend_of"), ("colleague", "colleague_of"), ("roommate", "roommate_of")):
            if token in fact.casefold():
                rel = self.add_relationship(person.entity_id, relation_type, USER_ENTITY_ID, memory_id=memory.memory_id)
                facts.append(GraphFact(person.entity_id, f"{person.name} is your {relation_type.replace('_of', '')}.", "neo4j_graph", 1.0, memory.memory_id, rel.relationship_id))
        org = re.search(r"\bat\s+(?P<org>[A-Za-z][A-Za-z0-9 .'-]{1,80})", fact, re.I)
        if org:
            organization = self.ensure_entity("organization", org.group("org").strip(" ."))
            rel = self.add_relationship(person.entity_id, "works_at", organization.entity_id, memory_id=memory.memory_id)
            facts.append(GraphFact(person.entity_id, f"{person.name} works at {organization.name}.", "neo4j_graph", 1.0, memory.memory_id, rel.relationship_id))
        project = re.search(r"\b(?:on|working on)\s+(?P<project>Project\s+[A-Za-z0-9 .'-]{1,80})", fact, re.I)
        if project:
            project_entity = self.ensure_entity("project", project.group("project").strip(" ."))
            rel = self.add_relationship(person.entity_id, "works_on", project_entity.entity_id, memory_id=memory.memory_id)
            facts.append(GraphFact(person.entity_id, f"{person.name} works on {project_entity.name}.", "neo4j_graph", 1.0, memory.memory_id, rel.relationship_id))
        return facts

    def _relationships_for(self, entity_id: str) -> list[tuple[str, str, str]]:
        rows = self._run(
            "MATCH (a:SandyEntity {entity_id:$id})-[r:SANDY_REL]->(b:SandyEntity) "
            "RETURN r.relationship_type AS type, b.name AS name, b.entity_id AS entity_id",
            {"id": entity_id},
        )
        if rows:
            return [(str(r["type"]), str(r["name"]), str(r["entity_id"])) for r in rows]
        return [(r.relationship_type, self._test_entities.get(r.target_entity_id, Neo4jEntity('', '', r.target_entity_id)).name, r.target_entity_id) for r in self._test_relationships.values() if r.source_entity_id == entity_id]

    def describe_person(self, query: str) -> str | None:
        resolution = self.resolve_entity(query)
        if resolution.status == "ambiguous":
            return f"I found multiple people named {query}: {', '.join(e.name for e in resolution.candidates)}. Please clarify."
        if resolution.entity is None:
            return None
        labels: list[str] = []
        organization = None
        projects: list[str] = []
        for relation, name, target_id in self._relationships_for(resolution.entity.entity_id):
            if relation == "friend_of" and target_id == USER_ENTITY_ID: labels.append("your friend")
            elif relation == "colleague_of" and target_id == USER_ENTITY_ID: labels.append("your colleague")
            elif relation == "roommate_of" and target_id == USER_ENTITY_ID: labels.append("your roommate")
            elif relation == "works_at": organization = name
            elif relation in {"works_on", "worked_on"}: projects.append(name)
        if not labels and not organization and not projects: return None
        description = ", ".join(labels)
        if organization: description = f"{description} at {organization}" if description else f"works at {organization}"
        if projects: description = f"{description}, and works with you on {', '.join(sorted(set(projects)))}" if description else f"works with you on {', '.join(sorted(set(projects)))}"
        return f"Based on confirmed memory: {resolution.entity.name} is {description}."

    def answer_query(self, query: str) -> str | None:
        is_question = bool(re.match(r"(?i)^\s*(?:what|who|where|which|do\s+you\s+know|tell\s+me)", query))
        if is_question and "friend" in query.casefold() and ("name" in query.casefold() or "who" in query.casefold()):
            people = self.list_related_people("friend")
            if len(people) == 1: return f"Based on confirmed memory: {people[0].name} is your friend."
        work_match = re.search(
            r"(?i)^\s*where\s+does(?:\s+he|\s+she)?\s+"
            r"(?P<person>[A-Za-z][A-Za-z .'-]+?)\s+works?\s*[?.!]*$",
            query,
        )
        if work_match:
            return self.describe_person(work_match.group("person").strip())
        project_match = re.search(r"(?i)which colleague works on (?P<project>Project\s+[^?.!]+)", query)
        if project_match:
            project = _normal(project_match.group("project"))
            rows = self._run(
                "MATCH (p:SandyEntity {entity_type:'person'})-[r:SANDY_REL {relationship_type:'works_on'}]->(x:SandyEntity) "
                "WHERE x.normalized=$project RETURN p.name AS name ORDER BY p.name",
                {"project": project},
            )
            names = [str(r["name"]) for r in rows]
            if not names and self._driver is None:
                for rel in self._test_relationships.values():
                    target = self._test_entities.get(rel.target_entity_id)
                    source = self._test_entities.get(rel.source_entity_id)
                    if rel.relationship_type == "works_on" and target and source and _normal(target.name) == project:
                        names.append(source.name)
            if names:
                return "; ".join(sorted(set(names))) + f" works on {project_match.group('project').strip()}."
        return None

    def list_related_people(self, relationship_type: str) -> list[Neo4jEntity]:
        rel = {"friend": "friend_of", "colleague": "colleague_of"}.get(relationship_type, relationship_type)
        rows = self._run(
            "MATCH (p:SandyEntity)-[r:SANDY_REL {relationship_type:$type}]->(u:SandyEntity {entity_id:$user}) "
            "RETURN p.entity_id AS entity_id, p.entity_type AS entity_type, p.name AS name ORDER BY p.name",
            {"type": rel, "user": USER_ENTITY_ID},
        )
        if rows:
            return [Neo4jEntity(str(r["entity_id"]), str(r["entity_type"]), str(r["name"])) for r in rows]
        return sorted(
            [self._test_entities[r.source_entity_id] for r in self._test_relationships.values()
             if r.relationship_type == rel and r.target_entity_id == USER_ENTITY_ID
             and r.source_entity_id in self._test_entities],
            key=lambda item: item.name.casefold(),
        )

    def ground(self, query: str, *, limit: int = 5) -> tuple[GraphFact, ...]:
        facts: list[GraphFact] = []
        rows = self._run(
            "MATCH (p:SandyEntity {entity_type:'person'}) RETURN p.entity_id AS entity_id, p.name AS name ORDER BY p.name",
            {},
        )
        people = [Neo4jEntity(str(r["entity_id"]), "person", str(r["name"])) for r in rows]
        if not people and self._driver is None:
            people = list(self._test_entities.values())
        query_tokens = set(_TOKEN.findall(query.casefold()))
        for person in people:
            if person.entity_id == USER_ENTITY_ID:
                continue
            if query_tokens and not (query_tokens & set(_TOKEN.findall(person.name.casefold()))) and "friend" not in query.casefold():
                continue
            description = self.describe_person(person.name)
            if description: facts.append(GraphFact(person.entity_id, description, "neo4j_graph", 1.0))
        return tuple(facts[:limit])
