"""Phase 5 Stages 5–9 communication preparation contracts.

These contracts are deliberately side-effect free. They normalize source
content, create reviewable drafts and notification proposals, preserve
provenance, and create exact Phase 6 handoffs without invoking an executor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Iterable
from uuid import uuid4


class CommunicationError(ValueError):
    """Invalid communication preparation request."""


class DraftStatus(StrEnum):
    DRAFTED = "drafted"
    REVIEWED = "reviewed"
    PROPOSED = "propose_action"
    REJECTED = "rejected"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class Sensitivity(StrEnum):
    NORMAL = "normal"
    SENSITIVE = "sensitive"
    HIGH = "high"


class HandoffStatus(StrEnum):
    READY = "ready_for_phase6"
    BLOCKED = "blocked_no_capability"
    INVALID = "invalid_missing_review"


class CommunicationIntent(StrEnum):
    DRAFT = "draft"
    REPLY = "reply"
    REWRITE = "rewrite"
    SUMMARIZE = "summarize"
    TRANSLATE = "translate"
    EXPLAIN = "explain"
    PREPARE = "prepare"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


@dataclass(frozen=True)
class CommunicationItem:
    content: str
    channel: str = "unknown"
    sender: str | None = None
    recipients: tuple[str, ...] = ()
    thread_id: str | None = None
    source_id: str | None = None
    conversation_id: str | None = None
    observed_at: str | None = None
    sensitivity: Sensitivity = Sensitivity.NORMAL

    def __post_init__(self) -> None:
        if not isinstance(self.content, str) or not self.content.strip():
            raise CommunicationError("communication content must be non-empty")
        object.__setattr__(self, "content", self.content.strip())
        object.__setattr__(self, "recipients", tuple(x.strip() for x in self.recipients if x.strip()))


@dataclass(frozen=True)
class CommunicationAnalysis:
    summary: str
    questions: tuple[str, ...] = ()
    commitments: tuple[str, ...] = ()
    decisions: tuple[str, ...] = ()
    inferred_points: tuple[str, ...] = ()
    source_id: str | None = None


@dataclass(frozen=True)
class CommunicationRequest:
    """Provider-neutral request for communication preparation."""

    intent: CommunicationIntent
    channel: str
    source_ids: tuple[str, ...] = ()
    recipient_candidates: tuple[str, ...] = ()
    unresolved: tuple[str, ...] = ()
    language: str = "en"
    sensitivity: Sensitivity = Sensitivity.NORMAL
    conversation_id: str | None = None

    def __post_init__(self) -> None:
        if not self.channel.strip():
            raise CommunicationError("communication channel must be non-empty")


@dataclass(frozen=True)
class PreparedCommunication:
    """Phase 5 terminal artifact consumed by a later Agency handoff."""

    preparation_id: str
    request: CommunicationRequest
    draft: CommunicationDraft
    reviewed: bool = False
    external_effect: bool = False
    provenance: tuple[str, ...] = ()


def analyze_communication(item: CommunicationItem) -> CommunicationAnalysis:
    """Perform bounded structural extraction; model interpretation remains separate."""
    text = item.content
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    summary = sentences[0] if len(sentences) == 1 else " ".join(sentences[:2])
    questions = tuple(sentence for sentence in sentences if "?" in sentence)
    commitments = tuple(
        sentence for sentence in sentences
        if re.search(r"(?i)\b(?:will|promise|committed|follow up|send|review)\b", sentence)
    )
    decisions = tuple(
        sentence for sentence in sentences
        if re.search(r"(?i)\b(?:decided|decision|approved|agreed)\b", sentence)
    )
    return CommunicationAnalysis(
        summary=summary,
        questions=questions,
        commitments=commitments,
        decisions=decisions,
        source_id=item.source_id,
    )


@dataclass(frozen=True)
class CommunicationDraft:
    draft_id: str
    channel: str
    recipients: tuple[str, ...]
    body: str
    subject: str | None = None
    source_ids: tuple[str, ...] = ()
    unresolved: tuple[str, ...] = ()
    sensitivity: Sensitivity = Sensitivity.NORMAL
    status: DraftStatus = DraftStatus.DRAFTED
    created_at: str = field(default_factory=_now)
    supersedes: str | None = None

    def __post_init__(self) -> None:
        if not self.body.strip():
            raise CommunicationError("draft body must be non-empty")
        if self.status in {DraftStatus.REVIEWED, DraftStatus.PROPOSED} and self.unresolved:
            raise CommunicationError("unresolved draft fields require clarification before review")


def create_draft(
    *,
    channel: str,
    body: str,
    recipients: Iterable[str] = (),
    subject: str | None = None,
    source_ids: Iterable[str] = (),
    unresolved: Iterable[str] = (),
    sensitivity: Sensitivity = Sensitivity.NORMAL,
    supersedes: str | None = None,
) -> CommunicationDraft:
    return CommunicationDraft(
        draft_id=_id("draft"),
        channel=channel,
        recipients=tuple(recipients),
        body=body,
        subject=subject,
        source_ids=tuple(source_ids),
        unresolved=tuple(unresolved),
        sensitivity=sensitivity,
        supersedes=supersedes,
    )


@dataclass(frozen=True)
class NotificationProposal:
    title: str
    body: str
    priority: str = "normal"
    channel: str = "private"
    sensitivity: Sensitivity = Sensitivity.NORMAL
    requires_capability: str = "notification.deliver"
    suppressed: bool = False
    source_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ActionHandoff:
    handoff_id: str
    draft_id: str
    capability: str
    parameters: dict[str, object]
    status: HandoffStatus
    explanation: str
    approval_required: bool = True


def prepare_phase6_handoff(
    draft: CommunicationDraft,
    *,
    capability: str,
    capability_registered: bool,
) -> ActionHandoff:
    """Create a typed handoff; never calls an executor or claims success."""
    if draft.status not in {DraftStatus.REVIEWED, DraftStatus.PROPOSED}:
        return ActionHandoff(
            handoff_id=_id("handoff"), draft_id=draft.draft_id, capability=capability,
            parameters={}, status=HandoffStatus.INVALID,
            explanation="The draft must be reviewed before Phase 6 handoff.",
        )
    if not capability_registered:
        return ActionHandoff(
            handoff_id=_id("handoff"), draft_id=draft.draft_id, capability=capability,
            parameters={}, status=HandoffStatus.BLOCKED,
            explanation="No registered capability is available; the draft remains unsent.",
        )
    return ActionHandoff(
        handoff_id=_id("handoff"), draft_id=draft.draft_id, capability=capability,
        parameters={"draft_id": draft.draft_id, "channel": draft.channel,
                    "recipients": list(draft.recipients), "body": draft.body,
                    "subject": draft.subject},
        status=HandoffStatus.READY,
        explanation="Prepared for Phase 6 approval and execution; no action was executed.",
    )


__all__ = [
    "ActionHandoff", "CommunicationAnalysis", "CommunicationDraft", "CommunicationError",
    "CommunicationItem", "CommunicationIntent", "CommunicationRequest", "DraftStatus", "HandoffStatus", "NotificationProposal", "PreparedCommunication",
    "Sensitivity", "analyze_communication", "create_draft", "prepare_phase6_handoff",
]
