"""Conversation-scoped working communication state for Phase 5."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


class WorkingSessionStatus(StrEnum):
    ACTIVE = "active"
    PREPARED = "prepared"
    SUPERSEDED = "superseded"
    ABANDONED = "abandoned"


@dataclass(frozen=True)
class DraftVersion:
    version: int
    body: str
    recipient: dict[str, Any] | None
    channel: str | None
    topic: str | None
    tone: str | None
    status: str
    revision_reason: str | None = None


@dataclass(frozen=True)
class DraftDiff:
    from_version: int
    to_version: int
    changes: tuple[str, ...]
    unchanged: tuple[str, ...] = ()

    def explain(self) -> str:
        if not self.changes:
            return "No draft changes were recorded."
        return "Changes:\n- " + "\n- ".join(self.changes)


@dataclass(frozen=True)
class WorkingCommunicationSession:
    session_id: str
    conversation_id: str
    operation: str
    source_message: dict[str, Any] | None
    recipient: dict[str, Any] | None
    channel: str | None
    topic: str | None
    current_draft: str | None
    draft_version: int
    unresolved_fields: tuple[str, ...]
    superseded_drafts: tuple[dict[str, Any], ...]
    revision_reason: str | None
    status: WorkingSessionStatus
    created_at: str
    updated_at: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkingCommunicationStore:
    """Persistence authority for temporary conversation-scoped work only."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS working_communication_sessions (
                session_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL UNIQUE,
                operation TEXT NOT NULL,
                source_message_json TEXT,
                recipient_json TEXT,
                channel TEXT,
                topic TEXT,
                current_draft TEXT,
                draft_version INTEGER NOT NULL,
                unresolved_fields_json TEXT NOT NULL,
                superseded_drafts_json TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                revision_reason TEXT
            )
            """
        )
        try:
            self.state.execute("ALTER TABLE working_communication_sessions ADD COLUMN revision_reason TEXT")
        except Exception:
            pass

    def get(self, conversation_id: str) -> WorkingCommunicationSession | None:
        row = self.state.fetch_one(
            "SELECT * FROM working_communication_sessions WHERE conversation_id = ?",
            (conversation_id,),
        )
        if row is None:
            return None
        return WorkingCommunicationSession(
            session_id=row[0], conversation_id=row[1], operation=row[2],
            source_message=json.loads(row[3]) if row[3] else None,
            recipient=json.loads(row[4]) if row[4] else None,
            channel=row[5], topic=row[6], current_draft=row[7],
            draft_version=row[8], unresolved_fields=tuple(json.loads(row[9])),
            superseded_drafts=tuple(json.loads(row[10])),
            status=WorkingSessionStatus(row[11]), revision_reason=row[14], created_at=row[12], updated_at=row[13],
        )

    def save(self, session: WorkingCommunicationSession) -> WorkingCommunicationSession:
        self.state.execute(
            """
            INSERT INTO working_communication_sessions
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(conversation_id) DO UPDATE SET
              operation=excluded.operation, source_message_json=excluded.source_message_json,
              recipient_json=excluded.recipient_json, channel=excluded.channel,
              topic=excluded.topic, current_draft=excluded.current_draft,
              draft_version=excluded.draft_version, unresolved_fields_json=excluded.unresolved_fields_json,
              superseded_drafts_json=excluded.superseded_drafts_json, status=excluded.status,
              revision_reason=excluded.revision_reason,
              updated_at=excluded.updated_at
            """,
            (
                session.session_id, session.conversation_id, session.operation,
                json.dumps(session.source_message) if session.source_message else None,
                json.dumps(session.recipient) if session.recipient else None,
                session.channel, session.topic, session.current_draft,
                session.draft_version, json.dumps(list(session.unresolved_fields)),
                json.dumps(list(session.superseded_drafts)), session.status.value,
                session.created_at, session.updated_at, session.revision_reason,
            ),
        )
        return session


class WorkingCommunicationService:
    def __init__(self, state: SandyState) -> None:
        self.store = WorkingCommunicationStore(state)

    def initialize(self) -> None:
        self.store.initialize()

    def start(
        self, conversation_id: str, *, operation: str, source_message: dict[str, Any] | None = None,
        recipient: dict[str, Any] | None = None, channel: str | None = None,
        topic: str | None = None, draft: str | None = None,
        unresolved_fields: tuple[str, ...] = (),
    ) -> WorkingCommunicationSession:
        existing = self.store.get(conversation_id)
        session = WorkingCommunicationSession(
            session_id=existing.session_id if existing else f"working-communication-{uuid4().hex}",
            conversation_id=conversation_id, operation=operation,
            source_message=source_message or (existing.source_message if existing else None),
            recipient=recipient or (existing.recipient if existing else None),
            channel=channel or (existing.channel if existing else None),
            topic=topic or (existing.topic if existing else None),
            current_draft=draft if draft is not None else (existing.current_draft if existing else None),
            draft_version=(existing.draft_version if existing else 0) + (1 if draft is not None else 0),
            unresolved_fields=tuple(unresolved_fields or (existing.unresolved_fields if existing else ())),
            superseded_drafts=existing.superseded_drafts if existing else (),
            revision_reason=None,
            status=WorkingSessionStatus.ACTIVE,
            created_at=existing.created_at if existing else _now(), updated_at=_now(),
        )
        return self.store.save(session)

    def revise(self, conversation_id: str, *, draft: str | None = None, revision_reason: str | None = None, **changes: Any) -> WorkingCommunicationSession:
        current = self.store.get(conversation_id)
        if current is None:
            raise ValueError("no active working communication session")
        superseded = list(current.superseded_drafts)
        if draft is not None and current.current_draft is not None:
            superseded.append({
                "version": current.draft_version, "draft": current.current_draft,
                "topic": current.topic, "recipient": current.recipient,
            })
        values = {name: getattr(current, name) for name in current.__dataclass_fields__}
        values.update(changes)
        values["current_draft"] = draft if draft is not None else current.current_draft
        values["draft_version"] = current.draft_version + (1 if draft is not None else 0)
        values["superseded_drafts"] = tuple(superseded)
        values["updated_at"] = _now()
        values["status"] = WorkingSessionStatus.ACTIVE
        values["revision_reason"] = revision_reason or "user correction"
        return self.store.save(WorkingCommunicationSession(**values))

    def diff(self, conversation_id: str, *, from_version: int | None = None) -> DraftDiff:
        session = self.store.get(conversation_id)
        if session is None or not session.superseded_drafts:
            return DraftDiff(session.draft_version, session.draft_version, ())
        previous = next((item for item in session.superseded_drafts if from_version is None or item["version"] == from_version), session.superseded_drafts[-1])
        changes = [f"Draft version: {previous['version']} → {session.draft_version}"]
        if previous.get("draft") != session.current_draft:
            changes.append("Body wording changed.")
        if previous.get("topic") != session.topic:
            changes.append(f"Topic: {previous.get('topic')} → {session.topic}")
        if previous.get("recipient") != session.recipient:
            changes.append("Recipient changed.")
        return DraftDiff(previous["version"], session.draft_version, tuple(changes), ("Unchanged facts remain grounded.",))


__all__ = ["DraftDiff", "DraftVersion", "WorkingCommunicationService", "WorkingCommunicationSession", "WorkingSessionStatus"]
