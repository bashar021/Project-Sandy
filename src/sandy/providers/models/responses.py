"""Normalized, provider-independent model responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4


class ModelStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    AUTHENTICATION_FAILURE = "authentication_failure"
    PROVIDER_ERROR = "provider_error"
    INVALID_RESPONSE = "invalid_response"


@dataclass(frozen=True)
class ModelUsage:
    """Token usage when the provider exposes it."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None

    def to_dict(self) -> dict[str, int | None]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True)
class ModelResponse:
    """Provider-independent model generation result."""

    content: str
    status: ModelStatus = ModelStatus.SUCCESS
    response_id: str = field(default_factory=lambda: f"model-resp-{uuid4().hex}")
    finish_reason: str | None = None
    usage: ModelUsage | None = None
    provider: str = "unknown"
    model: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)
    error_type: str | None = None
    error_message: str | None = None
    latency_ms: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "response_id": self.response_id,
            "content": self.content,
            "status": self.status.value,
            "finish_reason": self.finish_reason,
            "usage": self.usage.to_dict() if self.usage else None,
            "provider": self.provider,
            "model": self.model,
            "metadata": dict(self.metadata),
            "error_type": self.error_type,
            "error_message": self.error_message,
            "latency_ms": self.latency_ms,
        }

    @property
    def ok(self) -> bool:
        """
        True for a successful Stage 1 *text* generation response.

        Stage 1 requires non-empty text content. This does not preclude future
        structured / tool / multimodal response shapes; those will extend the
        contract rather than overload this property's current meaning.
        """
        return self.status == ModelStatus.SUCCESS and bool(self.content.strip())
