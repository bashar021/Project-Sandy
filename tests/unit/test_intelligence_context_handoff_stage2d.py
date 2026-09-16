"""Phase 2 Stage 2D — Context handoff tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.sandy.cognition.orchestration import (
    IntelligenceOrchestrator,
    IntelligenceRequest,
    IntelligenceStatus,
)
from src.sandy.providers.models import ModelMessage, ModelResponse, ModelStatus, MockModel


class _FakeContextService:
    def __init__(self, *, fail: bool = False, snapshot: Any = None):
        self.fail = fail
        self.snapshot = snapshot
        self.calls: list[dict[str, Any]] = []

    def build_context_snapshot(self, conversation_id=None, session_id=None, **kwargs):
        self.calls.append(
            {
                "conversation_id": conversation_id,
                "session_id": session_id,
                **kwargs,
            }
        )
        if self.fail:
            raise RuntimeError("context boom api_key=test-secret-api-key")
        return self.snapshot


class _RecordingModel:
    def __init__(self):
        self.calls = 0

    def generate(self, messages, interaction_context=None):
        self.calls += 1
        return ModelResponse(
            content="ok",
            status=ModelStatus.SUCCESS,
            provider="rec",
            model="m",
        )


def _minimal_snapshot(conversation_id: str = "c1"):
    from src.sandy.cognition.context.context import ContextSnapshot, CurrentSituation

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


def test_valid_request_reaches_context_service():
    ctx = _FakeContextService(snapshot=_minimal_snapshot("conv-d"))
    model = _RecordingModel()
    orch = IntelligenceOrchestrator(model=model, context=ctx)
    req = IntelligenceRequest(
        input_text="Hello",
        conversation_id="conv-d",
        request_id="intel-req-d1",
        interaction_context=object(),
    )
    result = orch.process(req)
    assert result.status == IntelligenceStatus.SUCCESS
    assert len(ctx.calls) == 1
    assert ctx.calls[0]["conversation_id"] == "conv-d"
    assert result.request_id == "intel-req-d1"
    assert result.metadata["pipeline"] == "intelligence"
    assert result.metadata["stage"] == "2d"
    assert model.calls == 1


def test_context_failure_skips_model_and_sanitizes():
    ctx = _FakeContextService(fail=True)
    model = _RecordingModel()
    orch = IntelligenceOrchestrator(model=model, context=ctx)
    result = orch.process(
        IntelligenceRequest(input_text="hi", conversation_id="c1", request_id="r1")
    )
    assert result.status == IntelligenceStatus.FAILURE
    assert model.calls == 0
    assert "test-secret-api-key" not in (result.error_message or "")
    blob = str(result.to_dict())
    assert "test-secret-api-key" not in blob
    assert "context" not in result.metadata or result.metadata.get("phase") == "context"


def test_context_not_placed_in_metadata():
    ctx = _FakeContextService(snapshot=_minimal_snapshot())
    orch = IntelligenceOrchestrator(model=MockModel(), context=ctx)
    result = orch.process(
        IntelligenceRequest(input_text="hi", conversation_id="c1", request_id="r1")
    )
    meta = result.metadata
    assert "recent_conversation" not in meta
    assert "identity" not in meta
    assert "prompt" not in meta
    assert "context" not in meta


def test_orchestrator_does_not_construct_context_service():
    orch = IntelligenceOrchestrator(model=MockModel(), context=_FakeContextService(snapshot=_minimal_snapshot()))
    assert orch.context_service is not None
    # Injected object is used as-is
    assert isinstance(orch.context_service, _FakeContextService)


def test_provider_independence_orchestration_package():
    root = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "sandy"
        / "cognition"
        / "orchestration"
    )
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "google.genai" not in text
        assert "GeminiAdapter" not in text
        assert "OllamaAdapter" not in text
        assert "from google" not in text
