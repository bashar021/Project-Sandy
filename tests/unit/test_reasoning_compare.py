from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest


def test_compare_two_and_multiple_items(
    context_service: ContextService,
    reasoning_engine: ReasoningEngine,
):
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="compare",
            question="Compare options",
            context=snapshot,
            constraints={
                "items": [
                    {"id": "a", "name": "Option A", "risk": "low", "effort": "high"},
                    {"id": "b", "name": "Option B", "risk": "high", "effort": "high"},
                    {"id": "c", "name": "Option C", "risk": "medium", "effort": "high"},
                ]
            },
        )
    )
    assert result.status == "completed"
    assert "Similarities" in result.conclusion
    assert "Differences" in result.conclusion
    assert "effort=high" in result.conclusion or "effort" in result.conclusion


def test_compare_does_not_invent_attributes(
    context_service: ContextService,
    reasoning_engine: ReasoningEngine,
):
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="compare",
            question="Compare A and B",
            context=snapshot,
            constraints={
                "items": [
                    {"name": "A", "cost": "10"},
                    {"name": "B"},
                ]
            },
        )
    )
    assert result.status == "needs_information"
    assert "cost" in result.missing_information
    assert "deadline" not in result.conclusion.lower()
