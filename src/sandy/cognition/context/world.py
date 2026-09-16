from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


ENTITY_TYPES = frozenset(
    {
        "person",
        "project",
        "task",
        "goal",
        "preference",
        "event",
        "place",
        "organization",
    }
)

ENTITY_STATUSES = frozenset(
    {
        "active",
        "completed",
        "paused",
        "archived",
        "cancelled",
    }
)

PROVENANCE_SOURCES = frozenset(
    {
        "conversation",
        "memory",
        "knowledge",
        "explicit",
        "system",
    }
)

TEMPORAL_CLASSES = frozenset(
    {
        "current",
        "recent",
        "historical",
        "upcoming",
    }
)


class WorldModelError(ValueError):
    """Raised for invalid world-model operations."""


class EntityNotFoundError(LookupError):
    """Raised when a world entity ID does not exist."""


class RelationshipNotFoundError(LookupError):
    """Raised when a world relationship ID does not exist."""


@dataclass(frozen=True)
class WorldEntity:
    """A structured entity in the user's world model."""

    entity_id: str
    entity_type: str
    name: str
    description: str
    status: str
    source: str
    temporal_class: str
    created_at: str
    updated_at: str
    observed_at: str | None = None


@dataclass(frozen=True)
class WorldRelationship:
    """A directed relationship between two world entities."""

    relationship_id: str
    source_entity_id: str
    relationship_type: str
    target_entity_id: str
    source: str
    created_at: str
    updated_at: str


