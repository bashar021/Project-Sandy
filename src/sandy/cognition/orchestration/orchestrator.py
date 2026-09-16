"""Intelligence Orchestrator — Stage 2D/2E/2F pipeline.

Pipeline:
    IntelligenceRequest
            ↓
    Validation
            ↓
    ContextService → ContextSnapshot   (when injected)
            ↓
    ReasoningEngine → ReasoningResult  (when injected)
            ↓
    ModelMessage(s)
            ↓
    ModelInterface.generate()
            ↓
    ModelResponse
            ↓
    IntelligenceResult

Does not persist conversation/memory/knowledge, grant permissions,
or execute Agency. Provider SDKs stay out of this module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from src.sandy.cognition.context.context import ContextService, ContextSnapshot
    from src.sandy.cognition.reasoning.reasoning import ReasoningEngine, ReasoningResult


class IntelligenceOrchestrator:
    """Provider-independent intelligence coordinator."""

    def __init__(
        self,
        model: ModelInterface,
        *,
        context: ContextService | None = None,
        reasoning: ReasoningEngine | None = None,
    ) -> None:
        if model is None:
            raise TypeError("model is required (inject ModelInterface)")
        self._model = model
        self._context = context
        self._reasoning = reasoning

    @property
    def model(self) -> ModelInterface:
        return self._model

    @property
    def context_service(self) -> ContextService | None:
        return self._context

    @property
    def reasoning_engine(self) -> ReasoningEngine | None:
        return self._reasoning

    def process(self, request: IntelligenceRequest) -> IntelligenceResult:
        """Central intelligence operation (Stages 2C–2F)."""
        if not isinstance(request, IntelligenceRequest):
            return IntelligenceResult.validation_failure(
                request_id="intel-req-invalid",
                conversation_id="unknown",
                error_message="request must be an IntelligenceRequest",
            )

        try:
            self._assert_request(request)
        except IntelligenceValidationError as exc:
            return IntelligenceResult.validation_failure(
                request_id=request.request_id or "intel-req-invalid",
                conversation_id=request.conversation_id or "unknown",
                error_message=str(exc),
            )

        assert request.request_id is not None
        stage, pipeline = self._pipeline_labels()

        # --- Stage 2D: Context handoff ---
        context_snapshot: ContextSnapshot | None = None
        if self._context is not None:
            try:
                context_snapshot = self._context.build_context_snapshot(
                    conversation_id=request.conversation_id,
                )
            except Exception as exc:  # noqa: BLE001 — normalize at boundary
                return IntelligenceResult.failure(
                    request_id=request.request_id,
                    conversation_id=request.conversation_id,
                    error_type=type(exc).__name__,
                    error_message=sanitize_error_message(str(exc)),
                    metadata=_safe_orchestration_metadata(
                        pipeline=pipeline,
                        stage=stage,
                        request_id=request.request_id,
                        extra={"phase": "context"},
                    ),
                )

        # --- Stage 2E: Reasoning ---
        reasoning_result: ReasoningResult | None = None
        if self._reasoning is not None:
            if context_snapshot is None:
                return IntelligenceResult.failure(
                    request_id=request.request_id,
                    conversation_id=request.conversation_id,
                    error_type="ReasoningError",
                    error_message="Reasoning requires ContextSnapshot; ContextService not available",
                    metadata=_safe_orchestration_metadata(
                        pipeline=pipeline,
                        stage=stage,
                        request_id=request.request_id,
                        extra={"phase": "reasoning"},
                    ),
                )
            try:
                from src.sandy.cognition.reasoning.reasoning import (
                    ReasoningError,
                    ReasoningRequest,
                )

                reasoning_result = self._reasoning.reason(
                    ReasoningRequest(
                        mode="answer",
                        question=request.input_text,
                        context=context_snapshot,
                        constraints={"request_id": request.request_id},
                        reasoning_id=f"reasoning-{request.request_id}",
                    )
                )
            except Exception as exc:  # noqa: BLE001
                return IntelligenceResult.failure(
                    request_id=request.request_id,
                    conversation_id=request.conversation_id,
                    error_type=type(exc).__name__,
                    error_message=sanitize_error_message(str(exc)),
                    metadata=_safe_orchestration_metadata(
                        pipeline=pipeline,
                        stage=stage,
                        request_id=request.request_id,
                        extra={"phase": "reasoning"},
                    ),
                )

            if reasoning_result.status == "failed":
                return IntelligenceResult.failure(
                    request_id=request.request_id,
                    conversation_id=request.conversation_id,
                    error_type="ReasoningError",
                    error_message=sanitize_error_message(
                        reasoning_result.conclusion or "Reasoning failed"
                    ),
                    metadata=_safe_orchestration_metadata(
                        pipeline=pipeline,
                        stage=stage,
                        request_id=request.request_id,
                        extra={"phase": "reasoning", "reasoning_status": "failed"},
                    ),
                )

        # --- Model invocation ---
        messages = self._build_model_messages(
            request, context_snapshot, reasoning_result
        )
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
                    pipeline=pipeline,
                    stage=stage,
                    request_id=request.request_id,
                    provider=getattr(exc, "provider", None),
                ),
            )
        except Exception as exc:  # noqa: BLE001
            return IntelligenceResult.failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type=type(exc).__name__,
                error_message=sanitize_error_message(str(exc)),
                metadata=_safe_orchestration_metadata(
                    pipeline=pipeline,
                    stage=stage,
                    request_id=request.request_id,
                ),
            )

        return self._normalize_model_response(
            request, model_result, stage=stage, pipeline=pipeline
        )

    def _pipeline_labels(self) -> tuple[str, str]:
        if self._context is not None and self._reasoning is not None:
            return "2f", "intelligence"
        if self._reasoning is not None:
            return "2e", "intelligence"
        if self._context is not None:
            return "2d", "intelligence"
        return "2c", "model_only"

    @staticmethod
    def _assert_request(request: IntelligenceRequest) -> None:
        if not request.input_text.strip():
            raise IntelligenceValidationError("input_text must be non-empty")
        if not request.conversation_id.strip():
            raise IntelligenceValidationError("conversation_id must be non-empty")
        if not request.request_id or not str(request.request_id).strip():
            raise IntelligenceValidationError("request_id must be non-empty")

    def _build_model_messages(
        self,
        request: IntelligenceRequest,
        context: ContextSnapshot | None,
        reasoning: ReasoningResult | None,
    ) -> list[ModelMessage]:
        """
        Minimal provider-neutral transformation.

        Does not dump full Sandy state, security internals, or credentials.
        """
        system_parts: list[str] = []
        if reasoning is not None and (reasoning.conclusion or "").strip():
            system_parts.append(
                f"Reasoning ({reasoning.mode}/{reasoning.status}): "
                f"{reasoning.conclusion.strip()}"
            )
        if context is not None and isinstance(context.identity, dict):
            identity_label = (
                context.identity.get("name")
                or context.identity.get("identity_id")
            )
            if identity_label:
                system_parts.append(f"Identity: {identity_label}")

        messages: list[ModelMessage] = []
        if system_parts:
            messages.append(
                ModelMessage(
                    role=ModelRole.SYSTEM,
                    content="\n".join(system_parts),
                )
            )

        # Prefer short-term conversation turns from ContextSnapshot when present.
        if context is not None and context.recent_conversation:
            for turn in context.recent_conversation:
                role = str(getattr(turn, "role", "user")).strip().lower()
                content = str(getattr(turn, "content", "") or "")
                if not content.strip():
                    continue
                if role not in {"system", "user", "assistant", "tool"}:
                    role = "user"
                messages.append(ModelMessage(role=role, content=content))
        else:
            messages.append(
                ModelMessage(role=ModelRole.USER, content=request.input_text)
            )
        return messages

    def _normalize_model_response(
        self,
        request: IntelligenceRequest,
        model_result: ModelResponse,
        *,
        stage: str,
        pipeline: str,
    ) -> IntelligenceResult:
        assert request.request_id is not None

        if not isinstance(model_result, ModelResponse):
            return IntelligenceResult.model_failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type="ModelInvalidResponseError",
                error_message="Model returned an unsupported response type",
                metadata=_safe_orchestration_metadata(
                    pipeline=pipeline, stage=stage, request_id=request.request_id
                ),
            )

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
                metadata=_safe_orchestration_metadata(
                    pipeline=pipeline,
                    stage=stage,
                    request_id=request.request_id,
                    provider=model_result.provider,
                    model=model_result.model,
                ),
            )

        return IntelligenceResult.success(
            request_id=request.request_id,
            conversation_id=request.conversation_id,
            content=model_result.content,
            model_response=model_result,
            metadata=_safe_orchestration_metadata(
                pipeline=pipeline,
                stage=stage,
                request_id=request.request_id,
                provider=model_result.provider,
                model=model_result.model,
            ),
        )
