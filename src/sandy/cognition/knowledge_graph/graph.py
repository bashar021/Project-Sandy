"""Canonical personal entities, aliases, relationships, and bounded grounding."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from src.sandy.cognition.context.world import WorldEntity, WorldRelationship, WorldStore
from src.sandy.cognition.memory.memory import Memory
from src.sandy.infrastructure.persistence.state import SandyState

USER_ENTITY_ID = "personal-entity-user"
_TOKEN = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_PERSON_MEMORY = re.compile(r"^(?P<name>[^.!?]+?)\s+is\s+(?P<fact>.+?)[.!?]?$", re.I)
_HISTORICAL_PROJECT_MEMORY = re.compile(
    r"^(?P<name>[^.!?]+?)\s+previously\s+worked\s+with\s+you\s+on\s+"
    r"(?P<project>Project\s+[^.!?]+)[.!?]?$",
    re.I,
)
_HISTORICAL_TIMELINE_MEMORY = re.compile(
    r"^(?P<name>[^.!?]+?)\s+previously\s+worked\s+with\s+you\s+on\s+"
    r"(?P<project>Project\s+[^.!?]+?)\s+after\s+leaving\s+"
    r"(?P<organization>[^.!?]+)[.!?]?$",
    re.I,
)


def _normal(value: str) -> str:
    return " ".join(_TOKEN.findall(str(value or "").casefold()))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class GraphFact:
    entity_id: str
    content: str
    source: str
    confidence: float
    memory_id: str | None = None
    relationship_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class EntityResolution:
    status: str
    entity: WorldEntity | None
    candidates: tuple[WorldEntity, ...] = ()


class PersonalKnowledgeGraph:
    """Graph intelligence over WorldStore; graph metadata never grants authority."""

    def __init__(self, state: SandyState, world: WorldStore) -> None:
        self.state = state
        self.world = world

    def initialize(self) -> None:
        self.world.initialize()
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS personal_entity_aliases (
                alias TEXT NOT NULL,
                normalized_alias TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (normalized_alias, entity_id),
                FOREIGN KEY (entity_id) REFERENCES world_entities(entity_id) ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS personal_relationship_metadata (
                relationship_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                memory_id TEXT,
                valid_from TEXT,
                valid_to TEXT,
                qualifier TEXT,
                inferred INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (relationship_id) REFERENCES world_relationships(relationship_id) ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_personal_aliases_normalized "
            "ON personal_entity_aliases (normalized_alias)"
        )
        if self.world.get_entity(USER_ENTITY_ID) is None:
            self.world.create_entity(
                "person", "User", entity_id=USER_ENTITY_ID, source="system"
            )

    def ensure_entity(
        self,
        entity_type: str,
        name: str,
        *,
        aliases: tuple[str, ...] = (),
        source: str = "explicit",
        confidence: float = 1.0,
        temporal_class: str = "current",
    ) -> WorldEntity:
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        normalized = _normal(name)
        if not normalized:
            raise ValueError("entity name is required")
        exact = [
            entity
            for entity in self.world.list_entities(entity_type=entity_type, status="active")
            if _normal(entity.name) == normalized
        ]
        if len(exact) == 1:
            entity = exact[0]
        elif len(exact) > 1:
            raise ValueError("ambiguous canonical entity name")
        else:
            entity = self.world.create_entity(
                entity_type, name, source=source, temporal_class=temporal_class
            )
        self._store_alias(entity.entity_id, entity.name, source=source, confidence=confidence)
        for alias in aliases:
            if _normal(alias):
                self._store_alias(entity.entity_id, alias, source=source, confidence=confidence)
        return entity

    def _store_alias(self, entity_id: str, alias: str, *, source: str, confidence: float) -> None:
        self.state.execute(
            """
            INSERT INTO personal_entity_aliases (
                alias, normalized_alias, entity_id, source, confidence, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_alias, entity_id) DO UPDATE SET
                source=excluded.source, confidence=excluded.confidence
            """,
            (alias.strip(), _normal(alias), entity_id, source, confidence, _now()),
        )

    def resolve_entity(self, query: str, *, entity_type: str = "person") -> EntityResolution:
        normalized = _normal(query)
        if not normalized:
            return EntityResolution("missing", None)
        rows = self.state.fetch_all(
            """
            SELECT DISTINCT e.entity_id, e.entity_type, e.name, e.description,
                   e.status, e.source, e.temporal_class, e.created_at,
                   e.updated_at, e.observed_at
            FROM personal_entity_aliases a
            JOIN world_entities e ON e.entity_id = a.entity_id
            WHERE a.normalized_alias = ? AND e.entity_type = ? AND e.status = 'active'
            ORDER BY e.created_at ASC, e.entity_id ASC
            """,
            (normalized, entity_type),
        )
        candidates = tuple(self.world._row_to_entity(row) for row in rows)
        if len(candidates) == 1:
            return EntityResolution("resolved", candidates[0], candidates)
        if len(candidates) > 1:
            return EntityResolution("ambiguous", None, candidates)
        # Bounded first-name support only when it identifies exactly one active person.
        if len(normalized.split()) == 1:
            candidates = tuple(
                entity
                for entity in self.world.list_entities(entity_type=entity_type, status="active")
                if _normal(entity.name).split()[:1] == [normalized]
            )
            if len(candidates) == 1:
                return EntityResolution("resolved", candidates[0], candidates)
            if len(candidates) > 1:
                return EntityResolution("ambiguous", None, candidates)
        return EntityResolution("missing", None)

    def add_relationship(
        self,
        source_entity_id: str,
        relationship_type: str,
        target_entity_id: str,
        *,
        source: str = "explicit",
        confidence: float = 1.0,
        memory_id: str | None = None,
        valid_from: str | None = None,
        qualifier: str | None = None,
    ) -> WorldRelationship:
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        existing = next(
            (
                relationship
                for relationship in self.world.list_relationships(entity_id=source_entity_id)
                if relationship.source_entity_id == source_entity_id
                and relationship.relationship_type == relationship_type
                and relationship.target_entity_id == target_entity_id
            ),
            None,
        )
        relationship = existing or self.world.create_relationship(
            source_entity_id, relationship_type, target_entity_id, source=source
        )
        self.state.execute(
            """
            INSERT INTO personal_relationship_metadata (
                relationship_id, source, confidence, memory_id, valid_from, valid_to, qualifier, inferred
            ) VALUES (?, ?, ?, ?, ?, NULL, ?, 0)
            ON CONFLICT(relationship_id) DO UPDATE SET
                source=excluded.source, confidence=excluded.confidence,
                memory_id=excluded.memory_id, valid_from=excluded.valid_from,
                valid_to=NULL, qualifier=COALESCE(excluded.qualifier, qualifier), inferred=0
            """,
            (relationship.relationship_id, source, confidence, memory_id, valid_from or _now(), qualifier),
        )
        return relationship

    def ingest_confirmed_memory(self, memory: Memory) -> list[GraphFact]:
        """Project a confirmed person/project memory into canonical graph records."""
        if memory.source == "system" or memory.status != "active":
            return []
        content = memory.content.strip()
        facts: list[GraphFact] = []
        project = re.search(r"(?i)^my current project is (?P<name>[^.!?]+)", content)
        if project:
            entity = self.ensure_entity("project", project.group("name"), source="explicit")
            relationship = self.add_relationship(
                USER_ENTITY_ID, "works_on", entity.entity_id, memory_id=memory.memory_id
            )
            return [self._fact(entity, relationship, memory.memory_id)]
        timeline = _HISTORICAL_TIMELINE_MEMORY.match(content)
        if timeline:
            person_name = timeline.group("name").strip()
            project_name = timeline.group("project").strip()
            organization_name = timeline.group("organization").strip()
            person = self.ensure_entity(
                "person", person_name, aliases=(person_name.split()[0],), source="explicit"
            )
            project_entity = self.ensure_entity(
                "project", project_name, source="explicit", temporal_class="historical"
            )
            relationship = self.add_relationship(
                person.entity_id,
                "worked_on",
                project_entity.entity_id,
                memory_id=memory.memory_id,
                qualifier=f"after leaving {organization_name}",
            )
            return [self._fact(person, relationship, memory.memory_id)]
        historical = _HISTORICAL_PROJECT_MEMORY.match(content)
        if historical:
            person_name = historical.group("name").strip()
            project_name = historical.group("project").strip()
            person = self.ensure_entity(
                "person", person_name, aliases=(person_name.split()[0],), source="explicit"
            )
            project_entity = self.ensure_entity(
                "project", project_name, source="explicit", temporal_class="historical"
            )
            relationship = self.add_relationship(
                person.entity_id, "worked_on", project_entity.entity_id,
                memory_id=memory.memory_id,
            )
            return [self._fact(person, relationship, memory.memory_id)]
        match = _PERSON_MEMORY.match(content)
        if not match:
            return facts
        name = match.group("name").strip()
        fact = match.group("fact").casefold()
        if not any(token in fact for token in ("friend", "colleague", "roommate")):
            return facts
        person = self.ensure_entity("person", name, aliases=(name.split()[0],), source="explicit")
        for token, relation in (("friend", "friend_of"), ("colleague", "colleague_of"), ("roommate", "roommate_of")):
            if token in fact:
                rel = self.add_relationship(person.entity_id, relation, USER_ENTITY_ID, memory_id=memory.memory_id)
                facts.append(self._fact(person, rel, memory.memory_id))
        org = re.search(r"\bat\s+(?P<org>[A-Za-z][A-Za-z0-9 .'-]{1,80})", match.group("fact"), re.I)
        if org:
            organization = self.ensure_entity("organization", org.group("org").strip(" ."), source="explicit")
            rel = self.add_relationship(person.entity_id, "works_at", organization.entity_id, memory_id=memory.memory_id)
            facts.append(self._fact(person, rel, memory.memory_id))
        project = re.search(
            r"\b(?:on|working on)\s+(?P<project>Project\s+[A-Za-z0-9 .'-]{1,80})",
            match.group("fact"),
            re.I,
        )
        if project:
            project_entity = self.ensure_entity(
                "project", project.group("project").strip(" ."), source="explicit"
            )
            rel = self.add_relationship(
                person.entity_id, "works_on", project_entity.entity_id,
                memory_id=memory.memory_id,
            )
            facts.append(self._fact(person, rel, memory.memory_id))
        return facts

    def _relationship_qualifier(self, relationship_id: str) -> str | None:
        row = self.state.fetch_one(
            "SELECT qualifier FROM personal_relationship_metadata WHERE relationship_id = ?",
            (relationship_id,),
        )
        return str(row[0]) if row is not None and row[0] else None

    def _fact(self, person: WorldEntity, relationship: WorldRelationship, memory_id: str) -> GraphFact:
        target = self.world.require_entity(relationship.target_entity_id)
        label = relationship.relationship_type.replace("_", " ")
        return GraphFact(
            entity_id=person.entity_id,
            content=(
                f"{person.name} {label} {target.name}"
                + (f" ({self._relationship_qualifier(relationship.relationship_id)})" if self._relationship_qualifier(relationship.relationship_id) else "")
                + "."
            ),
            source="confirmed_memory",
            confidence=1.0,
            memory_id=memory_id,
            relationship_id=relationship.relationship_id,
        )

    def describe_person(self, query: str) -> str | None:
        resolution = self.resolve_entity(query)
        if resolution.status == "ambiguous":
            names = ", ".join(item.name for item in resolution.candidates)
            return f"I found multiple people named {query}: {names}. Please clarify."
        if resolution.entity is None:
            return None
        person = resolution.entity
        relations = self.world.list_relationships(entity_id=person.entity_id)
        labels: list[str] = []
        organization: str | None = None
        current_projects: list[str] = []
        previous_projects: list[str] = []
        for relation in relations:
            if relation.source_entity_id != person.entity_id:
                continue
            target = self.world.require_entity(relation.target_entity_id)
            if relation.relationship_type == "friend_of" and target.entity_id == USER_ENTITY_ID:
                labels.append("your friend")
            elif relation.relationship_type == "colleague_of" and target.entity_id == USER_ENTITY_ID:
                labels.append("your colleague")
            elif relation.relationship_type == "roommate_of" and target.entity_id == USER_ENTITY_ID:
                labels.append("your roommate")
            elif relation.relationship_type == "works_at":
                organization = target.name
            elif relation.relationship_type == "works_on":
                current_projects.append(target.name)
            elif relation.relationship_type == "worked_on":
                qualifier = self._relationship_qualifier(relation.relationship_id)
                previous_projects.append(
                    f"{target.name} {qualifier}" if qualifier else target.name
                )
        if not labels and not organization and not current_projects and not previous_projects:
            return None
        description = ", ".join(labels)
        if organization:
            description = f"{description} at {organization}" if description else f"works at {organization}"
        if current_projects:
            projects = ", ".join(sorted(set(current_projects)))
            description = f"{description}, and works with you on {projects}" if description else f"works with you on {projects}"
        if previous_projects:
            projects = ", ".join(sorted(set(previous_projects)))
            description = f"{description}, and previously worked with you on {projects}" if description else f"previously worked with you on {projects}"
        return f"Based on confirmed memory: {person.name} is {description}."

    def list_related_people(self, relationship_type: str) -> list[WorldEntity]:
        relation = {"friend": "friend_of", "colleague": "colleague_of"}.get(relationship_type, relationship_type)
        people: list[WorldEntity] = []
        for item in self.world.list_relationships(entity_id=USER_ENTITY_ID):
            if item.target_entity_id == USER_ENTITY_ID and item.relationship_type == relation:
                people.append(self.world.require_entity(item.source_entity_id))
        return sorted(people, key=lambda item: (item.name.casefold(), item.entity_id))

    def answer_query(self, query: str) -> str | None:
        """Answer only small, deterministic personal-graph question shapes."""
        lowered = query.casefold()
        if (
            re.match(r"(?i)^\s*(?:what|who|do\s+you\s+know)", query)
            and "friend" in lowered
            and ("name" in lowered or "who" in lowered)
        ):
            people = self.list_related_people("friend")
            if len(people) == 1:
                return (
                    "Based on confirmed memory: "
                    f"{people[0].name} is your friend."
                )
        project_match = re.search(
            r"(?i)which\s+colleague.*?(?:on|works?\s+on)\s+(?P<project>Project\s+[^?!.]+)",
            query,
        )
        if project_match:
            project = self.resolve_entity(project_match.group("project").strip(), entity_type="project")
            if project.status == "ambiguous":
                return "I found multiple matching projects. Please clarify the project name."
            if project.entity is None:
                return None
            colleague_ids = {
                relation.source_entity_id
                for relation in self.world.list_relationships(entity_id=USER_ENTITY_ID)
                if relation.target_entity_id == USER_ENTITY_ID
                and relation.relationship_type == "colleague_of"
            }
            matches = []
            for person_id in colleague_ids:
                if any(
                    relation.source_entity_id == person_id
                    and relation.target_entity_id == project.entity.entity_id
                    and relation.relationship_type == "works_on"
                    for relation in self.world.list_relationships(entity_id=person_id)
                ):
                    matches.append(self.world.require_entity(person_id).name)
            if matches:
                return (
                    "Based on confirmed memory: "
                    + ", ".join(sorted(matches))
                    + f" works on {project.entity.name}."
                )
            return f"I do not have a confirmed colleague recorded for {project.entity.name}."
        person_project_match = re.search(
            r"(?i)(?:on\s+which|which)\s+project\s+(?P<person>[A-Za-z][A-Za-z .'-]+?)\s+(?:is\s+)?(?:working|worked)",
            query,
        )
        if person_project_match:
            return self.describe_person(person_project_match.group("person").strip())
        project_lookup = re.search(
            r"(?i)^(?:do\s+you\s+know\s+about|tell\s+me\s+about)\s+(?P<project>project\s+[^?.!]+)[?.!]*$",
            query.strip(),
        )
        if project_lookup:
            project = self.resolve_entity(project_lookup.group("project"), entity_type="project")
            if project.status == "ambiguous":
                return "I found multiple matching projects. Please clarify the project name."
            if project.entity is None:
                return None
            people = []
            for relation in self.world.list_relationships(entity_id=project.entity.entity_id):
                if relation.target_entity_id != project.entity.entity_id:
                    continue
                if relation.relationship_type in {"works_on", "worked_on"}:
                    person = self.world.require_entity(relation.source_entity_id)
                    verb = "works with you on" if relation.relationship_type == "works_on" else "previously worked with you on"
                    people.append(f"{person.name} {verb} {project.entity.name}")
            if people:
                return "Based on confirmed memory: " + "; ".join(sorted(people)) + "."
        return None

    def ground(self, query: str, *, limit: int = 5) -> tuple[GraphFact, ...]:
        tokens = set(_TOKEN.findall(query.casefold()))
        facts: list[GraphFact] = []
        for person in self.world.list_entities(entity_type="person", status="active"):
            if person.entity_id == USER_ENTITY_ID:
                continue
            if tokens and not (tokens & set(_TOKEN.findall(person.name.casefold()))):
                continue
            answer = self.describe_person(person.name)
            if answer:
                facts.append(GraphFact(person.entity_id, answer, "confirmed_graph", 1.0))
        if "friend" in tokens or "colleague" in tokens:
            for relation in ("friend", "colleague"):
                if relation not in tokens:
                    continue
                for person in self.list_related_people(relation):
                    answer = self.describe_person(person.name)
                    if answer:
                        facts.append(GraphFact(person.entity_id, answer, "confirmed_graph", 1.0))
        unique: dict[str, GraphFact] = {f"{item.entity_id}:{item.content}": item for item in facts}
        return tuple(list(unique.values())[:limit])
