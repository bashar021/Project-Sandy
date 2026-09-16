"""Intelligence Orchestrator — Stage 2A contract and bounded placeholder.

Coordinates future Context → Reasoning → ModelInterface pipeline.
Does not own conversation persistence, security, or agency execution.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelMessage,
    ModelResponse,
    ModelStatus,
)
from src.sandy.providers.models.sanitization import sanitize_error_message

from .requests import IntelligenceRequest, IntelligenceValidationError
from .results import IntelligenceResult, IntelligenceStatus

if TYPE_CHECKING:
    pass


class IntelligenceOrchestrator:
    """
    Provider-independent intelligence coordination boundary.

    Stage 2A: establishes the contract and a deterministic minimal path
    ``IntelligenceRequest → ModelInterface → IntelligenceResult``.

    Future stages will insert Context and Reasoning between the request and
    the model call. This class must not import Gemini/Ollama adapters or SDKs.
    """

    def __init__(self, model: ModelInterface) -> None:
        """
        Receive dependencies — do not construct the Sandy system here.

        Stage 2A minimum dependency: ``ModelInterface``.
        Context / Reasoning / etc. will be injected in later Stage 2 steps.
        """
        self._model = model

    @property
    def model(self) -> ModelInterface:
        return self._model

    def process(self, request: IntelligenceRequest) -> IntelligenceResult:
        """
        Primary intelligence entry point.

        Stage 2A pipeline (bounded):
            IntelligenceRequest
                  ↓
            [Context — deferred]
                  ↓
            [Reasoning — deferred]
                  ↓
            ModelInterface
                  ↓
            IntelligenceResult

        Does not write conversation messages, grant permissions, or execute Agency.
        """
        if not isinstance(request, IntelligenceRequest):
            return IntelligenceResult(
                request_id="intel-req-invalid",
                conversation_id="unknown",
                status=IntelligenceStatus.VALIDATION_FAILURE,
                error_type="IntelligenceValidationError",
                error_message="request must be an IntelligenceRequest",
                metadata={"stage": "2a", "pipeline": "model_only"},
            )

        try:
            # Future: assemble context package (Stage 3).
            # Future: invoke ReasoningEngine (Stage 2B+ / Stage 5).
            messages = [
                ModelMessage(role="user", content=request.input_text),
            ]
            model_result = self._model.generate(
                messages,
                interaction_context=request.interaction_context,
            )
        except IntelligenceValidationError as exc:
            return self._failure(
                request,
                status=IntelligenceStatus.VALIDATION_FAILURE,
                exc=exc,
            )
        except ModelError as exc:
            return self._failure(
                request,
                status=IntelligenceStatus.MODEL_FAILURE,
                exc=exc,
            )
        except Exception as exc:  # noqa: BLE001 — fail closed, sanitize
            return self._failure(
                request,
                status=IntelligenceStatus.FAILURE,
                exc=exc,
            )

        return self._from_model_response(request, model_result)

    def _from_model_response(
        self,
        request: IntelligenceRequest,
        model_result: ModelResponse,
    ) -> IntelligenceResult:
        if not isinstance(model_result, ModelResponse):
            return IntelligenceResult(
                request_id=request.request_id or "",
                conversation_id=request.conversation_id,
                status=IntelligenceStatus.MODEL_FAILURE,
                error_type="ModelInvalidResponseError",
                error_message="Model returned an unsupported response type",
                metadata={"stage": "2a", "pipeline": "model_only"},
            )

        if model_result.status != ModelStatus.SUCCESS or not model_result.content.strip():
            return IntelligenceResult(
                request_id=request.request_id or "",
                conversation_id=request.conversation_id,
                status=IntelligenceStatus.MODEL_FAILURE,
                response_text="",
                error_type=model_result.error_type or "ModelInvalidResponseError",
                error_message=sanitize_error_message(
                    model_result.error_message
                    or f"Model returned status {model_result.status.value}"
                ),
                model_response=model_result,
                metadata={
                    "stage": "2a",
                    "pipeline": "model_only",
                    "provider": model_result.provider,
                    "model": model_result.model,
                },
            )

        return IntelligenceResult(
            request_id=request.request_id or "",
            conversation_id=request.conversation_id,
            status=IntelligenceStatus.SUCCESS,
            response_text=model_result.content,
            model_response=model_result,
            metadata={
                "stage": "2a",
                "pipeline": "model_only",
                "provider": model_result.provider,
                "model": model_result.model,
            },
        )

    def _failure(
        self,
        request: IntelligenceRequest,
        *,
        status: IntelligenceStatus,
        exc: BaseException,
    ) -> IntelligenceResult:
        return IntelligenceResult(
            request_id=request.request_id or "",
            conversation_id=request.conversation_id,
            status=status,
            error_type=type(exc).__name__,
            error_message=sanitize_error_message(str(exc)),
            metadata={"stage": "2a", "pipeline": "model_only"},
        )
