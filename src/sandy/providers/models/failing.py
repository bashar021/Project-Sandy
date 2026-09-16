"""Deterministic failing model for error-path tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .errors import ModelProviderError
from .messages import ModelMessage
from .responses import ModelResponse

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


class FailingModel:
    """Test double that always fails with a normalized model error."""

    provider_name = "failing"
    model_name = "failing"

    def __init__(self, message: str = "model failure") -> None:
        self.message = message
        self.last_interaction_context = None

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> ModelResponse:
        self.last_interaction_context = interaction_context
        raise ModelProviderError(self.message, provider=self.provider_name)
