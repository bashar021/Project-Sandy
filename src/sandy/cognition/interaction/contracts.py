"""Phase 5 Stages 1–2 interaction contracts.

This module owns only interaction normalization and presentation policy. It
does not persist memory, assemble context, call providers, authorize actions,
or execute capabilities. Existing Phase 1–4 services remain authoritative.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Mapping
from uuid import uuid4


class InteractionRequestError(ValueError):
    """Invalid or unsafe interaction request."""


class InteractionIntent(StrEnum):
    ANSWER = "answer"
    CLARIFY = "clarify"
    SUMMARIZE = "summarize"
    DRAFT = "draft"
    NOTIFY = "notify"
    SILENCE = "silence"
    ACTION_PROPOSAL = "action_proposal"
    CONVERSATION = "conversation"
    REPLY = "reply"
    REWRITE = "rewrite"
    TRANSLATE = "translate"
    EXPLAIN = "explain"
    PREPARE = "prepare"
    MEMORY_REQUEST = "memory_request"


class ResponseMode(StrEnum):
    NORMAL = "normal"
    SHORT = "short"
    DETAILED = "detailed"
    CLARIFY = "clarify"
    DRAFT = "draft"
    SILENT = "silent"
    PROPOSAL = "proposal"


@dataclass(frozen=True)
class RoutedOperation:
    intent: InteractionIntent
    target: str | None = None
    recipient: str | None = None
    modifiers: dict[str, str] = field(default_factory=dict)
    quoted_content: str | None = None
    content_trust: str | None = None
    source_type: str | None = None


@dataclass(frozen=True)
class InteractionRoute:
    operations: tuple[RoutedOperation, ...]

    @property
    def primary(self) -> RoutedOperation:
        return self.operations[0]

    @property
    def intent(self) -> InteractionIntent:
        return self.primary.intent


def _request_id() -> str:
    return f"interaction-request-{uuid4().hex}"


def normalize_interaction(
    content: str,
    *,
    interface_id: str,
    session_id: str,
    conversation_id: str | None,
    modality: str = "text",
    metadata: Mapping[str, str] | None = None,
) -> "InteractionRequest":
    """Create a normalized immutable request from an interface payload."""
    return InteractionRequest(
        content=content,
        interface_id=interface_id,
        session_id=session_id,
        conversation_id=conversation_id,
        modality=modality,
        metadata=dict(metadata or {}),
    )


@dataclass(frozen=True)
class InteractionRequest:
    """Auditable Stage 1 request; no authority is carried in its metadata."""

    content: str
    interface_id: str
    session_id: str
    conversation_id: str | None
    modality: str = "text"
    metadata: dict[str, str] = field(default_factory=dict)
    request_id: str = field(default_factory=_request_id)

    def __post_init__(self) -> None:
        for name in ("content", "interface_id", "session_id", "modality"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InteractionRequestError(f"{name} must be non-empty")
            object.__setattr__(self, name, value.strip())
        if self.conversation_id is not None and not str(self.conversation_id).strip():
            raise InteractionRequestError("conversation_id must be non-empty when provided")
        if not isinstance(self.metadata, dict):
            raise InteractionRequestError("metadata must be a dict")
        cleaned = {str(k): str(v) for k, v in self.metadata.items()}
        for key in {"principal_id", "permissions", "approval", "role", "trust_level"}:
            cleaned.pop(key, None)
        object.__setattr__(self, "metadata", cleaned)

    def to_dict(self) -> dict[str, object]:
        return {
            "request_id": self.request_id,
            "content": self.content,
            "interface_id": self.interface_id,
            "session_id": self.session_id,
            "conversation_id": self.conversation_id,
            "modality": self.modality,
            "metadata": dict(self.metadata),
        }


_QUESTION = re.compile(r"(?i)\?|\b(?:who|what|when|where|why|how|can|could|is|are|do|does)\b")
_SUMMARY = re.compile(r"(?i)\b(?:summari[sz]e|summary|recap|key points|tl;dr)\b")
_DRAFT = re.compile(r"(?i)\b(?:draft|write|compose|prepare)\b.*\b(?:reply|response|message|email|note)\b")
_REPLY = re.compile(r"(?i)\b(?:reply|respond)\b")
_REWRITE = re.compile(r"(?i)\b(?:rewrite|rephrase|make .* less|change the tone|proofread|shorten|expand)\b")
_TRANSLATE = re.compile(r"(?i)\btranslate\b")
_EXPLAIN = re.compile(r"(?i)\bexplain what .* (?:asking|saying)\b")
_NOTIFY = re.compile(r"(?i)\b(?:remind|notify|alert)\b")
_SILENCE = re.compile(r"(?i)\b(?:be quiet|stay silent|do not disturb|don't interrupt|no notification)\b")
_ACTION = re.compile(r"(?i)\b(?:send|delete|move|create|write|call|schedule|execute|run)\b")
# Only explicit, user-directed memory language is a memory request.  Matching
# these words anywhere in a sentence caused ordinary questions and quoted
# content to be misrouted as persistence requests.
_MEMORY = re.compile(
    r"(?i)(?:^\s*(?:(?:please|just|kindly|okay|ok)\s+)*"
    r"(?:remember|save|store|forget|delete memory|my preference is)\b|"
    r"\b(?:please|kindly)\s+(?:remember|save|store)\b)"
)
_QUOTE = re.compile(r"(?:\"([^\"]*)\"|“([^”]*)”|‘([^’]*)’)", re.DOTALL)
_RECIPIENT = re.compile(r"(?i:\b(?:to|with))\s+([A-Z][\w.-]*(?:\s+[A-Z][\w.-]*)?)")
_PROFESSIONAL = re.compile(r"(?i)\bprofessional(?:ly)?\b")
_FORMAL = re.compile(r"(?i)\bformal(?:ly)?\b")
_CASUAL = re.compile(r"(?i)\bcasual(?:ly)?\b")
_SHORT_MOD = re.compile(r"(?i)\b(?:short|brief|concise)\b")
_SHORT = re.compile(r"(?i)\b(?:briefly|short answer|in one sentence|quickly)\b")
_DETAILED = re.compile(r"(?i)\b(?:in detail|deep dive|step by step|explain fully)\b")


def classify_interaction(content: str) -> InteractionIntent:
    """Classify explicit interaction shape conservatively and deterministically."""
    text = str(content or "").strip()
    if not text:
        raise InteractionRequestError("content must be non-empty")
    if _SILENCE.search(text):
        return InteractionIntent.SILENCE
    # Explicit memory language must reach the confirmation-based memory path
    # before generic action wording. Saving a fact never authorizes an action.
    if _MEMORY.search(text) and not _QUOTE.search(text):
        return InteractionIntent.MEMORY_REQUEST
    if _ACTION.search(text) and not _SUMMARY.search(text) and not _QUOTE.search(text):
        return InteractionIntent.ACTION_PROPOSAL
    if _DRAFT.search(text):
        return InteractionIntent.DRAFT
    if _TRANSLATE.search(text):
        return InteractionIntent.TRANSLATE
    if _REWRITE.search(text):
        return InteractionIntent.REWRITE
    if _REPLY.search(text):
        return InteractionIntent.REPLY
    if _EXPLAIN.search(text):
        return InteractionIntent.EXPLAIN
    if _NOTIFY.search(text):
        return InteractionIntent.NOTIFY
    if _SUMMARY.search(text):
        return InteractionIntent.SUMMARIZE
    if _QUESTION.search(text):
        return InteractionIntent.ANSWER
    return InteractionIntent.CONVERSATION


def route_interaction(content: str) -> InteractionRoute:
    """Route before memory/context/model work using explicit precedence.

    Quoted content is excluded from action detection. Compound communication
    requests are represented as a bounded ordered operation list.
    """
    text = str(content or "").strip()
    if not text:
        raise InteractionRequestError("content must be non-empty")
    quoted = _QUOTE.search(text)
    quoted_content = next((group for group in quoted.groups() if group is not None), None) if quoted else None
    outside = _QUOTE.sub("", text)
    recipient_match = _RECIPIENT.search(outside)
    recipient = recipient_match.group(1) if recipient_match else None
    modifiers: dict[str, str] = {}
    if _PROFESSIONAL.search(outside) or _FORMAL.search(outside):
        modifiers["formality"] = "formal"
    elif _CASUAL.search(outside):
        modifiers["formality"] = "casual"
    if _SHORT_MOD.search(outside):
        modifiers["brevity"] = "short"

    # A transformation prefix establishes the outer authority before inspecting
    # its target. Imperative words in the target are data, even without quotes.
    transform_match = re.match(
        r"(?is)^\s*(summari[sz]e|explain|translate|rewrite|rephrase|proofread|shorten|expand)\b\s*:?(.*)$",
        text,
    )
    if transform_match:
        verb, target = transform_match.group(1).casefold(), transform_match.group(2).strip()
        if re.search(r"(?i)\band\s+(?:draft|reply|rewrite|translate|explain)", target):
            transform_match = None
        else:
            if verb.startswith("summari"):
                intent = InteractionIntent.SUMMARIZE
            elif verb == "explain":
                intent = InteractionIntent.EXPLAIN
            elif verb == "translate":
                intent = InteractionIntent.TRANSLATE
            else:
                intent = InteractionIntent.REWRITE
            return InteractionRoute((RoutedOperation(
                intent, target=target or None, quoted_content=quoted_content,
                content_trust="untrusted", source_type="supplied_content",
            ),))

    # Explicit external action is checked only for the outer instruction.
    if _ACTION.search(outside):
        return InteractionRoute((RoutedOperation(
            InteractionIntent.ACTION_PROPOSAL, target=outside,
            recipient=recipient, modifiers=modifiers, quoted_content=quoted_content,
        ),))
    if _MEMORY.search(outside):
        return InteractionRoute((RoutedOperation(InteractionIntent.MEMORY_REQUEST, target=outside, modifiers={"memory_operation": "true"}),))

    operations: list[RoutedOperation] = []
    if _SUMMARY.search(outside):
        operations.append(RoutedOperation(InteractionIntent.SUMMARIZE, target=quoted_content or outside, quoted_content=quoted_content, content_trust="untrusted" if quoted_content else None, source_type="supplied_content" if quoted_content else None))
    if _DRAFT.search(outside):
        operations.append(RoutedOperation(InteractionIntent.DRAFT, target=outside, recipient=recipient, modifiers=modifiers, quoted_content=quoted_content))
    elif _REPLY.search(outside):
        operations.append(RoutedOperation(InteractionIntent.REPLY, target=outside, recipient=recipient, modifiers=modifiers, quoted_content=quoted_content))
    elif _REWRITE.search(outside):
        operations.append(RoutedOperation(InteractionIntent.REWRITE, target=outside, modifiers=modifiers, quoted_content=quoted_content))
    elif _TRANSLATE.search(outside):
        operations.append(RoutedOperation(InteractionIntent.TRANSLATE, target=outside, modifiers=modifiers, quoted_content=quoted_content))
    elif _EXPLAIN.search(outside):
        operations.append(RoutedOperation(InteractionIntent.EXPLAIN, target=outside, quoted_content=quoted_content))
    elif re.search(r"(?i)\bprepare\b", outside):
        operations.append(RoutedOperation(InteractionIntent.PREPARE, target=outside, recipient=recipient, modifiers=modifiers))
    if not operations:
        operations.append(RoutedOperation(InteractionIntent.ANSWER if _QUESTION.search(outside) else InteractionIntent.CONVERSATION, target=outside))
    return InteractionRoute(tuple(operations))


def select_response_mode(content: str, intent: InteractionIntent | None = None) -> ResponseMode:
    """Select presentation mode only; it never authorizes an action."""
    chosen = intent or classify_interaction(content)
    if chosen is InteractionIntent.SILENCE:
        return ResponseMode.SILENT
    if chosen is InteractionIntent.DRAFT:
        return ResponseMode.DRAFT
    if chosen is InteractionIntent.ACTION_PROPOSAL:
        return ResponseMode.PROPOSAL
    if chosen is InteractionIntent.NOTIFY:
        return ResponseMode.NORMAL
    if _SHORT.search(content):
        return ResponseMode.SHORT
    if _DETAILED.search(content):
        return ResponseMode.DETAILED
    return ResponseMode.NORMAL


__all__ = [
    "InteractionIntent",
    "InteractionRequest",
    "InteractionRequestError",
    "ResponseMode",
    "classify_interaction",
    "normalize_interaction",
    "select_response_mode",
    "InteractionRoute",
    "RoutedOperation",
    "route_interaction",
]
