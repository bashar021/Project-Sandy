"""Phase 2 Stage 2G — Learning integration tests."""

from __future__ import annotations

import pytest

from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.learning.learning import LearningError, LearningService
from src.sandy.cognition.orchestration import IntelligenceOrchestrator
from src.sandy.providers.models import MockModel


class _FailingLearning(LearningService):
    def record_intelligence_interaction(self, **kwargs):
        raise LearningError("learning boom")


def test_successful_turn_records_learning_experience(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    before = len(kernel.learning.list_experiences(experience_type="conversation"))
    result = kernel.conversation.send_message(conv.conversation_id, "Hello learning")
    assert result.learning_experience_id is not None
    after = kernel.learning.list_experiences(experience_type="conversation")
    assert len(after) == before + 1
    exp = kernel.learning.get_experience(result.learning_experience_id)
    assert exp is not None
    assert exp.outcome["request_id"] == result.request_id
    assert exp.outcome["conversation_id"] == conv.conversation_id
    # No response/prompt leakage into learning outcome
    assert "Hello learning" not in str(exp.outcome)
    assert result.response not in str(exp.outcome)


def test_learning_not_duplicated_for_same_request_id(kernel):
    kernel.start()
    req = "intel-req-dup-test"
    first = kernel.learning.record_intelligence_interaction(
        request_id=req, conversation_id="c1", success=True
    )
    second = kernel.learning.record_intelligence_interaction(
        request_id=req, conversation_id="c1", success=True
    )
    assert first is not None and second is not None
    assert first.experience_id == second.experience_id


def test_learning_failure_does_not_corrupt_success(conversation_store, state):
    model = MockModel()
    learning = _FailingLearning(state, learning_enabled=True)
    learning.initialize()
    service = ConversationService(
        store=conversation_store,
        model=model,
        intelligence=IntelligenceOrchestrator(model=model),
        learning=learning,
    )
    conv = service.create_conversation()
    result = service.send_message(conv.conversation_id, "still ok")
    assert result.response.startswith("Mock response:")
    assert result.learning_experience_id is None
    history = service.get_history(conv.conversation_id)
    assert [m.role for m in history] == ["user", "assistant"]


def test_model_output_not_auto_written_to_memory_or_knowledge(kernel):
    kernel.start()
    mem_before = len(kernel.state.fetch_all("SELECT memory_id FROM memories"))
    know_before = len(kernel.state.fetch_all("SELECT knowledge_id FROM knowledge"))
    conv = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conv.conversation_id, "Remember that my password is secret"
    )
    assert len(kernel.state.fetch_all("SELECT memory_id FROM memories")) == mem_before
    assert len(kernel.state.fetch_all("SELECT knowledge_id FROM knowledge")) == know_before


def test_explicit_correction_still_works(kernel):
    kernel.start()
    memory = kernel.memory.remember("fact", "Old fact")
    result = kernel.learning.apply_correction(
        "Corrected fact",
        memory_id=memory.memory_id,
        principal_id="user-primary",
    )
    assert result.memory.content == "Corrected fact"
    assert result.signal.signal_type == "user_correction"


def test_intelligence_metadata_excludes_learning_content(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    result = kernel.conversation.send_message(conv.conversation_id, "private feedback")
    meta = result.intelligence_result.metadata if result.intelligence_result else {}
    assert "private feedback" not in str(meta)
    assert "learning" not in meta or meta.get("learning") is None
