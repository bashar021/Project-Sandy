"""Intelligence orchestration request contract (Stage 2A)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import uuid4

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


class IntelligenceValidationError(ValueError):
    """Invalid IntelligenceRequest (empty input, bad identifiers, etc.)."""


@dataclass(frozen=True)
class IntelligenceRequest:
    """
    Normalized intelligence-turn request.

    Not a duplicate conversation model — carries only what orchestration needs
    to coordinate an intelligence operation for an existing conversation.
    """

    input_text: str
    conversation_id: str
    request_id: str | None = None
    interaction_context: InteractionContext | Any | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.input_text, str) or not self.input_text.strip():
            raise IntelligenceValidationError("input_text must be non-empty")
        object.__setattr__(self, "input_text", self.input_text.strip())

        if not isinstance(self.conversation_id, str) or not self.conversation_id.strip():
            raise IntelligenceValidationError("conversation_id must be non-empty")
        object.__setattr__(self, "conversation_id", self.conversation_id.strip())

        if self.request_id is None:
            object.__setattr__(self, "request_id", f"intel-req-{uuid4().hex}")
        elif not isinstance(self.request_id, str) or not self.request_id.strip():
            raise IntelligenceValidationError("request_id must be non-empty when provided")
        else:
            object.__setattr__(self, "request_id", self.request_id.strip())
