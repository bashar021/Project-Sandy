"""Phase 2 Stage 2E — Reasoning + Model integration tests."""

from __future__ import annotations

from typing import Any

import pytest

from src.sandy.cognition.context.context import ContextSnapshot, CurrentSituation
from src.sandy.cognition.orchestration import (
    IntelligenceOrchestrator,
    IntelligenceRequest,
    IntelligenceStatus,
)
from src.sandy.cognition.reasoning.reasoning import ReasoningResult
from src.sandy.providers.models import ModelMessage, ModelResponse, ModelRole, ModelStatus


def _snapshot(conversation_id: str = "c1") -> ContextSnapshot:
    return ContextSnapshot(
        identity={"identity_id": "sandy-primary", "name": "Sandy"},
        conversation_id=conversation_id,
        current_conversation=None,
        recent_conversation=[],
        active_projects=[],
        active_tasks=[],
        active_goals=[],
        relevant_people=[],
        relevant_preferences=[],
        recent_events=[],
        relevant_places=[],
        relevant_organizations=[],
        relationships=[],
        current_situation=CurrentSituation(),
        created_at="2020-01-01T00:00:00+00:00",
    )


class _FakeContext:
    def __init__(self, snapshot: ContextSnapshot):
        self.snapshot = snapshot
        self.calls = 0

    def build_context_snapshot(self, conversation_id=None, **kwargs):
        self.calls += 1
        return self.snapshot


class _FakeReasoning:
    def __init__(self, *, fail_exc: Exception | None = None, status: str = "completed"):
        self.fail_exc = fail_exc
        self.status = status
        self.calls: list[Any] = []

    def reason(self, request):
        self.calls.append(request)
        if self.fail_exc is not None:
            raise self.fail_exc
        return ReasoningResult(
            reasoning_id=request.reasoning_id,
            status=self.status,
            mode=request.mode,
            question=request.question,
            conclusion="reasoned conclusion",
            confidence=0.8,
            assumptions=[],
            evidence=[],
            uncertainties=[],
            contradictions=[],
            missing_information=[],
            decision_factors=[],
            created_at=request.created_at,
            completed_at=request.created_at,
        )


class _RecordingModel:
    def __init__(self, response_text: str = "model-out"):
        self.calls: list[tuple[list[ModelMessage], Any]] = []
        self.response_text = response_text

    def generate(self, messages, interaction_context=None):
        self.calls.append((list(messages), interaction_context))
        return ModelResponse(
            content=self.response_text,
            status=ModelStatus.SUCCESS,
            provider="rec",
            model="m",
        )


def test_reasoning_invoked_once_and_used_in_model_input():
    ctx = _FakeContext(_snapshot("conv-e"))
    reasoning = _FakeReasoning()
    model = _RecordingModel("exact-model-text")
    orch = IntelligenceOrchestrator(
        model=model, context=ctx, reasoning=reasoning
    )
    sentinel = object()
    result = orch.process(
        IntelligenceRequest(
            input_text="What is focus?",
            conversation_id="conv-e",
            request_id="intel-req-e1",
            interaction_context=sentinel,
        )
    )
    assert ctx.calls == 1
    assert len(reasoning.calls) == 1
    assert reasoning.calls[0].question == "What is focus?"
    assert reasoning.calls[0].constraints.get("request_id") == "intel-req-e1"
    assert len(model.calls) == 1
    messages, got_ctx = model.calls[0]
    assert got_ctx is sentinel
    assert any(
        m.role == ModelRole.SYSTEM and "reasoned conclusion" in m.content
        for m in messages
    )
    assert any(m.role == ModelRole.USER and m.content == "What is focus?" for m in messages)
    assert result.status == IntelligenceStatus.SUCCESS
    assert result.response_text == "exact-model-text"
    assert result.metadata["pipeline"] == "intelligence"
    assert result.metadata["stage"] == "2f"  # context+reasoning ⇒ 2f label
    assert "prompt" not in result.metadata
    assert "reasoning_output" not in result.metadata
    assert "context" not in result.metadata


def test_reasoning_failure_skips_model():
    ctx = _FakeContext(_snapshot())
    reasoning = _FakeReasoning(fail_exc=RuntimeError("reason boom Bearer test-token"))
    model = _RecordingModel()
    orch = IntelligenceOrchestrator(model=model, context=ctx, reasoning=reasoning)
    result = orch.process(
        IntelligenceRequest(input_text="hi", conversation_id="c1", request_id="r1")
    )
    assert result.status == IntelligenceStatus.FAILURE
    assert model.calls == []
    assert "test-token" not in (result.error_message or "")


def test_reasoning_status_failed_skips_model():
    ctx = _FakeContext(_snapshot())
    reasoning = _FakeReasoning(status="failed")
    model = _RecordingModel()
    orch = IntelligenceOrchestrator(model=model, context=ctx, reasoning=reasoning)
    result = orch.process(
        IntelligenceRequest(input_text="hi", conversation_id="c1", request_id="r1")
    )
    assert result.status == IntelligenceStatus.FAILURE
    assert model.calls == []


def test_model_failure_sanitized():
    class Boom:
        def generate(self, messages, interaction_context=None):
            from src.sandy.providers.models import ModelProviderError

            raise ModelProviderError(
                "fail api_key=test-secret-api-key", provider="x"
            )

    orch = IntelligenceOrchestrator(
        model=Boom(),
        context=_FakeContext(_snapshot()),
        reasoning=_FakeReasoning(),
    )
    result = orch.process(
        IntelligenceRequest(input_text="hi", conversation_id="c1", request_id="r1")
    )
    assert result.status == IntelligenceStatus.MODEL_FAILURE
    assert "test-secret-api-key" not in (result.error_message or "")
