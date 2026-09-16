"""Intelligence Orchestrator — Stage 2C basic model-only pipeline.

Pipeline:
    IntelligenceRequest
            ↓
    Validation
            ↓
    ModelMessage(USER)
            ↓
    ModelInterface.generate()
            ↓
    ModelResponse
            ↓
    Normalization
            ↓
    IntelligenceResult

Does not persist conversation/memory/knowledge, call ReasoningEngine,
assemble context, grant permissions, or execute Agency.
"""

from __future__ import annotations

from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelMessage,
    ModelResponse,
    ModelRole,
)
from src.sandy.providers.models.sanitization import sanitize_error_message

from .requests import IntelligenceRequest, IntelligenceValidationError
from .results import IntelligenceResult, _safe_orchestration_metadata


class IntelligenceOrchestrator:
    """
    Provider-independent intelligence coordinator (Stage 2C).

    Dependency injection only — never constructs Gemini/Ollama or reads env.
    """

    def __init__(self, model: ModelInterface) -> None:
        if model is None:
            raise TypeError("model is required (inject ModelInterface)")
        self._model = model

    @property
    def model(self) -> ModelInterface:
        return self._model

    def process(self, request: IntelligenceRequest) -> IntelligenceResult:
        """
        Central Stage 2C operation.

        Does not write conversation messages, memory, knowledge, goals,
        security, or Agency outcomes.
        """
        if not isinstance(request, IntelligenceRequest):
            return IntelligenceResult.validation_failure(
                request_id="intel-req-invalid",
                conversation_id="unknown",
                error_message="request must be an IntelligenceRequest",
            )

        # Request objects are validated at construction; re-assert invariants
        # so process() never forwards empty input to the model.
        try:
            self._assert_request(request)
        except IntelligenceValidationError as exc:
            return IntelligenceResult.validation_failure(
                request_id=request.request_id or "intel-req-invalid",
                conversation_id=request.conversation_id or "unknown",
                error_message=str(exc),
            )

        assert request.request_id is not None
        messages = [
            ModelMessage(role=ModelRole.USER, content=request.input_text),
        ]

        try:
            model_result = self._model.generate(
                messages,
                interaction_context=request.interaction_context,
            )
        except ModelError as exc:
            return IntelligenceResult.model_failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type=type(exc).__name__,
                error_message=sanitize_error_message(str(exc)),
                metadata=_safe_orchestration_metadata(
                    request_id=request.request_id,
                    provider=getattr(exc, "provider", None),
                ),
            )
        except Exception as exc:  # noqa: BLE001 — fail closed
            return IntelligenceResult.failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type=type(exc).__name__,
                error_message=sanitize_error_message(str(exc)),
            )

        return self._normalize_model_response(request, model_result)

    @staticmethod
    def _assert_request(request: IntelligenceRequest) -> None:
        if not request.input_text.strip():
            raise IntelligenceValidationError("input_text must be non-empty")
        if not request.conversation_id.strip():
            raise IntelligenceValidationError("conversation_id must be non-empty")
        if not request.request_id or not str(request.request_id).strip():
            raise IntelligenceValidationError("request_id must be non-empty")

    def _normalize_model_response(
        self,
        request: IntelligenceRequest,
        model_result: ModelResponse,
    ) -> IntelligenceResult:
        assert request.request_id is not None

        if not isinstance(model_result, ModelResponse):
            return IntelligenceResult.model_failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type="ModelInvalidResponseError",
                error_message="Model returned an unsupported response type",
            )

        # Non-success or empty/unusable text → never SUCCESS.
        if not model_result.ok:
            return IntelligenceResult.model_failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type=model_result.error_type
                or model_result.status.value
                or "ModelInvalidResponseError",
                error_message=sanitize_error_message(
                    model_result.error_message
                    or f"Model returned unusable status={model_result.status.value}"
                ),
                model_response=model_result,
            )

        # Preserve model content exactly — no rewriting in Stage 2C.
        return IntelligenceResult.success(
            request_id=request.request_id,
            conversation_id=request.conversation_id,
            content=model_result.content,
            model_response=model_result,
            metadata=_safe_orchestration_metadata(
                request_id=request.request_id,
                provider=model_result.provider,
                model=model_result.model,
            ),
        )
