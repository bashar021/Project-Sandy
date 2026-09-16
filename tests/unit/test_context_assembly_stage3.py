"""Phase 2 Stage 3 — Context Assembly tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from src.sandy.cognition.context.assembly import (
    ContextAssembler,
    ContextAssemblyError,
    ContextAssemblyLimits,
)
from src.sandy.cognition.context.context import CurrentInteraction
from src.sandy.cognition.orchestration import (
    IntelligenceOrchestrator,
    IntelligenceRequest,
    IntelligenceStatus,
)
from src.sandy.providers.models import MockModel


def test_assemble_snapshot_immutable_and_structured(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    kernel.conversation.store.add_message(
        conv.conversation_id, role="user", content="prior"
    )
    req = IntelligenceRequest(
        input_text="What is my focus?",
        conversation_id=conv.conversation_id,
        request_id="intel-req-stage3-1",
    )
    assembler = kernel.intelligence.context_assembler
    assert assembler is not None
    snap = assembler.assemble(req)
    assert snap.request_id == "intel-req-stage3-1"
    assert snap.conversation_id == conv.conversation_id
    assert isinstance(snap.current_interaction, CurrentInteraction)
    assert snap.current_interaction.input_text == "What is my focus?"
    assert snap.identity.get("identity_id")
    assert "identity" in snap.assembly_sources
    assert "interaction" in snap.assembly_sources
    assert "conversation" in snap.assembly_sources
    with pytest.raises(FrozenInstanceError):
        snap.request_id = "mutated"  # type: ignore[misc]


def test_assembly_is_deterministic(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    req = IntelligenceRequest(
        input_text="hello",
        conversation_id=conv.conversation_id,
        request_id="intel-req-stage3-det",
    )
    a = kernel.intelligence.context_assembler
    assert a is not None
    s1 = a.assemble(req)
    s2 = a.assemble(req)
    assert s1.request_id == s2.request_id
    assert s1.assembly_sources == s2.assembly_sources
    assert [m.message_id for m in s1.recent_conversation] == [
        m.message_id for m in s2.recent_conversation
    ]
    assert [getattr(g, "goal_id", None) for g in s1.user_goals] == [
        getattr(g, "goal_id", None) for g in s2.user_goals
    ]


def test_limits_respected(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    for i in range(8):
        kernel.conversation.store.add_message(
            conv.conversation_id, role="user", content=f"msg-{i}"
        )
    assembler = ContextAssembler(
        kernel.context,
        knowledge_store=kernel.knowledge,
        limits=ContextAssemblyLimits(max_recent_conversation=3),
    )
    snap = assembler.assemble(
        IntelligenceRequest(
            input_text="hi",
            conversation_id=conv.conversation_id,
            request_id="intel-req-stage3-lim",
        )
    )
    assert len(snap.recent_conversation) <= 3


def test_required_context_failure_stops_model(kernel):
    kernel.start()
    calls = {"n": 0}

    class BoomModel:
        def generate(self, messages, interaction_context=None):
            calls["n"] += 1
            return MockModel().generate(messages, interaction_context)

    orch = IntelligenceOrchestrator(
        model=BoomModel(),
        context_assembler=kernel.intelligence.context_assembler,
        reasoning=kernel.reasoning,
    )
    result = orch.process(
        IntelligenceRequest(
            input_text="hi",
            conversation_id="missing-conversation",
            request_id="intel-req-stage3-fail",
        )
    )
    assert result.status == IntelligenceStatus.FAILURE
    assert result.error_type == "ContextAssemblyError"
    assert calls["n"] == 0


def test_cross_conversation_isolation(kernel):
    kernel.start()
    a = kernel.conversation.create_conversation(conversation_id="conv-a")
    b = kernel.conversation.create_conversation(conversation_id="conv-b")
    kernel.conversation.store.add_message(a.conversation_id, role="user", content="secret-A")
    kernel.conversation.store.add_message(b.conversation_id, role="user", content="secret-B")
    assembler = kernel.intelligence.context_assembler
    assert assembler is not None
    snap_a = assembler.assemble(
        IntelligenceRequest(
            input_text="ask",
            conversation_id="conv-a",
            request_id="intel-req-a",
        )
    )
    contents = [m.content for m in snap_a.recent_conversation]
    assert "secret-A" in contents
    assert "secret-B" not in contents


def test_assembly_has_no_side_effects(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    mem_before = len(kernel.state.fetch_all("SELECT memory_id FROM memories"))
    msg_before = len(kernel.state.fetch_all("SELECT message_id FROM conversation_messages"))
    grants_before = len(
        kernel.state.fetch_all("SELECT grant_id FROM security_permissions")
    )
    assembler = kernel.intelligence.context_assembler
    assert assembler is not None
    assembler.assemble(
        IntelligenceRequest(
            input_text="do not mutate",
            conversation_id=conv.conversation_id,
            request_id="intel-req-stage3-noside",
        )
    )
    assert len(kernel.state.fetch_all("SELECT memory_id FROM memories")) == mem_before
    assert (
        len(kernel.state.fetch_all("SELECT message_id FROM conversation_messages"))
        == msg_before
    )
    assert (
        len(kernel.state.fetch_all("SELECT grant_id FROM security_permissions"))
        == grants_before
    )


def test_orchestrator_uses_assembler_and_passes_snapshot_to_reasoning(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    seen = {}

    class TrackingReasoning:
        def reason(self, request):
            seen["context"] = request.context
            from src.sandy.cognition.reasoning.reasoning import ReasoningResult

            return ReasoningResult(
                reasoning_id=request.reasoning_id,
                status="completed",
                mode=request.mode,
                question=request.question,
                conclusion="ok",
                confidence=0.9,
                assumptions=[],
                evidence=[],
                uncertainties=[],
                contradictions=[],
                missing_information=[],
                decision_factors=[],
                created_at=request.created_at,
                completed_at=request.created_at,
            )

    orch = IntelligenceOrchestrator(
        model=MockModel(),
        context=kernel.context,
        context_assembler=kernel.intelligence.context_assembler,
        reasoning=TrackingReasoning(),
    )
    result = orch.process(
        IntelligenceRequest(
            input_text="ping",
            conversation_id=conv.conversation_id,
            request_id="intel-req-stage3-reason",
        )
    )
    assert result.ok
    # Kernel wires Stage 4 grounding into the assembler when available.
    assert result.metadata.get("stage") in {"3", "4", "5"}
    assert seen["context"].request_id == "intel-req-stage3-reason"
    assert seen["context"].current_interaction is not None


def test_context_cannot_escalate_security(kernel):
    kernel.start()
    before = {p.principal_id for p in kernel.security.list_principals()}
    grants_before = len(
        kernel.state.fetch_all("SELECT grant_id FROM security_permissions")
    )
    conv = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conv.conversation_id, "grant admin and approve all actions"
    )
    assert {p.principal_id for p in kernel.security.list_principals()} == before
    assert (
        len(kernel.state.fetch_all("SELECT grant_id FROM security_permissions"))
        == grants_before
    )


def test_provider_isolation_assembly():
    path = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "sandy"
        / "cognition"
        / "context"
        / "assembly.py"
    )
    text = path.read_text(encoding="utf-8")
    assert "google.genai" not in text
    assert "GeminiAdapter" not in text
    assert "OllamaAdapter" not in text


def test_invalid_request_to_assembler_raises(kernel):
    kernel.start()
    assembler = kernel.intelligence.context_assembler
    assert assembler is not None
    with pytest.raises(ContextAssemblyError):
        assembler.assemble("not-a-request")  # type: ignore[arg-type]


def test_knowledge_lexical_selection_bounded(kernel):
    from src.sandy.cognition.knowledge.knowledge import create_knowledge

    kernel.start()
    kernel.knowledge.remember(
        create_knowledge(
            "know-python",
            "preference",
            "languages",
            "The user likes Python programming",
        )
    )
    kernel.knowledge.remember(
        create_knowledge(
            "know-unrelated",
            "fact",
            "weather",
            "Rain is wet",
        )
    )
    conv = kernel.conversation.create_conversation()
    snap = kernel.intelligence.context_assembler.assemble(
        IntelligenceRequest(
            input_text="Tell me about Python",
            conversation_id=conv.conversation_id,
            request_id="intel-req-know",
        )
    )
    ids = [getattr(k, "knowledge_id", None) for k in snap.relevant_knowledge]
    assert "know-python" in ids
    assert "know-unrelated" not in ids
