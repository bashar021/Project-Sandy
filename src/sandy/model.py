from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ModelMessage:
    """Provider-independent chat message passed to a model."""

    role: str
    content: str


class ModelInterface(Protocol):
    """Replaceable model abstraction used by ConversationService."""

    def generate(self, messages: list[ModelMessage]) -> str:
        """Generate an assistant reply from short-term context messages."""


class MockModel:
    """Deterministic model for tests and offline development."""

    def generate(self, messages: list[ModelMessage]) -> str:
        if not messages:
            return "Mock response: (empty context)"

        last = messages[-1]
        return f"Mock response: {last.content}"


class FailingModel:
    """Test double that always fails."""

    def __init__(self, message: str = "model failure") -> None:
        self.message = message

    def generate(self, messages: list[ModelMessage]) -> str:
        raise RuntimeError(self.message)
