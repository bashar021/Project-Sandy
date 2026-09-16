"""Deterministic offline mock model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .messages import ModelMessage
from .responses import ModelResponse, ModelStatus, ModelUsage

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext


class MockModel:
    """Deterministic model for tests and offline development."""

    provider_name = "mock"
    model_name = "mock"

    def __init__(self, *, model_name: str = "mock") -> None:
        self.model_name = model_name
        self.last_interaction_context: InteractionContext | None = None
        self.last_messages: list[ModelMessage] = []

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> ModelResponse:
        self.last_interaction_context = interaction_context
        self.last_messages = list(messages)
        if not messages:
            content = "Mock response: (empty context)"
        else:
            last = messages[-1]
            content = f"Mock response: {last.content}"
        return ModelResponse(
            content=content,
            status=ModelStatus.SUCCESS,
            finish_reason="stop",
            usage=ModelUsage(input_tokens=0, output_tokens=0, total_tokens=0),
            provider=self.provider_name,
            model=self.model_name,
            metadata={"deterministic": True},
        )
