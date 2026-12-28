"""Stage 7 fixed corpus: natural wording must preserve deterministic truth."""

from __future__ import annotations

from src.sandy.cognition.orchestration import IntelligenceRequest
from src.sandy.cognition.reasoning import ReasoningRequest


def _chat(kernel, conversation_id: str, text: str) -> str:
    return kernel.conversation.send_message(conversation_id, text).response


def test_stage7_typo_paraphrase_and_question_statement_contract(kernel):
    kernel.start()
    conversation_id = kernel.conversation.create_conversation().conversation_id

    unknown = _chat(kernel, conversation_id, "Who is my firned?")
    assert "don't have information" in unknown.lower()
    assert "should i save" not in unknown.lower()

    proposal = _chat(kernel, conversation_id, "My friend name is Deepak Chauhan.")
    assert "should i save" in proposal.lower()
    assert "saved" in _chat(kernel, conversation_id, "yes").lower()

    known = _chat(kernel, conversation_id, "Who is my firned?")
    assert "Deepak Chauhan is your friend" in known
    assert "should i save" not in known.lower()


def test_stage7_unsupported_correction_never_becomes_current_project(kernel):
    kernel.start()
    conversation_id = kernel.conversation.create_conversation().conversation_id
    response = _chat(
        kernel,
        conversation_id,
        "There is change Deepak Chauhan does not work previsouly on Project OCR with me we worked on Project OCR after leaving Carrum Company.",
    )
    assert "current project" not in response.lower()
    assert "should i save" in response.lower()


def test_stage7_personal_history_uses_structured_decision_and_event_records(kernel):
    kernel.start()
    decision = kernel.decision_store.create_decision(
        "Which deployment path should we use?"
    )
    kernel.context.create_entity(
        "event", "Project Orion deployment", temporal_class="historical"
    )
    conversation_id = kernel.conversation.create_conversation().conversation_id

    for question, expected, source in (
        ("What decision did we record?", "Which deployment path should we use?", "decision"),
        ("What happened in the recent events?", "Project Orion deployment", "world_entity"),
    ):
        request = IntelligenceRequest(
            request_id=f"history-{source}",
            conversation_id=conversation_id,
            input_text=question,
        )
        snapshot = kernel.intelligence.context_assembler.assemble(request)
        result = kernel.reasoning.reason(
            ReasoningRequest(mode="answer", question=question, context=snapshot)
        )
        assert expected in result.conclusion
        assert result.evidence
