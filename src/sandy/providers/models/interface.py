"""Provider-independent ModelInterface protocol."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from .messages import ModelMessage
from .responses import ModelResponse

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


class ModelInterface(Protocol):
    """Replaceable model abstraction used by ConversationService."""

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> ModelResponse:
        """Generate an assistant reply from short-term context messages."""
