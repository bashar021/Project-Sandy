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


class ResponseMode(StrEnum):
    NORMAL = "normal"
    SHORT = "short"
    DETAILED = "detailed"
    CLARIFY = "clarify"
    DRAFT = "draft"
    SILENT = "silent"
    PROPOSAL = "proposal"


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
_SHORT = re.compile(r"(?i)\b(?:briefly|short answer|in one sentence|quickly)\b")
_DETAILED = re.compile(r"(?i)\b(?:in detail|deep dive|step by step|explain fully)\b")


def classify_interaction(content: str) -> InteractionIntent:
    """Classify explicit interaction shape conservatively and deterministically."""
    text = str(content or "").strip()
    if not text:
        raise InteractionRequestError("content must be non-empty")
    if _SILENCE.search(text):
        return InteractionIntent.SILENCE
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
    if _ACTION.search(text) and not _SUMMARY.search(text):
        return InteractionIntent.ACTION_PROPOSAL
    if _SUMMARY.search(text):
        return InteractionIntent.SUMMARIZE
    if _QUESTION.search(text):
        return InteractionIntent.ANSWER
    return InteractionIntent.CONVERSATION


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
]
