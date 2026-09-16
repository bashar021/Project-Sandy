"""Intelligence orchestration result contract (Stage 2A)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.sandy.providers.models import ModelResponse


class IntelligenceStatus(str, Enum):
    """Normalized intelligence-operation outcome (provider-independent)."""

    SUCCESS = "success"
    FAILURE = "failure"
    MODEL_FAILURE = "model_failure"
    VALIDATION_FAILURE = "validation_failure"


@dataclass(frozen=True)
class IntelligenceResult:
    """
    Outcome of an intelligence operation.

    ``ModelResponse`` remains the provider-layer contract. When a model call
    succeeds, ``model_response`` may hold that normalized object; callers
    should prefer ``response_text`` / ``status`` for orchestration-level use.
    Provider SDK types must never appear here.
    """

    request_id: str
    conversation_id: str
    status: IntelligenceStatus
    response_text: str = ""
    error_type: str | None = None
    error_message: str | None = None
    model_response: ModelResponse | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str) or not self.request_id.strip():
            raise ValueError("request_id must be non-empty")
        if not isinstance(self.conversation_id, str) or not self.conversation_id.strip():
            raise ValueError("conversation_id must be non-empty")
        if not isinstance(self.status, IntelligenceStatus):
            raise ValueError("status must be an IntelligenceStatus")
        if self.model_response is not None and not isinstance(
            self.model_response, ModelResponse
        ):
            raise ValueError("model_response must be a ModelResponse or None")
        object.__setattr__(self, "metadata", dict(self.metadata or {}))

    @property
    def ok(self) -> bool:
        """True when the Stage 2A intelligence turn produced usable text."""
        return (
            self.status == IntelligenceStatus.SUCCESS
            and bool(self.response_text.strip())
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "conversation_id": self.conversation_id,
            "status": self.status.value,
            "response_text": self.response_text,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "model_response": (
                self.model_response.to_dict() if self.model_response else None
            ),
            "metadata": dict(self.metadata),
        }
