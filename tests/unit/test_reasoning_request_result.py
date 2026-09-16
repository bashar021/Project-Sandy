from __future__ import annotations

import pytest

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningError, ReasoningRequest, ReasoningResult


def test_valid_reasoning_request(context_service: ContextService):
    snapshot = context_service.build_context_snapshot()
    request = ReasoningRequest(
        mode="answer",
        question="What is the current project?",
        context=snapshot,
        reasoning_id="reasoning-fixed",
    )
    assert request.mode == "answer"
    assert request.reasoning_id == "reasoning-fixed"
    assert request.created_at
    payload = request.to_dict()
    assert payload["question"] == "What is the current project?"
    assert "context" in payload


def test_empty_question_rejected(context_service: ContextService):
    snapshot = context_service.build_context_snapshot()
    with pytest.raises(ReasoningError, match="question"):
        ReasoningRequest(mode="answer", question="   ", context=snapshot)


def test_invalid_mode_rejected(context_service: ContextService):
    snapshot = context_service.build_context_snapshot()
    with pytest.raises(ReasoningError, match="Invalid reasoning mode"):
        ReasoningRequest(mode="telepathy", question="Why?", context=snapshot)


def test_invalid_context_rejected():
    with pytest.raises(ReasoningError, match="ContextSnapshot"):
        ReasoningRequest(mode="answer", question="Why?", context={"bad": True})  # type: ignore[arg-type]


def test_invalid_constraints_rejected(context_service: ContextService):
    snapshot = context_service.build_context_snapshot()
    with pytest.raises(ReasoningError, match="constraints"):
        ReasoningRequest(
            mode="answer",
            question="Why?",
            context=snapshot,
            constraints=["not", "a", "dict"],  # type: ignore[arg-type]
        )


def test_result_confidence_bounds_and_serialization():
    result = ReasoningResult(
        reasoning_id="reasoning-1",
        status="completed",
        mode="answer",
        question="Q",
        conclusion="A",
        confidence=0.8,
        assumptions=["a"],
        evidence=[],
        uncertainties=[],
        contradictions=[],
        missing_information=[],
        decision_factors=["f"],
        created_at="t0",
        completed_at="t1",
    )
    payload = result.to_dict()
    restored = ReasoningResult.from_dict(payload)
    assert restored == result

    with pytest.raises(ReasoningError, match="confidence"):
        ReasoningResult(
            reasoning_id="reasoning-2",
            status="completed",
            mode="answer",
            question="Q",
            conclusion="A",
            confidence=1.5,
            assumptions=[],
            evidence=[],
            uncertainties=[],
            contradictions=[],
            missing_information=[],
            decision_factors=[],
            created_at="t0",
            completed_at="t1",
        )
