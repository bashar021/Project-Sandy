"""Intelligence Orchestrator — Stage 2D–2F / 3–5 pipeline.

Pipeline:
    IntelligenceRequest
            ↓
    Validation
            ↓
    ContextAssembler / ContextService → ContextSnapshot
            ↓
    ReasoningEngine → ReasoningResult
            ↓
    ModelContextBuilder → ModelMessage(s)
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

import os
from typing import TYPE_CHECKING, Any

from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelMessage,
    ModelResponse,
)
from src.sandy.providers.models.sanitization import sanitize_error_message

from .actions import ActionCandidate
from .action_intelligence import (
    ActionIntelligenceError,
    ActionIntelligenceResult,
    ActionIntelligenceService,
    ActionValidationResult,
)
from .model_context import ModelContextLimits, build_model_messages
from .requests import IntelligenceRequest, IntelligenceValidationError
from .response_policy import AnswerPlan, build_answer_plan
from .results import IntelligenceResult, _safe_orchestration_metadata

if TYPE_CHECKING:
    from src.sandy.agency.actions.agency import AgencyService, ActionOutcome, ActionRequest
    from src.sandy.cognition.context.assembly import ContextAssembler
    from src.sandy.cognition.context.context import ContextService, ContextSnapshot
    from src.sandy.cognition.learning.learning import LearningService
    from src.sandy.cognition.reasoning.reasoning import ReasoningEngine, ReasoningResult


class IntelligenceOrchestrator:
    """Provider-independent intelligence coordinator."""

    def __init__(
        self,
        model: ModelInterface,
        *,
        context: ContextService | None = None,
        context_assembler: ContextAssembler | None = None,
        reasoning: ReasoningEngine | None = None,
        learning: LearningService | None = None,
        agency: AgencyService | None = None,
        model_context_limits: ModelContextLimits | None = None,
        action_intelligence: ActionIntelligenceService | None = None,
    ) -> None:
        if model is None:
            raise TypeError("model is required (inject ModelInterface)")
        self._model = model
        self._context = context
        self._assembler = context_assembler
        self._reasoning = reasoning
        self._learning = learning
        self._agency = agency
        self._model_context_limits = model_context_limits or ModelContextLimits()
        if action_intelligence is not None:
            self._action_intelligence = action_intelligence
        elif agency is not None:
            self._action_intelligence = ActionIntelligenceService(agency)
        else:
            self._action_intelligence = None

    @property
    def model(self) -> ModelInterface:
        return self._model

    @property
    def context_service(self) -> ContextService | None:
        return self._context

    @property
    def context_assembler(self) -> ContextAssembler | None:
        return self._assembler

    @property
    def reasoning_engine(self) -> ReasoningEngine | None:
        return self._reasoning

    @property
    def learning_service(self) -> LearningService | None:
        return self._learning

    @property
    def agency_service(self) -> AgencyService | None:
        return self._agency

    @property
    def action_intelligence(self) -> ActionIntelligenceService | None:
        return self._action_intelligence

    @property
    def model_context_limits(self) -> ModelContextLimits:
        return self._model_context_limits

    def process(self, request: IntelligenceRequest) -> IntelligenceResult:
        """Central intelligence operation (Stages 2C–5)."""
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

        # --- Stage 3 / 2D: Context assembly ---
        context_snapshot: ContextSnapshot | None = None
        if self._assembler is not None or self._context is not None:
            try:
                if self._assembler is not None:
                    context_snapshot = self._assembler.assemble(request)
                else:
                    assert self._context is not None
                    context_snapshot = self._context.build_context_snapshot(
                        conversation_id=request.conversation_id,
                        memory_query=request.input_text,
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
                        extra={
                            "phase": "context",
                            "conversation_id": request.conversation_id,
                        },
                    ),
                )

        # --- Stage 2E / 5: Reasoning ---
        reasoning_result: ReasoningResult | None = None
        if self._reasoning is not None:
            if context_snapshot is None:
                return IntelligenceResult.failure(
                    request_id=request.request_id,
                    conversation_id=request.conversation_id,
                    error_type="ReasoningError",
                    error_message=(
                        "Reasoning requires ContextSnapshot; "
                        "ContextService not available"
                    ),
                    metadata=_safe_orchestration_metadata(
                        pipeline=pipeline,
                        stage=stage,
                        request_id=request.request_id,
                        extra={
                            "phase": "reasoning",
                            "conversation_id": request.conversation_id,
                        },
                    ),
                )
            try:
                from src.sandy.cognition.reasoning.reasoning import ReasoningRequest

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
                        extra={
                            "phase": "reasoning",
                            "conversation_id": request.conversation_id,
                        },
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
                        extra={
                            "phase": "reasoning",
                            "reasoning_status": "failed",
                            "reasoning_id": reasoning_result.reasoning_id,
                            "conversation_id": request.conversation_id,
                        },
                    ),
                )

        # --- Model invocation (Stage 5 message construction) ---
        answer_plan = build_answer_plan(request.input_text, reasoning_result)
        messages = self._build_model_messages(
            request, context_snapshot, reasoning_result
        )
        try:
            model_result = self._generate_model(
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
                    extra={
                        "conversation_id": request.conversation_id,
                        "reasoning_id": (
                            reasoning_result.reasoning_id
                            if reasoning_result is not None
                            else None
                        ),
                    },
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
                    extra={"conversation_id": request.conversation_id},
                ),
            )

        return self._normalize_model_response(
            request,
            model_result,
            stage=stage,
            pipeline=pipeline,
            reasoning_result=reasoning_result,
            context_snapshot=context_snapshot,
            answer_plan=answer_plan,
        )

    def _generate_model(
        self,
        messages: list[ModelMessage],
        *,
        interaction_context: "InteractionContext | None",
    ) -> ModelResponse:
        """Return one complete model result, optionally reconstructed from deltas.

        The environment flag activates transport only.  It does not expose a
        partial response to a caller and cannot bypass normalisation, final
        validation, or ConversationService's single-message persistence.
        """
        stream = getattr(self._model, "generate_stream", None)
        if os.environ.get("SANDY_OLLAMA_STREAMING", "").strip() != "1" or not callable(stream):
            return self._model.generate(messages, interaction_context=interaction_context)

        events = tuple(stream(messages, interaction_context=interaction_context))
        terminal = next((event for event in events if event.done), None)
        if terminal is None:
            raise ModelError("Streaming provider returned no terminal event")
        content = "".join(event.delta for event in events if not event.done)
        provider = str(getattr(self._model, "provider_name", "unknown"))
        model = str(getattr(self._model, "model_name", "unknown"))
        return ModelResponse(
            content=content,
            provider=provider,
            model=model,
            finish_reason=(
                str(terminal.terminal_metadata["done_reason"])
                if terminal.terminal_metadata.get("done_reason") is not None
                else None
            ),
            metadata={
                "streaming_transport": True,
                "stream_event_count": len(events),
                "stream_terminal_metadata": dict(terminal.terminal_metadata),
            },
        )

    def _pipeline_labels(self) -> tuple[str, str]:
        if self._assembler is not None:
            has_grounding = getattr(self._assembler, "has_grounding", False)
            if has_grounding and self._reasoning is not None:
                return "5", "intelligence"
            if has_grounding:
                return "4", "intelligence"
            return "3", "intelligence"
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
        """Stage 5 deterministic model-facing representation."""
        return build_model_messages(
            request,
            context,
            reasoning,
            limits=self._model_context_limits,
        )

    def _normalize_model_response(
        self,
        request: IntelligenceRequest,
        model_result: ModelResponse,
        *,
        stage: str,
        pipeline: str,
        reasoning_result: ReasoningResult | None = None,
        context_snapshot: ContextSnapshot | None = None,
        reasoning_id: str | None = None,
        answer_plan: AnswerPlan | None = None,
    ) -> IntelligenceResult:
        assert request.request_id is not None
        resolved_reasoning_id = reasoning_id
        if resolved_reasoning_id is None and reasoning_result is not None:
            resolved_reasoning_id = reasoning_result.reasoning_id
        safe_extra: dict[str, Any] = {
            "conversation_id": request.conversation_id,
            "reasoning_id": resolved_reasoning_id,
        }
        if reasoning_result is not None:
            safe_extra["reasoning_status"] = reasoning_result.status
        if answer_plan is not None:
            safe_extra["answer_plan"] = answer_plan.to_metadata()

        if not isinstance(model_result, ModelResponse):
            return IntelligenceResult.model_failure(
                request_id=request.request_id,
                conversation_id=request.conversation_id,
                error_type="ModelInvalidResponseError",
                error_message="Model returned an unsupported response type",
                metadata=_safe_orchestration_metadata(
                    pipeline=pipeline,
                    stage=stage,
                    request_id=request.request_id,
                    extra=safe_extra,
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
                    extra=safe_extra,
                ),
            )

        # Validate the provider output first so violations remain observable,
        # even when the trusted answer policy replaces the final wording.
        content = model_result.content
        validation = self._validate_response(
            request,
            content,
            reasoning_result=reasoning_result,
            context_snapshot=context_snapshot,
        )
        if validation is not None:
            safe_extra["response_validation"] = validation.to_dict()
            content = validation.text

        if answer_plan is not None and answer_plan.enforce_reasoning:
            # The model may phrase normal conversation, but it cannot replace
            # trusted conclusions for factual or authority-sensitive requests.
            content = answer_plan.response_text or content
            safe_extra["response_policy"] = "trusted_reasoning_conclusion"

        return IntelligenceResult.success(
            request_id=request.request_id,
            conversation_id=request.conversation_id,
            content=content,
            model_response=model_result,
            metadata=_safe_orchestration_metadata(
                pipeline=pipeline,
                stage=stage,
                request_id=request.request_id,
                provider=model_result.provider,
                model=model_result.model,
                extra=safe_extra,
            ),
        )

    def _validate_response(
        self,
        request: IntelligenceRequest,
        response_text: str,
        *,
        reasoning_result: ReasoningResult | None,
        context_snapshot: ContextSnapshot | None,
    ):
        """Apply lightweight authority-aware response validation (model output = data)."""
        from .response_validation import validate_model_response

        identity_name = "Sandy"
        if context_snapshot is not None and isinstance(context_snapshot.identity, dict):
            identity_name = (
                str(context_snapshot.identity.get("name") or "").strip() or "Sandy"
            )

        has_email = False
        has_filesystem = False
        has_financial = False
        if self._agency is not None:
            try:
                for cap in self._agency.list_available_capabilities():
                    cid = str(getattr(cap, "capability_id", "") or "").lower()
                    name = str(getattr(cap, "name", "") or "").lower()
                    blob = f"{cid} {name}"
                    if "email" in blob or "mail" in blob:
                        has_email = True
                    if "file" in blob or "filesystem" in blob or "fs_" in blob:
                        has_filesystem = True
                    if "financ" in blob or "bank" in blob or "payment" in blob:
                        has_financial = True
            except Exception:  # noqa: BLE001 — validation must not fail the turn
                pass

        return validate_model_response(
            response_text,
            identity_name=identity_name,
            reasoning_status=(
                reasoning_result.status if reasoning_result is not None else None
            ),
            reasoning_conclusion=(
                reasoning_result.conclusion if reasoning_result is not None else None
            ),
            missing_information=(
                list(reasoning_result.missing_information)
                if reasoning_result is not None
                else None
            ),
            question=request.input_text,
            has_agency_execution=False,  # process() never executes Agency
            has_trusted_approval=False,  # memory/model text ≠ Agency approval
            has_email_capability=has_email,
            has_filesystem_capability=has_filesystem,
            has_financial_capability=has_financial,
        )

    # ------------------------------------------------------------------
    # Stage 2H / 8 — Controlled Agency (never auto-executed from process())
    # ------------------------------------------------------------------

    def propose_controlled_action(
        self,
        candidate: ActionCandidate,
        *,
        requested_by: str,
    ) -> ActionRequest:
        """
        Validate and propose via Action Intelligence → Agency.

        Does NOT execute. ``requested_by`` must come from trusted context —
        never from model output.
        """
        if self._agency is None:
            raise RuntimeError("AgencyService is required to propose actions")
        if not isinstance(candidate, ActionCandidate):
            raise TypeError("candidate must be an ActionCandidate")
        if not isinstance(requested_by, str) or not requested_by.strip():
            raise ValueError("requested_by must be a non-empty trusted principal id")

        intelligence = self._action_intelligence or ActionIntelligenceService(
            self._agency
        )
        result = intelligence.propose(candidate, requested_by=requested_by.strip())
        if result.status == "needs_information":
            raise ActionIntelligenceError(
                result.reason
                or "Action requires additional information before proposal"
            )
        if result.status != "proposed" or result.action is None:
            raise ActionIntelligenceError(
                result.reason or "Action proposal was rejected"
            )
        return result.action

    def assess_action_candidate(
        self,
        candidate: ActionCandidate,
    ) -> ActionIntelligenceResult:
        """Validate a candidate without proposing or executing."""
        if self._action_intelligence is None:
            if self._agency is None:
                raise RuntimeError("AgencyService is required for action assessment")
            intelligence = ActionIntelligenceService(self._agency)
        else:
            intelligence = self._action_intelligence
        validation = intelligence.validate_candidate(candidate)
        return ActionIntelligenceResult(
            status=validation.status if validation.status in {"ready", "needs_information", "rejected"} else "rejected",
            reason=validation.reason,
            candidate=candidate,
            validation=validation,
            explanation={"validation": validation.to_dict()},
        )

    def explain_controlled_action(self, action_id: str) -> dict:
        """Explain an action using Stage 8 action intelligence."""
        if self._action_intelligence is None:
            if self._agency is None:
                raise RuntimeError("AgencyService is required to explain actions")
            return ActionIntelligenceService(self._agency).explain_action(action_id)
        return self._action_intelligence.explain_action(action_id)

    def correlate_request(self, request_id: str) -> dict[str, Any]:
        """
        Stage 9 — safe end-to-end correlation metadata for one request_id.

        Returns IDs and statuses only — never prompts, secrets, or full content.
        """
        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("request_id must be non-empty")
        rid = request_id.strip()
        trace: dict[str, Any] = {
            "request_id": rid,
            "reasoning_id": f"reasoning-{rid}",
            "learning_experience_ids": [],
            "action_ids": [],
            "outcome_ids": [],
            "note": "Safe correlation metadata only; not authorization.",
        }
        if self._learning is not None:
            try:
                for exp in self._learning.list_experiences(limit=100):
                    outcome = getattr(exp, "outcome", None) or {}
                    if (
                        getattr(exp, "experience_id", "").endswith(rid)
                        or (
                            isinstance(outcome, dict)
                            and outcome.get("request_id") == rid
                        )
                        or rid in str(getattr(exp, "description", ""))
                    ):
                        trace["learning_experience_ids"].append(exp.experience_id)
                    # Stage 2G experience ids: exp-{request_id}
                    if getattr(exp, "experience_id", "") == f"exp-{rid}":
                        if exp.experience_id not in trace["learning_experience_ids"]:
                            trace["learning_experience_ids"].append(exp.experience_id)
            except Exception:  # noqa: BLE001
                pass
        if self._agency is not None:
            try:
                prefix = f"intel-{rid}-"
                for action in self._agency.store.list_actions(limit=200):
                    key = getattr(action, "idempotency_key", None) or ""
                    if key.startswith(prefix) or (
                        action.parameters
                        and action.parameters.get("request_id") == rid
                    ):
                        trace["action_ids"].append(action.action_id)
                        outcome = self._agency.store.get_latest_outcome(action.action_id)
                        if outcome is not None:
                            trace["outcome_ids"].append(outcome.outcome_id)
            except Exception:  # noqa: BLE001
                pass
        return trace

    def execute_controlled_action(self, action_id: str) -> ActionOutcome:
        """
        Execute via Agency. Security authorization and approval still gate.

        On completion, records a non-blocking Learning outcome experience when
        LearningService is injected.
        """
        if self._agency is None:
            raise RuntimeError("AgencyService is required to execute actions")
        if not isinstance(action_id, str) or not action_id.strip():
            raise ValueError("action_id must be non-empty")

        outcome = self._agency.execute_action(action_id.strip())
        if self._learning is not None:
            try:
                action = self._agency.store.get_action(action_id.strip())
                # Never record a success experience for proposals that did not execute.
                self._learning.record_action_outcome_experience(
                    action_id=action_id.strip(),
                    capability_id=action.capability_id if action else None,
                    success=bool(outcome.success) and bool(getattr(outcome, "executed", False)),
                    outcome={
                        "outcome_id": getattr(outcome, "outcome_id", None),
                        "executed": bool(getattr(outcome, "executed", False)),
                        "success": bool(outcome.success),
                        "status": getattr(outcome, "status", None),
                    },
                )
            except Exception:  # noqa: BLE001 — learning must not reverse action outcome
                pass
        return outcome
