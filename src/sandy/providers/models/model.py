from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


@dataclass(frozen=True)
class ModelMessage:
    """Provider-independent chat message passed to a model."""

    role: str
    content: str


class ModelInterface(Protocol):
    """Replaceable model abstraction used by ConversationService."""

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> str:
        """Generate an assistant reply from short-term context messages."""


class MockModel:
    """Deterministic model for tests and offline development."""

    def __init__(self) -> None:
        self.last_interaction_context: InteractionContext | None = None

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> str:
        self.last_interaction_context = interaction_context
        if not messages:
            return "Mock response: (empty context)"

        last = messages[-1]
        return f"Mock response: {last.content}"


class FailingModel:
    """Test double that always fails."""

    def __init__(self, message: str = "model failure") -> None:
        self.message = message
        self.last_interaction_context = None

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> str:
        self.last_interaction_context = interaction_context
        raise RuntimeError(self.message)
