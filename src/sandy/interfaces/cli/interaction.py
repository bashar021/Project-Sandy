from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from src.sandy.cognition.context.conversation_service import ConversationService
from src.sandy.perception.text.perception import (
    PerceptionError,
    PerceptionInput,
    PerceptionOutput,
    PerceptionService,
)
from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES
from src.sandy.cognition.interaction import (
    classify_interaction,
    InteractionIntent,
    normalize_interaction,
    route_interaction,
    select_response_mode,
)


INTERFACE_TYPES = frozenset({"cli", "text", "test"})
INTERFACE_STATUSES = frozenset({"active", "disabled", "archived"})
SESSION_STATUSES = frozenset({"active", "paused", "ended", "failed"})
INTERACTION_STATUSES = frozenset({"received", "processed", "responded", "failed"})
DEFAULT_TEXT_INTERFACE_ID = "interface-text"

SESSION_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"paused", "ended", "failed"}),
    "paused": frozenset({"active", "ended", "failed"}),
    "ended": frozenset(),
    "failed": frozenset(),
}


class InterfaceError(ValueError):
    """Raised for invalid interface/session operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


PRIVILEGE_METADATA_KEYS = frozenset(
    {
        "principal_type",
        "trust_level",
        "principal_id",
        "role",
        "is_system",
        "permissions",
        "approval",
    }
)


def _safe_metadata(metadata: dict[str, str] | None) -> dict[str, str]:
    if metadata is None:
        return {}
    if not isinstance(metadata, dict):
        raise InterfaceError("metadata must be a dict")
    cleaned: dict[str, str] = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise InterfaceError("metadata keys and values must be strings")
        # External metadata cannot redefine authorization identity.
        if key in PRIVILEGE_METADATA_KEYS:
            continue
        cleaned[key] = value
    return cleaned


@dataclass(frozen=True)
class InterfaceDefinition:
    interface_id: str
    name: str
    interface_type: str
    description: str
    status: str
    version: str
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionSession:
    session_id: str
    interface_id: str
    conversation_id: str | None
    status: str
    started_at: str
    last_activity_at: str
    ended_at: str | None
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionResult:
    interaction_id: str
    correlation_id: str
    session_id: str
    conversation_id: str | None
    input: PerceptionInput
    output: PerceptionOutput | None
    rendered_text: str | None
    status: str
    error: str | None
    created_at: str
    # Only canonical final conversation content is eligible for spoken output.
    # Phase-5 presentation overrides may differ from the persisted assistant
    # message, so they intentionally remain text-only until that lifecycle has
    # an explicit canonical persistence contract.
    speech_safe_text: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["input"] = self.input.to_dict()
        payload["output"] = self.output.to_dict() if self.output else None
        return payload


class InputAdapter(Protocol):
    def receive(self, raw_input: object) -> str:
        """Translate external input into text for perception."""


class OutputAdapter(Protocol):
    def render(self, output: PerceptionOutput) -> str:
        """Translate PerceptionOutput into external text."""


class TextInputAdapter:
    """Deterministic text input adapter."""

    def receive(self, raw_input: object) -> str:
        if not isinstance(raw_input, str):
            raise InterfaceError("TextInputAdapter expects a string")
        if not raw_input.strip():
            raise InterfaceError("Input must contain usable text")
        return raw_input.strip()


class TextOutputAdapter:
    """Deterministic text output adapter."""

    def render(self, output: PerceptionOutput) -> str:
        if output.output_type != "text":
            raise InterfaceError("TextOutputAdapter only supports text outputs")
        if not output.content.strip():
            raise InterfaceError("Cannot render empty output")
        return output.content


class InterfaceStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS interfaces (
                interface_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                interface_type TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                version TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_interfaces_status
            ON interfaces (status)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS interaction_sessions (
                session_id TEXT PRIMARY KEY,
                interface_id TEXT NOT NULL,
                conversation_id TEXT,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                last_activity_at TEXT NOT NULL,
                ended_at TEXT,
                metadata TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY (interface_id) REFERENCES interfaces(interface_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_interface
            ON interaction_sessions (interface_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_conversation
            ON interaction_sessions (conversation_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_status
            ON interaction_sessions (status)
            """
        )

    def create_interface(
        self,
        interface_id: str,
        name: str,
        interface_type: str,
        *,
        description: str = "",
        status: str = "active",
        version: str = "1.0",
        source: str = "system",
    ) -> InterfaceDefinition:
        if not interface_id.strip():
            raise InterfaceError("interface_id must be non-empty")
        if self.get_interface(interface_id) is not None:
            raise InterfaceError(f"Interface already exists: {interface_id}")
        if interface_type not in INTERFACE_TYPES:
            raise InterfaceError(f"Invalid interface_type: {interface_type}")
        if status not in INTERFACE_STATUSES:
            raise InterfaceError(f"Invalid status: {status}")
        if source not in PROVENANCE_SOURCES and source not in {"builtin", "test"}:
            raise InterfaceError(f"Invalid source: {source}")
        if not name.strip() or not version.strip():
            raise InterfaceError("name and version must be non-empty")
        now = _now()
        interface = InterfaceDefinition(
            interface_id=interface_id.strip(),
            name=name.strip(),
            interface_type=interface_type,
            description=description,
            status=status,
            version=version.strip(),
            source=source,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO interfaces (
                interface_id, name, interface_type, description, status,
                version, source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                interface.interface_id,
                interface.name,
                interface.interface_type,
                interface.description,
                interface.status,
                interface.version,
                interface.source,
                interface.created_at,
                interface.updated_at,
            ),
        )
        return interface

    def get_interface(self, interface_id: str) -> InterfaceDefinition | None:
        row = self.state.fetch_one(
            """
            SELECT interface_id, name, interface_type, description, status,
                   version, source, created_at, updated_at
            FROM interfaces WHERE interface_id = ?
            """,
            (interface_id,),
        )
        if row is None:
            return None
        return InterfaceDefinition(
            interface_id=row[0],
            name=row[1],
            interface_type=row[2],
            description=row[3],
            status=row[4],
            version=row[5],
            source=row[6],
            created_at=row[7],
            updated_at=row[8],
        )

    def list_interfaces(
        self, *, status: str | None = None
    ) -> list[InterfaceDefinition]:
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT interface_id, name, interface_type, description, status,
                       version, source, created_at, updated_at
                FROM interfaces ORDER BY interface_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT interface_id, name, interface_type, description, status,
                       version, source, created_at, updated_at
                FROM interfaces WHERE status = ?
                ORDER BY interface_id ASC
                """,
                (status,),
            )
        return [
            InterfaceDefinition(
                interface_id=row[0],
                name=row[1],
                interface_type=row[2],
                description=row[3],
                status=row[4],
                version=row[5],
                source=row[6],
                created_at=row[7],
                updated_at=row[8],
            )
            for row in rows
        ]

    def set_status(self, interface_id: str, status: str) -> InterfaceDefinition:
        current = self.get_interface(interface_id)
        if current is None:
            raise InterfaceError(f"Unknown interface: {interface_id}")
        if status not in INTERFACE_STATUSES:
            raise InterfaceError(f"Invalid status: {status}")
        now = _now()
        self.state.execute(
            """
            UPDATE interfaces SET status=?, updated_at=? WHERE interface_id=?
            """,
            (status, now, interface_id),
        )
        updated = self.get_interface(interface_id)
        assert updated is not None
        return updated

    def create_session(
        self,
        interface_id: str,
        *,
        conversation_id: str | None = None,
        metadata: dict[str, str] | None = None,
        session_id: str | None = None,
    ) -> InteractionSession:
        interface = self.get_interface(interface_id)
        if interface is None:
            raise InterfaceError(f"Unknown interface: {interface_id}")
        if interface.status != "active":
            raise InterfaceError(f"Interface is not active: {interface.status}")
        if session_id is None:
            session_id = f"session-{uuid4().hex}"
        if self.get_session(session_id) is not None:
            raise InterfaceError(f"Session already exists: {session_id}")
        now = _now()
        session = InteractionSession(
            session_id=session_id,
            interface_id=interface_id,
            conversation_id=conversation_id,
            status="active",
            started_at=now,
            last_activity_at=now,
            ended_at=None,
            metadata=_safe_metadata(metadata),
        )
        self.state.execute(
            """
            INSERT INTO interaction_sessions (
                session_id, interface_id, conversation_id, status,
                started_at, last_activity_at, ended_at, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session.session_id,
                session.interface_id,
                session.conversation_id,
                session.status,
                session.started_at,
                session.last_activity_at,
                session.ended_at,
                json.dumps(session.metadata),
            ),
        )
        return session

    def get_session(self, session_id: str) -> InteractionSession | None:
        row = self.state.fetch_one(
            """
            SELECT session_id, interface_id, conversation_id, status,
                   started_at, last_activity_at, ended_at, metadata
            FROM interaction_sessions WHERE session_id = ?
            """,
            (session_id,),
        )
        if row is None:
            return None
        return InteractionSession(
            session_id=row[0],
            interface_id=row[1],
            conversation_id=row[2],
            status=row[3],
            started_at=row[4],
            last_activity_at=row[5],
            ended_at=row[6],
            metadata=json.loads(row[7] or "{}"),
        )

    def list_sessions(
        self,
        *,
        interface_id: str | None = None,
        status: str | None = None,
        limit: int | None = None,
    ) -> list[InteractionSession]:
        clauses: list[str] = []
        params: list[Any] = []
        if interface_id is not None:
            clauses.append("interface_id = ?")
            params.append(interface_id)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        query = """
            SELECT session_id, interface_id, conversation_id, status,
                   started_at, last_activity_at, ended_at, metadata
            FROM interaction_sessions
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY started_at DESC, session_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [
            InteractionSession(
                session_id=row[0],
                interface_id=row[1],
                conversation_id=row[2],
                status=row[3],
                started_at=row[4],
                last_activity_at=row[5],
                ended_at=row[6],
                metadata=json.loads(row[7] or "{}"),
            )
            for row in rows
        ]

    def update_session(
        self,
        session_id: str,
        *,
        status: str | None = None,
        conversation_id: str | None = None,
        touch: bool = True,
        ended_at: str | None = None,
    ) -> InteractionSession:
        session = self.get_session(session_id)
        if session is None:
            raise InterfaceError(f"Unknown session: {session_id}")
        new_status = status if status is not None else session.status
        if status is not None:
            if new_status not in SESSION_STATUSES:
                raise InterfaceError(f"Invalid session status: {new_status}")
            allowed = SESSION_TRANSITIONS.get(session.status, frozenset())
            if new_status != session.status and new_status not in allowed:
                raise InterfaceError(
                    f"Illegal session transition: {session.status} → {new_status}"
                )
        now = _now()
        last_activity = now if touch else session.last_activity_at
        next_ended = ended_at
        if next_ended is None and new_status in {"ended", "failed"}:
            next_ended = now
        if new_status not in {"ended", "failed"}:
            next_ended = None if status is not None else session.ended_at
        next_conversation = (
            conversation_id
            if conversation_id is not None
            else session.conversation_id
        )
        self.state.execute(
            """
            UPDATE interaction_sessions SET
                status=?, conversation_id=?, last_activity_at=?, ended_at=?
            WHERE session_id=?
            """,
            (new_status, next_conversation, last_activity, next_ended, session_id),
        )
        updated = self.get_session(session_id)
        assert updated is not None
        return updated


class InterfaceService:
    """Interface registry and session lifecycle."""

    def __init__(
        self,
        state: SandyState,
        perception: PerceptionService,
        *,
        default_interface_id: str = DEFAULT_TEXT_INTERFACE_ID,
    ) -> None:
        self.state = state
        self.store = InterfaceStore(state)
        self.perception = perception
        self.default_interface_id = default_interface_id

    def initialize(self) -> None:
        self.store.initialize()
        if self.store.get_interface(self.default_interface_id) is None:
            self.store.create_interface(
                self.default_interface_id,
                "Sandy Text Interface",
                "text",
                description="Built-in Phase 1 text interface",
                status="active",
                version="1.0",
                source="system",
            )

    def create_interface(self, *args: Any, **kwargs: Any) -> InterfaceDefinition:
        return self.store.create_interface(*args, **kwargs)

    def list_interfaces(self, **kwargs: Any) -> list[InterfaceDefinition]:
        return self.store.list_interfaces(**kwargs)

    def get_interface(self, interface_id: str) -> InterfaceDefinition | None:
        return self.store.get_interface(interface_id)

    def inspect_interface(self, interface_id: str) -> dict[str, Any]:
        interface = self.store.get_interface(interface_id)
        if interface is None:
            raise InterfaceError(f"Unknown interface: {interface_id}")
        sessions = self.store.list_sessions(interface_id=interface_id, limit=10)
        return {
            "interface": interface.to_dict(),
            "recent_sessions": [item.to_dict() for item in sessions],
            "note": "Interface is a channel, not a conversation.",
        }

    def disable_interface(self, interface_id: str) -> InterfaceDefinition:
        return self.store.set_status(interface_id, "disabled")

    def enable_interface(self, interface_id: str) -> InterfaceDefinition:
        return self.store.set_status(interface_id, "active")

    def create_session(self, *args: Any, **kwargs: Any) -> InteractionSession:
        session = self.store.create_session(*args, **kwargs)
        self.perception.record_event(
            interface_id=session.interface_id,
            session_id=session.session_id,
            event_type="session_started",
            correlation_id=f"corr-session-{session.session_id}",
            payload={"session_id": session.session_id},
        )
        return session

    def get_session(self, session_id: str) -> InteractionSession | None:
        return self.store.get_session(session_id)

    def list_sessions(self, **kwargs: Any) -> list[InteractionSession]:
        return self.store.list_sessions(**kwargs)

    def pause_session(self, session_id: str) -> InteractionSession:
        session = self.store.update_session(session_id, status="paused")
        self.perception.record_event(
            interface_id=session.interface_id,
            session_id=session.session_id,
            event_type="session_paused",
            correlation_id=f"corr-session-{session.session_id}",
            payload={"session_id": session.session_id},
        )
        return session

    def resume_session(self, session_id: str) -> InteractionSession:
        session = self.store.update_session(session_id, status="active")
        self.perception.record_event(
            interface_id=session.interface_id,
            session_id=session.session_id,
            event_type="session_resumed",
            correlation_id=f"corr-session-{session.session_id}",
            payload={"session_id": session.session_id},
        )
        return session

    def end_session(self, session_id: str) -> InteractionSession:
        session = self.store.update_session(session_id, status="ended")
        self.perception.record_event(
            interface_id=session.interface_id,
            session_id=session.session_id,
            event_type="session_ended",
            correlation_id=f"corr-session-{session.session_id}",
            payload={"session_id": session.session_id},
        )
        return session

    def explain_interface(self, interface_id: str) -> dict[str, Any]:
        return self.inspect_interface(interface_id)

    def explain_session(self, session_id: str) -> dict[str, Any]:
        session = self.store.get_session(session_id)
        if session is None:
            raise InterfaceError(f"Unknown session: {session_id}")
        interface = self.store.get_interface(session.interface_id)
        events = self.perception.list_events(session_id=session_id)
        return {
            "session": session.to_dict(),
            "interface": interface.to_dict() if interface else None,
            "events": [item.to_dict() for item in events],
            "note": "Session creation does not create memory, goals, or relationship facts.",
        }

    def context_slice(
        self, *, session_id: str | None = None
    ) -> dict[str, Any]:
        session = self.store.get_session(session_id) if session_id else None
        interface = (
            self.store.get_interface(session.interface_id) if session else None
        )
        if interface is None and session_id is None:
            interface = self.store.get_interface(self.default_interface_id)
        return {
            "interface": interface,
            "interaction_session": session,
        }


class InteractionService:
    """Coordinates one complete text interaction through existing Conversation."""

    def __init__(
        self,
        interfaces: InterfaceService,
        perception: PerceptionService,
        conversation: ConversationService,
        *,
        input_adapter: TextInputAdapter | None = None,
        output_adapter: TextOutputAdapter | None = None,
        security_service: Any | None = None,
        phase5_service: Any | None = None,
    ) -> None:
        self.interfaces = interfaces
        self.perception = perception
        self.conversation = conversation
        self.input_adapter = input_adapter or TextInputAdapter()
        self.output_adapter = output_adapter or TextOutputAdapter()
        self.security_service = security_service
        self.phase5_service = phase5_service

    def handle_text(
        self,
        content: str,
        *,
        interface_id: str | None = None,
        session_id: str | None = None,
        create_session: bool = False,
        create_conversation: bool = True,
        metadata: dict[str, str] | None = None,
        deliver: bool = True,
    ) -> InteractionResult:
        # Treat external metadata as untrusted; strip privilege claims.
        if self.security_service is not None and metadata:
            ignored = self.security_service.ignore_external_claims(dict(metadata))
            if ignored:
                self.security_service.record_event(
                    "security_violation",
                    reason="Ignored external privilege claims in interface metadata",
                    decision="ignored",
                    correlation_id=None,
                )
        metadata = _safe_metadata(metadata)
        interface_id = interface_id or self.interfaces.default_interface_id
        interface = self.interfaces.get_interface(interface_id)
        if interface is None:
            raise InterfaceError(f"Unknown interface: {interface_id}")
        if interface.status != "active":
            raise InterfaceError(f"Interface is not active: {interface.status}")

        if session_id is None:
            if not create_session:
                raise InterfaceError("session_id is required unless create_session=True")
            conversation = None
            if create_conversation:
                conversation = self.conversation.create_conversation()
            session = self.interfaces.create_session(
                interface_id,
                conversation_id=conversation.conversation_id if conversation else None,
                metadata=metadata,
            )
        else:
            session = self.interfaces.get_session(session_id)
            if session is None:
                raise InterfaceError(f"Unknown session: {session_id}")
            if session.status != "active":
                raise InterfaceError(f"Session is not active: {session.status}")
            if session.interface_id != interface_id:
                raise InterfaceError("Session/interface mismatch")

        interaction_id = f"interaction-{uuid4().hex}"
        created_at = _now()
        try:
            normalized_text = self.input_adapter.receive(content)
        except (InterfaceError, PerceptionError) as exc:
            raise InterfaceError(str(exc)) from exc

        conversation_id = session.conversation_id
        if conversation_id is None and create_conversation:
            conversation = self.conversation.create_conversation()
            conversation_id = conversation.conversation_id
            session = self.interfaces.store.update_session(
                session.session_id, conversation_id=conversation_id
            )

        # Phase 5 Stages 1–2: record deterministic interaction shape as
        # presentation metadata. Existing Conversation, Context, Memory,
        # Agency, and provider services remain authoritative.
        normalized_request = normalize_interaction(
            normalized_text,
            interface_id=interface_id,
            session_id=session.session_id,
            conversation_id=conversation_id,
            metadata=metadata,
        )
        interaction_intent = classify_interaction(normalized_request.content)
        interaction_route = route_interaction(normalized_request.content)
        interaction_intent = interaction_route.intent
        response_mode = select_response_mode(
            normalized_request.content, interaction_intent
        )
        metadata = {
            **metadata,
            "phase5_intent": interaction_intent.value,
            "phase5_response_mode": response_mode.value,
            "phase5_route_operations": "+".join(item.intent.value for item in interaction_route.operations),
        }
        phase5_plan = None
        if self.phase5_service is not None:
            phase5_plan = self.phase5_service.plan(
                normalized_request.content,
                conversation_id=conversation_id,
                interface=interface_id,
            )
            metadata.update(
                {
                    "phase5_plan_intent": phase5_plan.intent.value,
                    "phase5_plan_mode": phase5_plan.response_mode,
                    "phase5_plan_brevity": phase5_plan.presentation.brevity,
                    "phase5_plan_uncertainty": str(phase5_plan.presentation.uncertainty),
                }
            )

        try:
            perception_input = self.perception.normalize_text_input(
                interface_id=interface_id,
                session_id=session.session_id,
                content=normalized_text,
                conversation_id=conversation_id,
                source="explicit",
                metadata=metadata,
            )
        except PerceptionError as exc:
            raise InterfaceError(str(exc)) from exc

        if conversation_id is None:
            result = InteractionResult(
                interaction_id=interaction_id,
                correlation_id=perception_input.correlation_id,
                session_id=session.session_id,
                conversation_id=None,
                input=perception_input,
                output=None,
                rendered_text=None,
                status="received",
                error="No conversation associated with session",
                created_at=created_at,
            )
            self.perception.record_event(
                interface_id=interface_id,
                session_id=session.session_id,
                event_type="interaction_failed",
                correlation_id=perception_input.correlation_id,
                payload={"reason": "no_conversation"},
            )
            return result

        try:
            turn = self.conversation.send_message(conversation_id, normalized_text)
            phase5_override = None
            if self.phase5_service is not None:
                active_before = self.phase5_service.working_communication.store.get(conversation_id)
                grounded_response = self.phase5_service.validate_generated_communication(
                    normalized_text, turn.response
                )
                route = route_interaction(normalized_text)
                revising = active_before is not None and route.intent not in {
                    InteractionIntent.DRAFT, InteractionIntent.REPLY, InteractionIntent.PREPARE,
                } and any(word in normalized_text.casefold() for word in ("actually", "use ", "address ", "make it", "change"))
                # Draft fallback is strictly route-gated. An active draft must
                # never influence ordinary answers, explanations, memory
                # lookups, or Current Situation questions.
                if route.intent in {
                    InteractionIntent.DRAFT,
                    InteractionIntent.REPLY,
                    InteractionIntent.PREPARE,
                    InteractionIntent.REWRITE,
                    InteractionIntent.TRANSLATE,
                } or revising:
                    grounded_response = self.phase5_service.communication_fallback(
                        normalized_text,
                        grounded_response,
                        revising=revising,
                        previous_draft=active_before.current_draft if active_before else None,
                    )
                phase5_override = self.phase5_service.record_communication_turn(
                    conversation_id, normalized_text, grounded_response
                )
                if phase5_override is None and (
                    route.intent in {
                        InteractionIntent.DRAFT,
                        InteractionIntent.REPLY,
                        InteractionIntent.PREPARE,
                        InteractionIntent.REWRITE,
                        InteractionIntent.TRANSLATE,
                    }
                    or revising
                ):
                    phase5_override = grounded_response
                if phase5_override is None:
                    phase5_override = self.phase5_service.situation_response_guard(
                        normalized_text, phase5_plan
                    ) if phase5_plan is not None else None
                if phase5_override is None:
                    phase5_override = self.phase5_service.untrusted_transcript_response(normalized_text)
                if phase5_override is None:
                    explanation = self.phase5_service.explanation_fallback(
                        normalized_text, turn.response
                    )
                    if explanation is not None:
                        phase5_override = explanation
                if phase5_override is None:
                    sanitized = self.phase5_service.sanitize_model_claims(turn.response)
                    if sanitized != turn.response:
                        phase5_override = sanitized
                if phase5_override is None and phase5_plan is not None:
                    concise = self.phase5_service.enforce_concise(turn.response, phase5_plan)
                    if concise != turn.response:
                        phase5_override = concise
            self.perception.record_event(
                interface_id=interface_id,
                session_id=session.session_id,
                event_type="conversation_message_created",
                correlation_id=perception_input.correlation_id,
                payload={
                    "conversation_id": conversation_id,
                    "user_message_id": turn.user_message.message_id,
                },
            )
            self.interfaces.store.update_session(session.session_id, touch=True)
            output = self.perception.create_output(
                interface_id=interface_id,
                session_id=session.session_id,
                content=phase5_override or turn.response,
                correlation_id=perception_input.correlation_id,
                conversation_id=conversation_id,
            )
            try:
                rendered = self.output_adapter.render(output)
                output = self.perception.mark_rendered(output.output_id, rendered)
                if deliver:
                    output = self.perception.mark_delivered(output.output_id)
                return InteractionResult(
                    interaction_id=interaction_id,
                    correlation_id=perception_input.correlation_id,
                    session_id=session.session_id,
                    conversation_id=conversation_id,
                    input=perception_input,
                    output=output,
                    rendered_text=rendered,
                    status="responded",
                    error=None,
                    created_at=created_at,
                    speech_safe_text=(rendered if phase5_override is None else None),
                )
            except Exception as exc:  # noqa: BLE001
                self.perception.mark_output_failed(output.output_id, str(exc))
                return InteractionResult(
                    interaction_id=interaction_id,
                    correlation_id=perception_input.correlation_id,
                    session_id=session.session_id,
                    conversation_id=conversation_id,
                    input=perception_input,
                    output=self.perception.get_output(output.output_id),
                    rendered_text=None,
                    status="failed",
                    error=f"output failure: {exc}",
                    created_at=created_at,
                )
        except Exception as exc:  # noqa: BLE001
            self.perception.record_event(
                interface_id=interface_id,
                session_id=session.session_id,
                event_type="interaction_failed",
                correlation_id=perception_input.correlation_id,
                payload={"reason": str(exc)[:200]},
            )
            return InteractionResult(
                interaction_id=interaction_id,
                correlation_id=perception_input.correlation_id,
                session_id=session.session_id,
                conversation_id=conversation_id,
                input=perception_input,
                output=None,
                rendered_text=None,
                status="failed",
                error=f"processing failure: {exc}",
                created_at=created_at,
            )

    def inspect_interaction(self, correlation_id: str) -> dict[str, Any]:
        events = self.perception.get_events_by_correlation_id(correlation_id)
        inputs = [
            item
            for item in self.perception.list_inputs(limit=100)
            if item.correlation_id == correlation_id
        ]
        outputs = [
            item
            for item in self.perception.list_outputs(limit=100)
            if item.correlation_id == correlation_id
        ]
        return {
            "correlation_id": correlation_id,
            "inputs": [item.to_dict() for item in inputs],
            "outputs": [item.to_dict() for item in outputs],
            "events": [item.to_dict() for item in events],
            "note": "No chain-of-thought is stored.",
        }

    def explain_interaction(self, correlation_id: str) -> dict[str, Any]:
        return self.inspect_interaction(correlation_id)
