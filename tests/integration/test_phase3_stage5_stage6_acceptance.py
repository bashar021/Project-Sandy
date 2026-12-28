"""Acceptance trail for Phase 3 Stage 5 personal graph and Stage 6 integration."""

from __future__ import annotations

from src.sandy.cognition.orchestration import IntelligenceRequest
from src.sandy.cognition.reasoning import ReasoningRequest
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel


def _chat(kernel, conversation_id: str, text: str) -> str:
    return kernel.conversation.send_message(conversation_id, text).response


def test_confirmed_person_memory_becomes_canonical_graph_and_chat_answer(kernel):
    kernel.start()
    conversation_id = kernel.conversation.create_conversation().conversation_id

    assert "should i save" in _chat(
        kernel,
        conversation_id,
        "Deepak Chauhan is my friend, colleague at Carrum company, and working on Project Beta.",
    ).lower()
    assert "saved" in _chat(kernel, conversation_id, "yes").lower()

    answer = _chat(kernel, conversation_id, "Tell me about Deepak.")
    assert "Deepak Chauhan" in answer
    assert "friend" in answer
    assert "colleague" in answer
    assert "Carrum company" in answer
    assert _chat(kernel, conversation_id, "What is my friend's name?") == (
        "Based on confirmed memory: Deepak Chauhan is your friend."
    )
    assert "Deepak Chauhan works on Project Beta" in _chat(
        kernel, conversation_id, "Which colleague works on Project Beta?"
    )


def test_alias_ambiguity_is_explicit_and_context_reasoning_receives_graph(kernel):
    kernel.start()
    graph = kernel.knowledge_graph
    graph.ensure_entity("person", "Deepak Chauhan", aliases=("Deepak",))
    graph.ensure_entity("person", "Deepak Singh", aliases=("Deepak",))

    assert graph.describe_person("Deepak") == (
        "I found multiple people named Deepak: Deepak Chauhan, Deepak Singh. Please clarify."
    )

    conversation_id = kernel.conversation.create_conversation().conversation_id
    _chat(kernel, conversation_id, "Deepak Chauhan is my friend.")
    _chat(kernel, conversation_id, "yes")
    request = IntelligenceRequest(
        request_id="stage5-stage6-graph-context",
        conversation_id=conversation_id,
        input_text="Who is Deepak Chauhan?",
    )
    snapshot = kernel.intelligence.context_assembler.assemble(request)
    assert snapshot.relevant_personal_knowledge
    assert "personal_knowledge_graph" in snapshot.assembly_sources
    result = kernel.reasoning.reason(
        ReasoningRequest(
            mode="answer",
            question=request.input_text,
            context=snapshot,
        )
    )
    assert "Deepak Chauhan" in result.conclusion
    assert result.evidence[0].source_type == "personal_knowledge_graph"


def test_historical_person_project_work_requires_confirmation_and_is_queryable(kernel):
    """Regression trail from the Stage 5 OCR real-world conversation."""
    kernel.start()
    conversation_id = kernel.conversation.create_conversation().conversation_id

    _chat(kernel, conversation_id, "Deepak Chauhan is my friend.")
    _chat(kernel, conversation_id, "yes")
    proposal = _chat(
        kernel,
        conversation_id,
        "This Deepak Chauhan also worked with me on Project OCR apart from the company.",
    )
    assert proposal == (
        "I can save that Deepak Chauhan previously worked with you on Project OCR. "
        "Should I save it as durable memory?"
    )
    assert "Project Beta" not in proposal
    assert "saved" in _chat(kernel, conversation_id, "yes").lower()

    person_answer = _chat(
        kernel,
        conversation_id,
        "Do you know on which project Deepak Chauhan worked with me?",
    )
    assert "Deepak Chauhan" in person_answer
    assert "Project OCR" in person_answer
    assert "previously worked with you" in person_answer
    assert "Project OCR" in _chat(
        kernel, conversation_id, "Do you know about Project OCR?"
    )

    second_proposal = _chat(
        kernel,
        conversation_id,
        "Deepak Chauhan who is my friend is also worked on Project Atlas with me.",
    )
    assert "Project Atlas" in second_proposal
    assert "should i save" in second_proposal.lower()


def test_historical_relationship_timeline_correction_is_not_a_current_project(kernel):
    kernel.start()
    conversation_id = kernel.conversation.create_conversation().conversation_id
    _chat(kernel, conversation_id, "Deepak Chauhan worked with me on Project OCR.")
    _chat(kernel, conversation_id, "yes")

    proposal = _chat(
        kernel,
        conversation_id,
        "There is change Deepak Chauhan does not work previsouly on Project OCR with me we worked on Project OCR after leaving Carrum Company.",
    )
    assert "after leaving Carrum Company" in proposal
    assert "should i save" in proposal.lower()
    assert "current project" not in proposal.lower()
    assert "saved" in _chat(kernel, conversation_id, "yes").lower()

    answer = _chat(kernel, conversation_id, "Tell me about Deepak Chauhan.")
    assert "Project OCR" in answer
    assert "after leaving Carrum Company" in answer


def test_relationship_timeline_survives_restart_without_creating_current_project(tmp_path):
    data_dir = tmp_path / "timeline-restart"
    config = SandyConfig(data_dir=data_dir)
    first = create_kernel(config=config, model=MockModel())
    first.start()
    conversation_id = first.conversation.create_conversation().conversation_id
    _chat(first, conversation_id, "Deepak Chauhan worked with me on Project OCR.")
    _chat(first, conversation_id, "yes")
    _chat(
        first,
        conversation_id,
        "There is change Deepak Chauhan does not work previsouly on Project OCR with me we worked on Project OCR after leaving Carrum Company.",
    )
    _chat(first, conversation_id, "yes")
    first.shutdown()

    restarted = create_kernel(config=config, model=MockModel())
    restarted.start()
    next_conversation = restarted.conversation.create_conversation().conversation_id
    answer = _chat(restarted, next_conversation, "Tell me about Deepak Chauhan.")
    assert "Project OCR" in answer
    assert "after leaving Carrum Company" in answer
    assert "No current project" in _chat(
        restarted, next_conversation, "What is my current project?"
    )
