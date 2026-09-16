"""Intelligence orchestration result contract (Stage 2B)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.sandy.providers.models import ModelResponse
from src.sandy.providers.models.sanitization import sanitize_error_message


class IntelligenceStatus(str, Enum):
    """Normalized intelligence-operation outcome (provider-independent)."""

    SUCCESS = "success"
    FAILURE = "failure"
    MODEL_FAILURE = "model_failure"
    VALIDATION_FAILURE = "validation_failure"


def _safe_orchestration_metadata(
    *,
    pipeline: str = "model_only",
    stage: str = "2c",
    request_id: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Minimal safe operational metadata (no prompts/responses/secrets)."""
    meta: dict[str, Any] = {"pipeline": pipeline, "stage": stage}
    if request_id:
        meta["request_id"] = request_id
    if provider:
        meta["provider"] = provider
    if model:
        meta["model"] = model
    if extra:
        # Drop anything that looks like content or credentials.
        forbidden = {
            "prompt",
            "prompts",
            "response",
            "responses",
            "content",
            "input_text",
            "messages",
            "api_key",
            "authorization",
            "token",
            "secret",
        }
        for key, value in extra.items():
            if value is None:
                continue
            lowered = key.lower()
            if lowered in forbidden or any(
                part in lowered for part in ("key", "secret", "token", "password")
            ):
                continue
            meta[key] = value
    return meta


@dataclass(frozen=True)
class IntelligenceResult:
    """
    Outcome of an intelligence operation (Stage 2B contract).

    ``ModelResponse`` = what the provider returned.
    ``IntelligenceResult`` = what Sandy's intelligence pipeline concluded.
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
        if self.error_message is not None:
            object.__setattr__(
                self,
                "error_message",
                sanitize_error_message(self.error_message),
            )
        object.__setattr__(self, "metadata", dict(self.metadata or {}))

    @property
    def ok(self) -> bool:
        """True when the intelligence turn produced usable text."""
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

    @classmethod
    def success(
        cls,
        *,
        request_id: str,
        conversation_id: str,
        content: str,
        model_response: ModelResponse | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> IntelligenceResult:
        return cls(
            request_id=request_id,
            conversation_id=conversation_id,
            status=IntelligenceStatus.SUCCESS,
            response_text=content,
            model_response=model_response,
            metadata=metadata
            or _safe_orchestration_metadata(request_id=request_id),
        )

    @classmethod
    def model_failure(
        cls,
        *,
        request_id: str,
        conversation_id: str,
        error_type: str | None = None,
        error_message: str | None = None,
        model_response: ModelResponse | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> IntelligenceResult:
        provider = model_response.provider if model_response else None
        model = model_response.model if model_response else None
        return cls(
            request_id=request_id,
            conversation_id=conversation_id,
            status=IntelligenceStatus.MODEL_FAILURE,
            response_text="",
            error_type=error_type,
            error_message=error_message,
            model_response=model_response,
            metadata=metadata
            or _safe_orchestration_metadata(
                request_id=request_id, provider=provider, model=model
            ),
        )

    @classmethod
    def validation_failure(
        cls,
        *,
        request_id: str,
        conversation_id: str,
        error_message: str,
        error_type: str = "IntelligenceValidationError",
        metadata: dict[str, Any] | None = None,
    ) -> IntelligenceResult:
        return cls(
            request_id=request_id,
            conversation_id=conversation_id,
            status=IntelligenceStatus.VALIDATION_FAILURE,
            error_type=error_type,
            error_message=error_message,
            metadata=metadata
            or _safe_orchestration_metadata(request_id=request_id),
        )

    @classmethod
    def failure(
        cls,
        *,
        request_id: str,
        conversation_id: str,
        error_type: str | None = None,
        error_message: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> IntelligenceResult:
        return cls(
            request_id=request_id,
            conversation_id=conversation_id,
            status=IntelligenceStatus.FAILURE,
            error_type=error_type,
            error_message=error_message,
            metadata=metadata
            or _safe_orchestration_metadata(request_id=request_id),
        )
