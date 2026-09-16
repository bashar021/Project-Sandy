"""Intelligence orchestration request contract (Stage 2B)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import uuid4

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


class IntelligenceValidationError(ValueError):
    """Invalid IntelligenceRequest (empty input, bad identifiers, etc.)."""


def new_intelligence_request_id() -> str:
    """
    Generate a request ID safe for observability.

    Never derived from input text. Structure: ``intel-req-<hex>``.
    """
    return f"intel-req-{uuid4().hex}"


@dataclass(frozen=True)
class IntelligenceRequest:
    """
    Immutable intelligence-turn request (Stage 2B).

    Means: “perform an intelligence operation for this input.”
    Does NOT mean: “persist this as a conversation message.”
    ConversationTurn / ConversationService own persistence.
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
            object.__setattr__(self, "request_id", new_intelligence_request_id())
        elif not isinstance(self.request_id, str) or not self.request_id.strip():
            raise IntelligenceValidationError(
                "request_id must be non-empty when provided"
            )
        else:
            rid = self.request_id.strip()
            # Never allow request IDs that embed raw user input by accident.
            if self.input_text and self.input_text in rid and len(self.input_text) > 8:
                raise IntelligenceValidationError(
                    "request_id must not be derived from input_text"
                )
            object.__setattr__(self, "request_id", rid)
