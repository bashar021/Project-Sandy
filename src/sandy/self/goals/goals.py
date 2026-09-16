from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES, TEMPORAL_CLASSES


GOAL_STATUSES = frozenset(
    {
        "active",
        "paused",
        "completed",
        "cancelled",
        "archived",
    }
)

GOAL_RELATIONSHIP_TYPES = frozenset(
    {
        "supports",
        "depends_on",
        "conflicts_with",
        "related_to",
    }
)

VALUE_RELATIONSHIP_TYPES = frozenset(
    {
        "conflicts_with",
        "related_to",
    }
)


class GoalsError(ValueError):
    """Raised for invalid goals/values/motivation operations."""


class GoalNotFoundError(LookupError):
    """Raised when a goal ID does not exist."""


class ValueNotFoundError(LookupError):
    """Raised when a value ID does not exist."""


class MotivationNotFoundError(LookupError):
    """Raised when a motivation ID does not exist."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp_int(value: int, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise GoalsError(f"{label} must be an integer")
    if value < 0 or value > 100:
        raise GoalsError(f"{label} must be between 0 and 100")
    return value


def _clamp_progress(value: float) -> float:
    try:
        progress = float(value)
    except (TypeError, ValueError) as exc:
        raise GoalsError("progress must be a number") from exc
    if progress < 0.0 or progress > 1.0:
        raise GoalsError("progress must be between 0.0 and 1.0")
    return progress


def _string_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        data = json.loads(raw)
    else:
        data = raw
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        raise GoalsError("expected a list of strings")
    return list(data)


@dataclass(frozen=True)
class Goal:
    """A structured goal with explicit priority, progress, and provenance."""

    goal_id: str
    name: str
    description: str
    status: str
    priority: int
    source: str
    temporal_class: str
    progress: float
    created_at: str
    updated_at: str
    target_date: str | None = None
    related_entity_ids: tuple[str, ...] = ()
    related_focus: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["related_entity_ids"] = list(self.related_entity_ids)
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Goal:
        return cls(
            goal_id=str(data["goal_id"]),
            name=str(data["name"]),
            description=str(data.get("description", "")),
            status=str(data["status"]),
            priority=int(data["priority"]),
            source=str(data["source"]),
            temporal_class=str(data["temporal_class"]),
            progress=float(data["progress"]),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
            target_date=data.get("target_date"),
            related_entity_ids=tuple(_string_list(data.get("related_entity_ids", []))),
            related_focus=data.get("related_focus"),
        )


@dataclass(frozen=True)
class Value:
    """A structured value with explicit importance and provenance."""

    value_id: str
    name: str
    description: str
    importance: int
    source: str
    created_at: str
    updated_at: str
    status: str = "active"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Value:
        return cls(
            value_id=str(data["value_id"]),
            name=str(data["name"]),
            description=str(data.get("description", "")),
            importance=int(data["importance"]),
            source=str(data["source"]),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
            status=str(data.get("status", "active")),
        )


@dataclass(frozen=True)
class Motivation:
    """An explicit motivation record. Not a psychological inference."""

    motivation_id: str
    description: str
    source: str
    strength: int
    created_at: str
    updated_at: str
    status: str = "active"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Motivation:
        return cls(
            motivation_id=str(data["motivation_id"]),
            description=str(data["description"]),
            source=str(data["source"]),
            strength=int(data["strength"]),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
            status=str(data.get("status", "active")),
        )


@dataclass(frozen=True)
class GoalRelationship:
    relationship_id: str
    source_goal_id: str
    relationship_type: str
    target_goal_id: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValueRelationship:
    relationship_id: str
    source_value_id: str
    relationship_type: str
    target_value_id: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GoalStore:
    """Persistence for goals and goal relationships."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS goals (
                goal_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                priority INTEGER NOT NULL,
                source TEXT NOT NULL,
                temporal_class TEXT NOT NULL,
                progress REAL NOT NULL,
                target_date TEXT,
                related_entity_ids TEXT NOT NULL DEFAULT '[]',
                related_focus TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS goal_relationships (
                relationship_id TEXT PRIMARY KEY,
                source_goal_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                target_goal_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (source_goal_id)
                    REFERENCES goals(goal_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (target_goal_id)
                    REFERENCES goals(goal_id)
                    ON DELETE CASCADE,
                UNIQUE (source_goal_id, relationship_type, target_goal_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_goals_status_priority
            ON goals (status, priority DESC, updated_at DESC)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_goal_relationships_source
            ON goal_relationships (source_goal_id)
            """
        )

    def create_goal(
        self,
        name: str,
        *,
        description: str = "",
        status: str = "active",
        priority: int = 50,
        source: str = "explicit",
        temporal_class: str = "current",
        progress: float = 0.0,
        target_date: str | None = None,
        related_entity_ids: list[str] | None = None,
        related_focus: str | None = None,
        goal_id: str | None = None,
    ) -> Goal:
        if not isinstance(name, str) or not name.strip():
            raise GoalsError("Goal name must be non-empty")
        if status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid goal status: {status}")
        if source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {source}")
        if temporal_class not in TEMPORAL_CLASSES:
            raise GoalsError(f"Invalid temporal class: {temporal_class}")
        priority = _clamp_int(priority, "priority")
        progress = _clamp_progress(progress)
        entity_ids = related_entity_ids or []
        if not all(isinstance(item, str) and item for item in entity_ids):
            raise GoalsError("related_entity_ids must be non-empty strings")

        if goal_id is None:
            goal_id = f"goal-{uuid4().hex}"
        if not goal_id:
            raise GoalsError("goal_id must be non-empty")
        if self.get_goal(goal_id) is not None:
            raise GoalsError(f"Goal already exists: {goal_id}")

        now = _now()
        goal = Goal(
            goal_id=goal_id,
            name=name.strip(),
            description=description,
            status=status,
            priority=priority,
            source=source,
            temporal_class=temporal_class,
            progress=progress,
            created_at=now,
            updated_at=now,
            target_date=target_date,
            related_entity_ids=tuple(entity_ids),
            related_focus=related_focus,
        )
        self.state.execute(
            """
            INSERT INTO goals (
                goal_id, name, description, status, priority, source,
                temporal_class, progress, target_date, related_entity_ids,
                related_focus, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                goal.goal_id,
                goal.name,
                goal.description,
                goal.status,
                goal.priority,
                goal.source,
                goal.temporal_class,
                goal.progress,
                goal.target_date,
                json.dumps(list(goal.related_entity_ids)),
                goal.related_focus,
                goal.created_at,
                goal.updated_at,
            ),
        )
        return goal

    def get_goal(self, goal_id: str) -> Goal | None:
        row = self.state.fetch_one(
            """
            SELECT
                goal_id, name, description, status, priority, source,
                temporal_class, progress, target_date, related_entity_ids,
                related_focus, created_at, updated_at
            FROM goals
            WHERE goal_id = ?
            """,
            (goal_id,),
        )
        if row is None:
            return None
        return self._row_to_goal(row)

    def require_goal(self, goal_id: str) -> Goal:
        goal = self.get_goal(goal_id)
        if goal is None:
            raise GoalNotFoundError(f"Unknown goal: {goal_id}")
        return goal

    def list_goals(
        self,
        *,
        status: str | None = None,
        order_by: str = "priority",
    ) -> list[Goal]:
        if status is not None and status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid goal status: {status}")
        if order_by not in {"priority", "updated_at", "created_at", "name"}:
            raise GoalsError(f"Invalid order_by: {order_by}")

        query = """
            SELECT
                goal_id, name, description, status, priority, source,
                temporal_class, progress, target_date, related_entity_ids,
                related_focus, created_at, updated_at
            FROM goals
        """
        params: tuple[Any, ...] = ()
        if status is not None:
            query += " WHERE status = ?"
            params = (status,)

        if order_by == "priority":
            query += " ORDER BY priority DESC, updated_at DESC, goal_id ASC"
        elif order_by == "updated_at":
            query += " ORDER BY updated_at DESC, goal_id ASC"
        elif order_by == "created_at":
            query += " ORDER BY created_at ASC, goal_id ASC"
        else:
            query += " ORDER BY name ASC, goal_id ASC"

        return [self._row_to_goal(row) for row in self.state.fetch_all(query, params)]

    def update_goal(
        self,
        goal_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        priority: int | None = None,
        source: str | None = None,
        temporal_class: str | None = None,
        progress: float | None = None,
        target_date: str | None = None,
        clear_target_date: bool = False,
        related_entity_ids: list[str] | None = None,
        related_focus: str | None = None,
        clear_related_focus: bool = False,
    ) -> Goal:
        goal = self.require_goal(goal_id)
        new_name = goal.name if name is None else name
        if not isinstance(new_name, str) or not new_name.strip():
            raise GoalsError("Goal name must be non-empty")
        new_description = goal.description if description is None else description
        new_status = goal.status if status is None else status
        if new_status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid goal status: {new_status}")
        new_priority = goal.priority if priority is None else _clamp_int(priority, "priority")
        new_source = goal.source if source is None else source
        if new_source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {new_source}")
        new_temporal = goal.temporal_class if temporal_class is None else temporal_class
        if new_temporal not in TEMPORAL_CLASSES:
            raise GoalsError(f"Invalid temporal class: {new_temporal}")
        new_progress = (
            goal.progress if progress is None else _clamp_progress(progress)
        )
        if clear_target_date:
            new_target = None
        elif target_date is None:
            new_target = goal.target_date
        else:
            new_target = target_date
        if related_entity_ids is None:
            new_entities = goal.related_entity_ids
        else:
            if not all(isinstance(item, str) and item for item in related_entity_ids):
                raise GoalsError("related_entity_ids must be non-empty strings")
            new_entities = tuple(related_entity_ids)
        if clear_related_focus:
            new_focus = None
        elif related_focus is None:
            new_focus = goal.related_focus
        else:
            new_focus = related_focus

        updated_at = _now()
        self.state.execute(
            """
            UPDATE goals
            SET name = ?, description = ?, status = ?, priority = ?, source = ?,
                temporal_class = ?, progress = ?, target_date = ?,
                related_entity_ids = ?, related_focus = ?, updated_at = ?
            WHERE goal_id = ?
            """,
            (
                new_name.strip(),
                new_description,
                new_status,
                new_priority,
                new_source,
                new_temporal,
                new_progress,
                new_target,
                json.dumps(list(new_entities)),
                new_focus,
                updated_at,
                goal_id,
            ),
        )
        return self.require_goal(goal_id)

    def delete_goal(self, goal_id: str) -> bool:
        self.require_goal(goal_id)
        self.state.execute("DELETE FROM goals WHERE goal_id = ?", (goal_id,))
        return True

    def create_goal_relationship(
        self,
        source_goal_id: str,
        relationship_type: str,
        target_goal_id: str,
        *,
        relationship_id: str | None = None,
    ) -> GoalRelationship:
        if relationship_type not in GOAL_RELATIONSHIP_TYPES:
            raise GoalsError(f"Invalid goal relationship type: {relationship_type}")
        self.require_goal(source_goal_id)
        self.require_goal(target_goal_id)
        if source_goal_id == target_goal_id:
            raise GoalsError("A goal cannot relate to itself")
        if relationship_id is None:
            relationship_id = f"goalrel-{uuid4().hex}"
        existing = self.state.fetch_one(
            """
            SELECT relationship_id FROM goal_relationships
            WHERE source_goal_id = ? AND relationship_type = ? AND target_goal_id = ?
            """,
            (source_goal_id, relationship_type, target_goal_id),
        )
        if existing is not None:
            raise GoalsError("Duplicate goal relationship already exists")
        created_at = _now()
        relationship = GoalRelationship(
            relationship_id=relationship_id,
            source_goal_id=source_goal_id,
            relationship_type=relationship_type,
            target_goal_id=target_goal_id,
            created_at=created_at,
        )
        self.state.execute(
            """
            INSERT INTO goal_relationships (
                relationship_id, source_goal_id, relationship_type,
                target_goal_id, created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                relationship.relationship_id,
                relationship.source_goal_id,
                relationship.relationship_type,
                relationship.target_goal_id,
                relationship.created_at,
            ),
        )
        return relationship

    def list_goal_relationships(
        self,
        goal_id: str | None = None,
    ) -> list[GoalRelationship]:
        if goal_id is None:
            rows = self.state.fetch_all(
                """
                SELECT relationship_id, source_goal_id, relationship_type,
                       target_goal_id, created_at
                FROM goal_relationships
                ORDER BY created_at ASC, relationship_id ASC
                """
            )
        else:
            self.require_goal(goal_id)
            rows = self.state.fetch_all(
                """
                SELECT relationship_id, source_goal_id, relationship_type,
                       target_goal_id, created_at
                FROM goal_relationships
                WHERE source_goal_id = ? OR target_goal_id = ?
                ORDER BY created_at ASC, relationship_id ASC
                """,
                (goal_id, goal_id),
            )
        return [
            GoalRelationship(
                relationship_id=row[0],
                source_goal_id=row[1],
                relationship_type=row[2],
                target_goal_id=row[3],
                created_at=row[4],
            )
            for row in rows
        ]

    def delete_goal_relationship(self, relationship_id: str) -> bool:
        row = self.state.fetch_one(
            "SELECT relationship_id FROM goal_relationships WHERE relationship_id = ?",
            (relationship_id,),
        )
        if row is None:
            return False
        self.state.execute(
            "DELETE FROM goal_relationships WHERE relationship_id = ?",
            (relationship_id,),
        )
        return True

    def _row_to_goal(self, row: tuple[Any, ...]) -> Goal:
        return Goal(
            goal_id=row[0],
            name=row[1],
            description=row[2],
            status=row[3],
            priority=int(row[4]),
            source=row[5],
            temporal_class=row[6],
            progress=float(row[7]),
            target_date=row[8],
            related_entity_ids=tuple(_string_list(row[9])),
            related_focus=row[10],
            created_at=row[11],
            updated_at=row[12],
        )


class ValueStore:
    """Persistence for values and value relationships."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS values_catalog (
                value_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                importance INTEGER NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS value_relationships (
                relationship_id TEXT PRIMARY KEY,
                source_value_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                target_value_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (source_value_id)
                    REFERENCES values_catalog(value_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (target_value_id)
                    REFERENCES values_catalog(value_id)
                    ON DELETE CASCADE,
                UNIQUE (source_value_id, relationship_type, target_value_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_values_importance
            ON values_catalog (status, importance DESC, name ASC)
            """
        )

    def create_value(
        self,
        name: str,
        *,
        description: str = "",
        importance: int = 50,
        source: str = "explicit",
        status: str = "active",
        value_id: str | None = None,
    ) -> Value:
        if not isinstance(name, str) or not name.strip():
            raise GoalsError("Value name must be non-empty")
        if status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid value status: {status}")
        if source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {source}")
        importance = _clamp_int(importance, "importance")
        if value_id is None:
            value_id = f"value-{uuid4().hex}"
        if not value_id:
            raise GoalsError("value_id must be non-empty")
        if self.get_value(value_id) is not None:
            raise GoalsError(f"Value already exists: {value_id}")
        now = _now()
        value = Value(
            value_id=value_id,
            name=name.strip(),
            description=description,
            importance=importance,
            source=source,
            created_at=now,
            updated_at=now,
            status=status,
        )
        self.state.execute(
            """
            INSERT INTO values_catalog (
                value_id, name, description, importance, source, status,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                value.value_id,
                value.name,
                value.description,
                value.importance,
                value.source,
                value.status,
                value.created_at,
                value.updated_at,
            ),
        )
        return value

    def get_value(self, value_id: str) -> Value | None:
        row = self.state.fetch_one(
            """
            SELECT value_id, name, description, importance, source, status,
                   created_at, updated_at
            FROM values_catalog
            WHERE value_id = ?
            """,
            (value_id,),
        )
        if row is None:
            return None
        return Value(
            value_id=row[0],
            name=row[1],
            description=row[2],
            importance=int(row[3]),
            source=row[4],
            status=row[5],
            created_at=row[6],
            updated_at=row[7],
        )

    def require_value(self, value_id: str) -> Value:
        value = self.get_value(value_id)
        if value is None:
            raise ValueNotFoundError(f"Unknown value: {value_id}")
        return value

    def list_values(self, *, status: str | None = "active") -> list[Value]:
        if status is not None and status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid value status: {status}")
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT value_id, name, description, importance, source, status,
                       created_at, updated_at
                FROM values_catalog
                ORDER BY importance DESC, name ASC, value_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT value_id, name, description, importance, source, status,
                       created_at, updated_at
                FROM values_catalog
                WHERE status = ?
                ORDER BY importance DESC, name ASC, value_id ASC
                """,
                (status,),
            )
        return [
            Value(
                value_id=row[0],
                name=row[1],
                description=row[2],
                importance=int(row[3]),
                source=row[4],
                status=row[5],
                created_at=row[6],
                updated_at=row[7],
            )
            for row in rows
        ]

    def update_value(
        self,
        value_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        importance: int | None = None,
        source: str | None = None,
        status: str | None = None,
    ) -> Value:
        value = self.require_value(value_id)
        new_name = value.name if name is None else name
        if not isinstance(new_name, str) or not new_name.strip():
            raise GoalsError("Value name must be non-empty")
        new_description = value.description if description is None else description
        new_importance = (
            value.importance
            if importance is None
            else _clamp_int(importance, "importance")
        )
        new_source = value.source if source is None else source
        if new_source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {new_source}")
        new_status = value.status if status is None else status
        if new_status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid value status: {new_status}")
        updated_at = _now()
        self.state.execute(
            """
            UPDATE values_catalog
            SET name = ?, description = ?, importance = ?, source = ?,
                status = ?, updated_at = ?
            WHERE value_id = ?
            """,
            (
                new_name.strip(),
                new_description,
                new_importance,
                new_source,
                new_status,
                updated_at,
                value_id,
            ),
        )
        return self.require_value(value_id)

    def delete_value(self, value_id: str) -> bool:
        self.require_value(value_id)
        self.state.execute(
            "DELETE FROM values_catalog WHERE value_id = ?",
            (value_id,),
        )
        return True

    def create_value_relationship(
        self,
        source_value_id: str,
        relationship_type: str,
        target_value_id: str,
        *,
        relationship_id: str | None = None,
    ) -> ValueRelationship:
        if relationship_type not in VALUE_RELATIONSHIP_TYPES:
            raise GoalsError(f"Invalid value relationship type: {relationship_type}")
        self.require_value(source_value_id)
        self.require_value(target_value_id)
        if source_value_id == target_value_id:
            raise GoalsError("A value cannot relate to itself")
        if relationship_id is None:
            relationship_id = f"valuerel-{uuid4().hex}"
        existing = self.state.fetch_one(
            """
            SELECT relationship_id FROM value_relationships
            WHERE source_value_id = ? AND relationship_type = ? AND target_value_id = ?
            """,
            (source_value_id, relationship_type, target_value_id),
        )
        if existing is not None:
            raise GoalsError("Duplicate value relationship already exists")
        created_at = _now()
        relationship = ValueRelationship(
            relationship_id=relationship_id,
            source_value_id=source_value_id,
            relationship_type=relationship_type,
            target_value_id=target_value_id,
            created_at=created_at,
        )
        self.state.execute(
            """
            INSERT INTO value_relationships (
                relationship_id, source_value_id, relationship_type,
                target_value_id, created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                relationship.relationship_id,
                relationship.source_value_id,
                relationship.relationship_type,
                relationship.target_value_id,
                relationship.created_at,
            ),
        )
        return relationship

    def list_value_relationships(
        self,
        value_id: str | None = None,
    ) -> list[ValueRelationship]:
        if value_id is None:
            rows = self.state.fetch_all(
                """
                SELECT relationship_id, source_value_id, relationship_type,
                       target_value_id, created_at
                FROM value_relationships
                ORDER BY created_at ASC, relationship_id ASC
                """
            )
        else:
            self.require_value(value_id)
            rows = self.state.fetch_all(
                """
                SELECT relationship_id, source_value_id, relationship_type,
                       target_value_id, created_at
                FROM value_relationships
                WHERE source_value_id = ? OR target_value_id = ?
                ORDER BY created_at ASC, relationship_id ASC
                """,
                (value_id, value_id),
            )
        return [
            ValueRelationship(
                relationship_id=row[0],
                source_value_id=row[1],
                relationship_type=row[2],
                target_value_id=row[3],
                created_at=row[4],
            )
            for row in rows
        ]


class MotivationStore:
    """Persistence for explicit motivation records."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS motivations (
                motivation_id TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                source TEXT NOT NULL,
                strength INTEGER NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_motivations_strength
            ON motivations (status, strength DESC)
            """
        )

    def create_motivation(
        self,
        description: str,
        *,
        source: str = "explicit",
        strength: int = 50,
        status: str = "active",
        motivation_id: str | None = None,
    ) -> Motivation:
        if not isinstance(description, str) or not description.strip():
            raise GoalsError("Motivation description must be non-empty")
        if source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {source}")
        if status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid motivation status: {status}")
        strength = _clamp_int(strength, "strength")
        if motivation_id is None:
            motivation_id = f"motivation-{uuid4().hex}"
        if not motivation_id:
            raise GoalsError("motivation_id must be non-empty")
        if self.get_motivation(motivation_id) is not None:
            raise GoalsError(f"Motivation already exists: {motivation_id}")
        now = _now()
        motivation = Motivation(
            motivation_id=motivation_id,
            description=description.strip(),
            source=source,
            strength=strength,
            created_at=now,
            updated_at=now,
            status=status,
        )
        self.state.execute(
            """
            INSERT INTO motivations (
                motivation_id, description, source, strength, status,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                motivation.motivation_id,
                motivation.description,
                motivation.source,
                motivation.strength,
                motivation.status,
                motivation.created_at,
                motivation.updated_at,
            ),
        )
        return motivation

    def get_motivation(self, motivation_id: str) -> Motivation | None:
        row = self.state.fetch_one(
            """
            SELECT motivation_id, description, source, strength, status,
                   created_at, updated_at
            FROM motivations
            WHERE motivation_id = ?
            """,
            (motivation_id,),
        )
        if row is None:
            return None
        return Motivation(
            motivation_id=row[0],
            description=row[1],
            source=row[2],
            strength=int(row[3]),
            status=row[4],
            created_at=row[5],
            updated_at=row[6],
        )

    def require_motivation(self, motivation_id: str) -> Motivation:
        motivation = self.get_motivation(motivation_id)
        if motivation is None:
            raise MotivationNotFoundError(f"Unknown motivation: {motivation_id}")
        return motivation

    def list_motivations(self, *, status: str | None = "active") -> list[Motivation]:
        if status is not None and status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid motivation status: {status}")
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT motivation_id, description, source, strength, status,
                       created_at, updated_at
                FROM motivations
                ORDER BY strength DESC, created_at ASC, motivation_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT motivation_id, description, source, strength, status,
                       created_at, updated_at
                FROM motivations
                WHERE status = ?
                ORDER BY strength DESC, created_at ASC, motivation_id ASC
                """,
                (status,),
            )
        return [
            Motivation(
                motivation_id=row[0],
                description=row[1],
                source=row[2],
                strength=int(row[3]),
                status=row[4],
                created_at=row[5],
                updated_at=row[6],
            )
            for row in rows
        ]

    def update_motivation(
        self,
        motivation_id: str,
        *,
        description: str | None = None,
        source: str | None = None,
        strength: int | None = None,
        status: str | None = None,
    ) -> Motivation:
        motivation = self.require_motivation(motivation_id)
        new_description = (
            motivation.description if description is None else description
        )
        if not isinstance(new_description, str) or not new_description.strip():
            raise GoalsError("Motivation description must be non-empty")
        new_source = motivation.source if source is None else source
        if new_source not in PROVENANCE_SOURCES:
            raise GoalsError(f"Invalid provenance source: {new_source}")
        new_strength = (
            motivation.strength if strength is None else _clamp_int(strength, "strength")
        )
        new_status = motivation.status if status is None else status
        if new_status not in GOAL_STATUSES:
            raise GoalsError(f"Invalid motivation status: {new_status}")
        updated_at = _now()
        self.state.execute(
            """
            UPDATE motivations
            SET description = ?, source = ?, strength = ?, status = ?, updated_at = ?
            WHERE motivation_id = ?
            """,
            (
                new_description.strip(),
                new_source,
                new_strength,
                new_status,
                updated_at,
                motivation_id,
            ),
        )
        return self.require_motivation(motivation_id)

    def delete_motivation(self, motivation_id: str) -> bool:
        self.require_motivation(motivation_id)
        self.state.execute(
            "DELETE FROM motivations WHERE motivation_id = ?",
            (motivation_id,),
        )
        return True


class GoalsService:
    """Orchestration for goals, values, motivations, and explicit links."""

    def __init__(
        self,
        goals: GoalStore,
        values: ValueStore,
        motivations: MotivationStore,
        *,
        important_value_threshold: int = 70,
        high_priority_threshold: int = 70,
    ) -> None:
        self.goals = goals
        self.values = values
        self.motivations = motivations
        self.important_value_threshold = important_value_threshold
        self.high_priority_threshold = high_priority_threshold

    def initialize(self) -> None:
        self.goals.initialize()
        self.values.initialize()
        self.motivations.initialize()
        self.goals.state.execute(
            """
            CREATE TABLE IF NOT EXISTS goal_values (
                goal_id TEXT NOT NULL,
                value_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (goal_id, value_id),
                FOREIGN KEY (goal_id) REFERENCES goals(goal_id) ON DELETE CASCADE,
                FOREIGN KEY (value_id)
                    REFERENCES values_catalog(value_id) ON DELETE CASCADE
            )
            """
        )
        self.goals.state.execute(
            """
            CREATE TABLE IF NOT EXISTS goal_motivations (
                goal_id TEXT NOT NULL,
                motivation_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (goal_id, motivation_id),
                FOREIGN KEY (goal_id) REFERENCES goals(goal_id) ON DELETE CASCADE,
                FOREIGN KEY (motivation_id)
                    REFERENCES motivations(motivation_id) ON DELETE CASCADE
            )
            """
        )

    # --- pass-through CRUD ---

    def create_goal(self, *args: Any, **kwargs: Any) -> Goal:
        return self.goals.create_goal(*args, **kwargs)

    def get_goal(self, goal_id: str) -> Goal | None:
        return self.goals.get_goal(goal_id)

    def update_goal(self, *args: Any, **kwargs: Any) -> Goal:
        return self.goals.update_goal(*args, **kwargs)

    def delete_goal(self, goal_id: str) -> bool:
        return self.goals.delete_goal(goal_id)

    def create_value(self, *args: Any, **kwargs: Any) -> Value:
        return self.values.create_value(*args, **kwargs)

    def get_value(self, value_id: str) -> Value | None:
        return self.values.get_value(value_id)

    def update_value(self, *args: Any, **kwargs: Any) -> Value:
        return self.values.update_value(*args, **kwargs)

    def delete_value(self, value_id: str) -> bool:
        return self.values.delete_value(value_id)

    def create_motivation(self, *args: Any, **kwargs: Any) -> Motivation:
        return self.motivations.create_motivation(*args, **kwargs)

    def get_motivation(self, motivation_id: str) -> Motivation | None:
        return self.motivations.get_motivation(motivation_id)

    def update_motivation(self, *args: Any, **kwargs: Any) -> Motivation:
        return self.motivations.update_motivation(*args, **kwargs)

    def delete_motivation(self, motivation_id: str) -> bool:
        return self.motivations.delete_motivation(motivation_id)

    def list_active_goals(self) -> list[Goal]:
        return self.goals.list_goals(status="active", order_by="priority")

    def list_high_priority_goals(self, threshold: int | None = None) -> list[Goal]:
        cut = (
            self.high_priority_threshold
            if threshold is None
            else _clamp_int(threshold, "threshold")
        )
        return [goal for goal in self.list_active_goals() if goal.priority >= cut]

    def list_important_values(self, threshold: int | None = None) -> list[Value]:
        cut = (
            self.important_value_threshold
            if threshold is None
            else _clamp_int(threshold, "threshold")
        )
        return [
            value
            for value in self.values.list_values(status="active")
            if value.importance >= cut
        ]

    def attach_value(self, goal_id: str, value_id: str) -> None:
        self.goals.require_goal(goal_id)
        self.values.require_value(value_id)
        existing = self.goals.state.fetch_one(
            """
            SELECT goal_id FROM goal_values
            WHERE goal_id = ? AND value_id = ?
            """,
            (goal_id, value_id),
        )
        if existing is not None:
            raise GoalsError("Goal/value link already exists")
        self.goals.state.execute(
            """
            INSERT INTO goal_values (goal_id, value_id, created_at)
            VALUES (?, ?, ?)
            """,
            (goal_id, value_id, _now()),
        )

    def detach_value(self, goal_id: str, value_id: str) -> bool:
        self.goals.require_goal(goal_id)
        self.values.require_value(value_id)
        row = self.goals.state.fetch_one(
            """
            SELECT goal_id FROM goal_values
            WHERE goal_id = ? AND value_id = ?
            """,
            (goal_id, value_id),
        )
        if row is None:
            return False
        self.goals.state.execute(
            "DELETE FROM goal_values WHERE goal_id = ? AND value_id = ?",
            (goal_id, value_id),
        )
        return True

    def attach_motivation(self, goal_id: str, motivation_id: str) -> None:
        self.goals.require_goal(goal_id)
        self.motivations.require_motivation(motivation_id)
        existing = self.goals.state.fetch_one(
            """
            SELECT goal_id FROM goal_motivations
            WHERE goal_id = ? AND motivation_id = ?
            """,
            (goal_id, motivation_id),
        )
        if existing is not None:
            raise GoalsError("Goal/motivation link already exists")
        self.goals.state.execute(
            """
            INSERT INTO goal_motivations (goal_id, motivation_id, created_at)
            VALUES (?, ?, ?)
            """,
            (goal_id, motivation_id, _now()),
        )

    def detach_motivation(self, goal_id: str, motivation_id: str) -> bool:
        self.goals.require_goal(goal_id)
        self.motivations.require_motivation(motivation_id)
        row = self.goals.state.fetch_one(
            """
            SELECT goal_id FROM goal_motivations
            WHERE goal_id = ? AND motivation_id = ?
            """,
            (goal_id, motivation_id),
        )
        if row is None:
            return False
        self.goals.state.execute(
            """
            DELETE FROM goal_motivations
            WHERE goal_id = ? AND motivation_id = ?
            """,
            (goal_id, motivation_id),
        )
        return True

    def list_goal_values(self, goal_id: str) -> list[Value]:
        self.goals.require_goal(goal_id)
        rows = self.goals.state.fetch_all(
            """
            SELECT v.value_id, v.name, v.description, v.importance, v.source,
                   v.status, v.created_at, v.updated_at
            FROM goal_values gv
            JOIN values_catalog v ON v.value_id = gv.value_id
            WHERE gv.goal_id = ?
            ORDER BY v.importance DESC, v.name ASC
            """,
            (goal_id,),
        )
        return [
            Value(
                value_id=row[0],
                name=row[1],
                description=row[2],
                importance=int(row[3]),
                source=row[4],
                status=row[5],
                created_at=row[6],
                updated_at=row[7],
            )
            for row in rows
        ]

    def list_goal_motivations(self, goal_id: str) -> list[Motivation]:
        self.goals.require_goal(goal_id)
        rows = self.goals.state.fetch_all(
            """
            SELECT m.motivation_id, m.description, m.source, m.strength, m.status,
                   m.created_at, m.updated_at
            FROM goal_motivations gm
            JOIN motivations m ON m.motivation_id = gm.motivation_id
            WHERE gm.goal_id = ?
            ORDER BY m.strength DESC, m.created_at ASC
            """,
            (goal_id,),
        )
        return [
            Motivation(
                motivation_id=row[0],
                description=row[1],
                source=row[2],
                strength=int(row[3]),
                status=row[4],
                created_at=row[5],
                updated_at=row[6],
            )
            for row in rows
        ]

    def list_goals_for_value(self, value_id: str) -> list[Goal]:
        self.values.require_value(value_id)
        rows = self.goals.state.fetch_all(
            """
            SELECT g.goal_id
            FROM goal_values gv
            JOIN goals g ON g.goal_id = gv.goal_id
            WHERE gv.value_id = ?
            ORDER BY g.priority DESC, g.goal_id ASC
            """,
            (value_id,),
        )
        return [self.goals.require_goal(row[0]) for row in rows]

    def detect_conflicts(self) -> list[str]:
        conflicts: list[str] = []
        for relationship in self.goals.list_goal_relationships():
            if relationship.relationship_type == "conflicts_with":
                source = self.goals.require_goal(relationship.source_goal_id)
                target = self.goals.require_goal(relationship.target_goal_id)
                conflicts.append(
                    f"Goal '{source.name}' conflicts_with goal '{target.name}'"
                )
        for relationship in self.values.list_value_relationships():
            if relationship.relationship_type != "conflicts_with":
                continue
            # Goals aligned to both conflicting values.
            left_goals = {
                goal.goal_id for goal in self.list_goals_for_value(relationship.source_value_id)
            }
            right_goals = {
                goal.goal_id for goal in self.list_goals_for_value(relationship.target_value_id)
            }
            shared = sorted(left_goals & right_goals)
            if not shared:
                left = self.values.require_value(relationship.source_value_id)
                right = self.values.require_value(relationship.target_value_id)
                conflicts.append(
                    f"Value '{left.name}' conflicts_with value '{right.name}'"
                )
                continue
            left = self.values.require_value(relationship.source_value_id)
            right = self.values.require_value(relationship.target_value_id)
            for goal_id in shared:
                goal = self.goals.require_goal(goal_id)
                conflicts.append(
                    f"Goal '{goal.name}' aligns with conflicting values "
                    f"'{left.name}' and '{right.name}'"
                )
        return conflicts

    def relevant_goals(
        self,
        *,
        active_entity_ids: set[str] | None = None,
        current_focus: str | None = None,
        requested_goal_ids: list[str] | None = None,
    ) -> list[Goal]:
        """Deterministic relevance: active + explicit links/focus/request/upcoming."""
        active_entity_ids = active_entity_ids or set()
        requested = set(requested_goal_ids or [])
        relevant: list[Goal] = []
        for goal in self.list_active_goals():
            if goal.goal_id in requested:
                relevant.append(goal)
                continue
            if any(entity_id in active_entity_ids for entity_id in goal.related_entity_ids):
                relevant.append(goal)
                continue
            if (
                current_focus
                and goal.related_focus
                and goal.related_focus.lower() in current_focus.lower()
            ):
                relevant.append(goal)
                continue
            if goal.temporal_class == "upcoming" and goal.target_date:
                relevant.append(goal)
                continue
            if goal.temporal_class == "current":
                relevant.append(goal)
                continue
        # Deterministic order by priority.
        relevant.sort(key=lambda item: (-item.priority, item.goal_id))
        return relevant

    def relevant_motivations_for_goals(self, goals: list[Goal]) -> list[Motivation]:
        seen: set[str] = set()
        motivations: list[Motivation] = []
        for goal in goals:
            for motivation in self.list_goal_motivations(goal.goal_id):
                if motivation.motivation_id in seen:
                    continue
                seen.add(motivation.motivation_id)
                motivations.append(motivation)
        motivations.sort(key=lambda item: (-item.strength, item.motivation_id))
        return motivations

    def explain_goal(self, goal_id: str) -> dict[str, Any]:
        goal = self.goals.require_goal(goal_id)
        motivations = self.list_goal_motivations(goal_id)
        values = self.list_goal_values(goal_id)
        relationships = self.goals.list_goal_relationships(goal_id)
        return {
            "goal": goal.to_dict(),
            "motivations": [item.to_dict() for item in motivations],
            "values": [item.to_dict() for item in values],
            "relationships": [item.to_dict() for item in relationships],
            "why_important": (
                [item.description for item in motivations]
                if motivations
                else ["No motivation is currently recorded."]
            ),
            "source": goal.source,
            "progress": goal.progress,
            "priority": goal.priority,
            "conflicts": [
                item.to_dict()
                for item in relationships
                if item.relationship_type == "conflicts_with"
            ],
        }

    def explain_value(self, value_id: str) -> dict[str, Any]:
        value = self.values.require_value(value_id)
        goals = self.list_goals_for_value(value_id)
        return {
            "value": value.to_dict(),
            "supported_goals": [goal.to_dict() for goal in goals],
            "summary": (
                [goal.name for goal in goals]
                if goals
                else ["No associated goal is currently recorded."]
            ),
        }
