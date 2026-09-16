from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES


INPUT_TYPES = frozenset({"text"})
OUTPUT_TYPES = frozenset({"text"})
OUTPUT_STATUSES = frozenset({"created", "rendered", "delivered", "failed"})
EVENT_TYPES = frozenset(
    {
        "session_started",
        "input_received",
        "input_normalized",
        "conversation_message_created",
        "response_created",
        "output_rendered",
        "output_delivered",
        "output_failed",
        "session_paused",
        "session_resumed",
        "session_ended",
        "interaction_failed",
    }
)


class PerceptionError(ValueError):
    """Raised for invalid perception operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_metadata(metadata: dict[str, str] | None) -> dict[str, str]:
    if metadata is None:
        return {}
    if not isinstance(metadata, dict):
        raise PerceptionError("metadata must be a dict")
    cleaned: dict[str, str] = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise PerceptionError("metadata keys and values must be strings")
        cleaned[key] = value
    return cleaned


@dataclass(frozen=True)
class PerceptionInput:
    input_id: str
    interface_id: str
    session_id: str
    conversation_id: str | None
    content: str
    input_type: str
    source: str
    received_at: str
    correlation_id: str
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PerceptionOutput:
    output_id: str
    interface_id: str
    session_id: str
    conversation_id: str | None
    content: str
    output_type: str
    status: str
    created_at: str
    rendered_at: str | None
    delivered_at: str | None
    correlation_id: str
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PerceptionEvent:
    event_id: str
    session_id: str
    interface_id: str
    event_type: str
    correlation_id: str
    payload: dict[str, str]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PerceptionStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS perception_inputs (
                input_id TEXT PRIMARY KEY,
                interface_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                conversation_id TEXT,
                content TEXT NOT NULL,
                input_type TEXT NOT NULL,
                source TEXT NOT NULL,
                received_at TEXT NOT NULL,
                correlation_id TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS perception_outputs (
                output_id TEXT PRIMARY KEY,
                interface_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                conversation_id TEXT,
                content TEXT NOT NULL,
                output_type TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                rendered_at TEXT,
                delivered_at TEXT,
                correlation_id TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS perception_events (
                event_id TEXT PRIMARY KEY,
                interface_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                correlation_id TEXT NOT NULL,
                payload TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """
        )
        for table, cols in (
            ("perception_inputs", ("session_id", "conversation_id", "correlation_id", "interface_id")),
            ("perception_outputs", ("session_id", "conversation_id", "correlation_id", "interface_id")),
            ("perception_events", ("session_id", "correlation_id", "interface_id", "created_at")),
        ):
            for col in cols:
                self.state.execute(
                    f"CREATE INDEX IF NOT EXISTS idx_{table}_{col} ON {table} ({col})"
                )

    def create_input(self, perception_input: PerceptionInput) -> PerceptionInput:
        if self.get_input(perception_input.input_id) is not None:
            raise PerceptionError(f"Input already exists: {perception_input.input_id}")
        self.state.execute(
            """
            INSERT INTO perception_inputs (
                input_id, interface_id, session_id, conversation_id, content,
                input_type, source, received_at, correlation_id, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                perception_input.input_id,
                perception_input.interface_id,
                perception_input.session_id,
                perception_input.conversation_id,
                perception_input.content,
                perception_input.input_type,
                perception_input.source,
                perception_input.received_at,
                perception_input.correlation_id,
                json.dumps(perception_input.metadata),
            ),
        )
        return perception_input

    def get_input(self, input_id: str) -> PerceptionInput | None:
        row = self.state.fetch_one(
            """
            SELECT input_id, interface_id, session_id, conversation_id, content,
                   input_type, source, received_at, correlation_id, metadata
            FROM perception_inputs WHERE input_id = ?
            """,
            (input_id,),
        )
        if row is None:
            return None
        return PerceptionInput(
            input_id=row[0],
            interface_id=row[1],
            session_id=row[2],
            conversation_id=row[3],
            content=row[4],
            input_type=row[5],
            source=row[6],
            received_at=row[7],
            correlation_id=row[8],
            metadata=json.loads(row[9] or "{}"),
        )

    def list_inputs(
        self,
        *,
        session_id: str | None = None,
        limit: int | None = None,
    ) -> list[PerceptionInput]:
        query = """
            SELECT input_id, interface_id, session_id, conversation_id, content,
                   input_type, source, received_at, correlation_id, metadata
            FROM perception_inputs
        """
        params: list[Any] = []
        if session_id is not None:
            query += " WHERE session_id = ?"
            params.append(session_id)
        query += " ORDER BY received_at DESC, input_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [
            PerceptionInput(
                input_id=row[0],
                interface_id=row[1],
                session_id=row[2],
                conversation_id=row[3],
                content=row[4],
                input_type=row[5],
                source=row[6],
                received_at=row[7],
                correlation_id=row[8],
                metadata=json.loads(row[9] or "{}"),
            )
            for row in rows
        ]

    def create_output(self, perception_output: PerceptionOutput) -> PerceptionOutput:
        if self.get_output(perception_output.output_id) is not None:
            raise PerceptionError(f"Output already exists: {perception_output.output_id}")
        self.state.execute(
            """
            INSERT INTO perception_outputs (
                output_id, interface_id, session_id, conversation_id, content,
                output_type, status, created_at, rendered_at, delivered_at,
                correlation_id, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                perception_output.output_id,
                perception_output.interface_id,
                perception_output.session_id,
                perception_output.conversation_id,
                perception_output.content,
                perception_output.output_type,
                perception_output.status,
                perception_output.created_at,
                perception_output.rendered_at,
                perception_output.delivered_at,
                perception_output.correlation_id,
                json.dumps(perception_output.metadata),
            ),
        )
        return perception_output

    def get_output(self, output_id: str) -> PerceptionOutput | None:
        row = self.state.fetch_one(
            """
            SELECT output_id, interface_id, session_id, conversation_id, content,
                   output_type, status, created_at, rendered_at, delivered_at,
                   correlation_id, metadata
            FROM perception_outputs WHERE output_id = ?
            """,
            (output_id,),
        )
        if row is None:
            return None
        return self._row_to_output(row)

    def update_output_status(
        self,
        output_id: str,
        status: str,
        *,
        rendered_at: str | None = None,
        delivered_at: str | None = None,
        content: str | None = None,
    ) -> PerceptionOutput:
        current = self.get_output(output_id)
        if current is None:
            raise PerceptionError(f"Unknown output: {output_id}")
        if status not in OUTPUT_STATUSES:
            raise PerceptionError(f"Invalid output status: {status}")
        self.state.execute(
            """
            UPDATE perception_outputs SET
                status=?, rendered_at=?, delivered_at=?, content=?
            WHERE output_id=?
            """,
            (
                status,
                rendered_at if rendered_at is not None else current.rendered_at,
                delivered_at if delivered_at is not None else current.delivered_at,
                content if content is not None else current.content,
                output_id,
            ),
        )
        updated = self.get_output(output_id)
        assert updated is not None
        return updated

    def list_outputs(
        self,
        *,
        session_id: str | None = None,
        limit: int | None = None,
    ) -> list[PerceptionOutput]:
        query = """
            SELECT output_id, interface_id, session_id, conversation_id, content,
                   output_type, status, created_at, rendered_at, delivered_at,
                   correlation_id, metadata
            FROM perception_outputs
        """
        params: list[Any] = []
        if session_id is not None:
            query += " WHERE session_id = ?"
            params.append(session_id)
        query += " ORDER BY created_at DESC, output_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_output(row) for row in rows]

    def add_event(self, event: PerceptionEvent) -> PerceptionEvent:
        if event.event_type not in EVENT_TYPES:
            raise PerceptionError(f"Invalid event_type: {event.event_type}")
        self.state.execute(
            """
            INSERT INTO perception_events (
                event_id, interface_id, session_id, event_type,
                correlation_id, payload, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.interface_id,
                event.session_id,
                event.event_type,
                event.correlation_id,
                json.dumps(event.payload),
                event.created_at,
            ),
        )
        return event

    def list_events(
        self,
        *,
        session_id: str | None = None,
        correlation_id: str | None = None,
        limit: int | None = None,
    ) -> list[PerceptionEvent]:
        clauses: list[str] = []
        params: list[Any] = []
        if session_id is not None:
            clauses.append("session_id = ?")
            params.append(session_id)
        if correlation_id is not None:
            clauses.append("correlation_id = ?")
            params.append(correlation_id)
        query = """
            SELECT event_id, interface_id, session_id, event_type,
                   correlation_id, payload, created_at
            FROM perception_events
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at ASC, event_id ASC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [
            PerceptionEvent(
                event_id=row[0],
                interface_id=row[1],
                session_id=row[2],
                event_type=row[3],
                correlation_id=row[4],
                payload=json.loads(row[5] or "{}"),
                created_at=row[6],
            )
            for row in rows
        ]

    def _row_to_output(self, row: tuple[Any, ...]) -> PerceptionOutput:
        return PerceptionOutput(
            output_id=row[0],
            interface_id=row[1],
            session_id=row[2],
            conversation_id=row[3],
            content=row[4],
            output_type=row[5],
            status=row[6],
            created_at=row[7],
            rendered_at=row[8],
            delivered_at=row[9],
            correlation_id=row[10],
            metadata=json.loads(row[11] or "{}"),
        )


class PerceptionService:
    """Normalize and persist perception inputs/outputs/events."""

    def __init__(self, state: SandyState, *, event_limit: int = 50) -> None:
        self.state = state
        self.store = PerceptionStore(state)
        self.event_limit = max(1, event_limit)

    def initialize(self) -> None:
        self.store.initialize()

    def normalize_text_input(
        self,
        *,
        interface_id: str,
        session_id: str,
        content: str,
        conversation_id: str | None = None,
        source: str = "explicit",
        correlation_id: str | None = None,
        metadata: dict[str, str] | None = None,
        input_id: str | None = None,
    ) -> PerceptionInput:
        if not isinstance(content, str) or not content.strip():
            raise PerceptionError("Input must contain usable text")
        if source not in PROVENANCE_SOURCES and source not in {"user", "test", "cli"}:
            raise PerceptionError(f"Invalid source: {source}")
        if correlation_id is None:
            correlation_id = f"corr-{uuid4().hex}"
        if not correlation_id.strip():
            raise PerceptionError("correlation_id must be non-empty")
        if input_id is None:
            input_id = f"input-{uuid4().hex}"
        perception_input = PerceptionInput(
            input_id=input_id,
            interface_id=interface_id,
            session_id=session_id,
            conversation_id=conversation_id,
            content=content.strip(),
            input_type="text",
            source=source,
            received_at=_now(),
            correlation_id=correlation_id,
            metadata=_safe_metadata(metadata),
        )
        self.store.create_input(perception_input)
        self.record_event(
            interface_id=interface_id,
            session_id=session_id,
            event_type="input_received",
            correlation_id=correlation_id,
            payload={"input_id": input_id},
        )
        self.record_event(
            interface_id=interface_id,
            session_id=session_id,
            event_type="input_normalized",
            correlation_id=correlation_id,
            payload={"input_id": input_id, "input_type": "text"},
        )
        return perception_input

    def create_output(
        self,
        *,
        interface_id: str,
        session_id: str,
        content: str,
        correlation_id: str,
        conversation_id: str | None = None,
        metadata: dict[str, str] | None = None,
        output_id: str | None = None,
    ) -> PerceptionOutput:
        if not isinstance(content, str) or not content.strip():
            raise PerceptionError("Output content must be non-empty")
        if not correlation_id.strip():
            raise PerceptionError("correlation_id must be non-empty")
        if output_id is None:
            output_id = f"output-{uuid4().hex}"
        now = _now()
        perception_output = PerceptionOutput(
            output_id=output_id,
            interface_id=interface_id,
            session_id=session_id,
            conversation_id=conversation_id,
            content=content.strip(),
            output_type="text",
            status="created",
            created_at=now,
            rendered_at=None,
            delivered_at=None,
            correlation_id=correlation_id,
            metadata=_safe_metadata(metadata),
        )
        self.store.create_output(perception_output)
        self.record_event(
            interface_id=interface_id,
            session_id=session_id,
            event_type="response_created",
            correlation_id=correlation_id,
            payload={"output_id": output_id},
        )
        return perception_output

    def mark_rendered(self, output_id: str, rendered_content: str) -> PerceptionOutput:
        now = _now()
        updated = self.store.update_output_status(
            output_id,
            "rendered",
            rendered_at=now,
            content=rendered_content,
        )
        self.record_event(
            interface_id=updated.interface_id,
            session_id=updated.session_id,
            event_type="output_rendered",
            correlation_id=updated.correlation_id,
            payload={"output_id": output_id},
        )
        return updated

    def mark_delivered(self, output_id: str) -> PerceptionOutput:
        now = _now()
        updated = self.store.update_output_status(
            output_id,
            "delivered",
            delivered_at=now,
        )
        self.record_event(
            interface_id=updated.interface_id,
            session_id=updated.session_id,
            event_type="output_delivered",
            correlation_id=updated.correlation_id,
            payload={"output_id": output_id},
        )
        return updated

    def mark_output_failed(self, output_id: str, reason: str) -> PerceptionOutput:
        updated = self.store.update_output_status(output_id, "failed")
        self.record_event(
            interface_id=updated.interface_id,
            session_id=updated.session_id,
            event_type="output_failed",
            correlation_id=updated.correlation_id,
            payload={"output_id": output_id, "reason": reason[:200]},
        )
        return updated

    def record_event(
        self,
        *,
        interface_id: str,
        session_id: str,
        event_type: str,
        correlation_id: str,
        payload: dict[str, str] | None = None,
        event_id: str | None = None,
    ) -> PerceptionEvent:
        if event_id is None:
            event_id = f"pevent-{uuid4().hex}"
        event = PerceptionEvent(
            event_id=event_id,
            session_id=session_id,
            interface_id=interface_id,
            event_type=event_type,
            correlation_id=correlation_id,
            payload=_safe_metadata(payload),
            created_at=_now(),
        )
        return self.store.add_event(event)

    def get_input(self, input_id: str) -> PerceptionInput | None:
        return self.store.get_input(input_id)

    def list_inputs(self, **kwargs: Any) -> list[PerceptionInput]:
        return self.store.list_inputs(**kwargs)

    def get_output(self, output_id: str) -> PerceptionOutput | None:
        return self.store.get_output(output_id)

    def list_outputs(self, **kwargs: Any) -> list[PerceptionOutput]:
        return self.store.list_outputs(**kwargs)

    def list_events(self, **kwargs: Any) -> list[PerceptionEvent]:
        return self.store.list_events(**kwargs)

    def get_events_by_correlation_id(
        self, correlation_id: str
    ) -> list[PerceptionEvent]:
        return self.store.list_events(correlation_id=correlation_id)

    def context_slice(
        self,
        *,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        latest_input = None
        if session_id is not None:
            inputs = self.store.list_inputs(session_id=session_id, limit=1)
            latest_input = inputs[0] if inputs else None
        return {
            "perception_input": latest_input,
            "recent_perception_events": self.store.list_events(
                session_id=session_id, limit=self.event_limit
            )
            if session_id
            else self.store.list_events(limit=self.event_limit),
        }