class WorldStore:
    """Persistence layer for world entities and relationships."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS world_entities (
                entity_id TEXT PRIMARY KEY,
                entity_type TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                source TEXT NOT NULL,
                temporal_class TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                observed_at TEXT
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS world_relationships (
                relationship_id TEXT PRIMARY KEY,
                source_entity_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                target_entity_id TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (source_entity_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (target_entity_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE CASCADE,
                UNIQUE (
                    source_entity_id,
                    relationship_type,
                    target_entity_id
                )
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_world_entities_type_status
            ON world_entities (entity_type, status)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_world_entities_updated
            ON world_entities (updated_at)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_world_relationships_source
            ON world_relationships (source_entity_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_world_relationships_target
            ON world_relationships (target_entity_id)
            """
        )

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _generate_entity_id(self) -> str:
        return f"entity-{uuid4().hex}"

    def _generate_relationship_id(self) -> str:
        return f"relationship-{uuid4().hex}"

    def _row_to_entity(self, row: tuple) -> WorldEntity:
        return WorldEntity(
            entity_id=row[0],
            entity_type=row[1],
            name=row[2],
            description=row[3],
            status=row[4],
            source=row[5],
            temporal_class=row[6],
            created_at=row[7],
            updated_at=row[8],
            observed_at=row[9],
        )

    def _row_to_relationship(self, row: tuple) -> WorldRelationship:
        return WorldRelationship(
            relationship_id=row[0],
            source_entity_id=row[1],
            relationship_type=row[2],
            target_entity_id=row[3],
            source=row[4],
            created_at=row[5],
            updated_at=row[6],
        )

    def create_entity(
        self,
        entity_type: str,
        name: str,
        *,
        description: str = "",
        status: str = "active",
        source: str = "explicit",
        temporal_class: str = "current",
        observed_at: str | None = None,
        entity_id: str | None = None,
    ) -> WorldEntity:
        if entity_type not in ENTITY_TYPES:
            raise WorldModelError(f"Invalid entity type: {entity_type}")

        if not isinstance(name, str) or not name.strip():
            raise WorldModelError("Entity name must be non-empty")

        if status not in ENTITY_STATUSES:
            raise WorldModelError(f"Invalid entity status: {status}")

        if source not in PROVENANCE_SOURCES:
            raise WorldModelError(f"Invalid provenance source: {source}")

        if temporal_class not in TEMPORAL_CLASSES:
            raise WorldModelError(f"Invalid temporal class: {temporal_class}")

        if entity_id is None:
            entity_id = self._generate_entity_id()

        if not entity_id:
            raise WorldModelError("Entity ID is required")

        if self.get_entity(entity_id) is not None:
            raise WorldModelError(f"Entity already exists: {entity_id}")

        now = self._now()
        entity = WorldEntity(
            entity_id=entity_id,
            entity_type=entity_type,
            name=name.strip(),
            description=description,
            status=status,
            source=source,
            temporal_class=temporal_class,
            created_at=now,
            updated_at=now,
            observed_at=observed_at,
        )

        self.state.execute(
            """
            INSERT INTO world_entities (
                entity_id,
                entity_type,
                name,
                description,
                status,
                source,
                temporal_class,
                created_at,
                updated_at,
                observed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entity.entity_id,
                entity.entity_type,
                entity.name,
                entity.description,
                entity.status,
                entity.source,
                entity.temporal_class,
                entity.created_at,
                entity.updated_at,
                entity.observed_at,
            ),
        )
        return entity

    def get_entity(self, entity_id: str) -> WorldEntity | None:
        row = self.state.fetch_one(
            """
            SELECT
                entity_id,
                entity_type,
                name,
                description,
                status,
                source,
                temporal_class,
                created_at,
                updated_at,
                observed_at
            FROM world_entities
            WHERE entity_id = ?
            """,
            (entity_id,),
        )
        if row is None:
            return None
        return self._row_to_entity(row)

    def require_entity(self, entity_id: str) -> WorldEntity:
        entity = self.get_entity(entity_id)
        if entity is None:
            raise EntityNotFoundError(f"Unknown entity: {entity_id}")
        return entity

    def list_entities(
        self,
        *,
        entity_type: str | None = None,
        status: str | None = None,
    ) -> list[WorldEntity]:
        if entity_type is not None and entity_type not in ENTITY_TYPES:
            raise WorldModelError(f"Invalid entity type: {entity_type}")
        if status is not None and status not in ENTITY_STATUSES:
            raise WorldModelError(f"Invalid entity status: {status}")

        query = """
            SELECT
                entity_id,
                entity_type,
                name,
                description,
                status,
                source,
                temporal_class,
                created_at,
                updated_at,
                observed_at
            FROM world_entities
        """
        clauses: list[str] = []
        params: list[str] = []

        if entity_type is not None:
            clauses.append("entity_type = ?")
            params.append(entity_type)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY created_at ASC, entity_id ASC"

        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_entity(row) for row in rows]

    def update_entity(
        self,
        entity_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        source: str | None = None,
        temporal_class: str | None = None,
        observed_at: str | None = None,
        clear_observed_at: bool = False,
    ) -> WorldEntity:
        entity = self.require_entity(entity_id)

        new_name = entity.name if name is None else name
        if not isinstance(new_name, str) or not new_name.strip():
            raise WorldModelError("Entity name must be non-empty")

        new_description = entity.description if description is None else description
        new_status = entity.status if status is None else status
        new_source = entity.source if source is None else source
        new_temporal = (
            entity.temporal_class if temporal_class is None else temporal_class
        )

        if new_status not in ENTITY_STATUSES:
            raise WorldModelError(f"Invalid entity status: {new_status}")
        if new_source not in PROVENANCE_SOURCES:
            raise WorldModelError(f"Invalid provenance source: {new_source}")
        if new_temporal not in TEMPORAL_CLASSES:
            raise WorldModelError(f"Invalid temporal class: {new_temporal}")

        if clear_observed_at:
            new_observed = None
        elif observed_at is None:
            new_observed = entity.observed_at
        else:
            new_observed = observed_at

        updated_at = self._now()
        self.state.execute(
            """
            UPDATE world_entities
            SET
                name = ?,
                description = ?,
                status = ?,
                source = ?,
                temporal_class = ?,
                updated_at = ?,
                observed_at = ?
            WHERE entity_id = ?
            """,
            (
                new_name.strip(),
                new_description,
                new_status,
                new_source,
                new_temporal,
                updated_at,
                new_observed,
                entity_id,
            ),
        )
        return self.require_entity(entity_id)

    def delete_entity(self, entity_id: str) -> bool:
        self.require_entity(entity_id)
        self.state.execute(
            "DELETE FROM world_entities WHERE entity_id = ?",
            (entity_id,),
        )
        return True

    def create_relationship(
        self,
        source_entity_id: str,
        relationship_type: str,
        target_entity_id: str,
        *,
        source: str = "explicit",
        relationship_id: str | None = None,
    ) -> WorldRelationship:
        if not isinstance(relationship_type, str) or not relationship_type.strip():
            raise WorldModelError("Relationship type must be non-empty")

        if source not in PROVENANCE_SOURCES:
            raise WorldModelError(f"Invalid provenance source: {source}")

        self.require_entity(source_entity_id)
        self.require_entity(target_entity_id)

        if relationship_id is None:
            relationship_id = self._generate_relationship_id()

        if not relationship_id:
            raise WorldModelError("Relationship ID is required")

        if self.get_relationship(relationship_id) is not None:
            raise WorldModelError(
                f"Relationship already exists: {relationship_id}"
            )

        existing = self.state.fetch_one(
            """
            SELECT relationship_id
            FROM world_relationships
            WHERE source_entity_id = ?
              AND relationship_type = ?
              AND target_entity_id = ?
            """,
            (
                source_entity_id,
                relationship_type.strip(),
                target_entity_id,
            ),
        )
        if existing is not None:
            raise WorldModelError(
                "Duplicate relationship already exists for "
                f"{source_entity_id} -{relationship_type.strip()}-> {target_entity_id}"
            )

        now = self._now()
        relationship = WorldRelationship(
            relationship_id=relationship_id,
            source_entity_id=source_entity_id,
            relationship_type=relationship_type.strip(),
            target_entity_id=target_entity_id,
            source=source,
            created_at=now,
            updated_at=now,
        )

        self.state.execute(
            """
            INSERT INTO world_relationships (
                relationship_id,
                source_entity_id,
                relationship_type,
                target_entity_id,
                source,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                relationship.relationship_id,
                relationship.source_entity_id,
                relationship.relationship_type,
                relationship.target_entity_id,
                relationship.source,
                relationship.created_at,
                relationship.updated_at,
            ),
        )
        return relationship

    def get_relationship(
        self,
        relationship_id: str,
    ) -> WorldRelationship | None:
        row = self.state.fetch_one(
            """
            SELECT
                relationship_id,
                source_entity_id,
                relationship_type,
                target_entity_id,
                source,
                created_at,
                updated_at
            FROM world_relationships
            WHERE relationship_id = ?
            """,
            (relationship_id,),
        )
        if row is None:
            return None
        return self._row_to_relationship(row)

    def require_relationship(self, relationship_id: str) -> WorldRelationship:
        relationship = self.get_relationship(relationship_id)
        if relationship is None:
            raise RelationshipNotFoundError(
                f"Unknown relationship: {relationship_id}"
            )
        return relationship

    def list_relationships(
        self,
        *,
        entity_id: str | None = None,
    ) -> list[WorldRelationship]:
        if entity_id is None:
            rows = self.state.fetch_all(
                """
                SELECT
                    relationship_id,
                    source_entity_id,
                    relationship_type,
                    target_entity_id,
                    source,
                    created_at,
                    updated_at
                FROM world_relationships
                ORDER BY created_at ASC, relationship_id ASC
                """
            )
        else:
            self.require_entity(entity_id)
            rows = self.state.fetch_all(
                """
                SELECT
                    relationship_id,
                    source_entity_id,
                    relationship_type,
                    target_entity_id,
                    source,
                    created_at,
                    updated_at
                FROM world_relationships
                WHERE source_entity_id = ? OR target_entity_id = ?
                ORDER BY created_at ASC, relationship_id ASC
                """,
                (entity_id, entity_id),
            )
        return [self._row_to_relationship(row) for row in rows]

    def delete_relationship(self, relationship_id: str) -> bool:
        self.require_relationship(relationship_id)
        self.state.execute(
            "DELETE FROM world_relationships WHERE relationship_id = ?",
            (relationship_id,),
        )
        return True
