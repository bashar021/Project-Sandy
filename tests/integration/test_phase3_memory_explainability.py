"""Phase 3 explainability and bounded input-normalization acceptance."""

from __future__ import annotations


def _chat(kernel, conversation_id: str, text: str) -> str:
    return kernel.conversation.send_message(conversation_id, text).response


def test_previous_project_explanation_uses_superseded_record_provenance(kernel) -> None:
    kernel.start()
    conversation = kernel.conversation.create_conversation()

    for project in ("Project Alpha", "Project Beta"):
        assert "Should I save" in _chat(
            kernel,
            conversation.conversation_id,
            f"My current project is {project}.",
        )
        assert "Saved." in _chat(kernel, conversation.conversation_id, "Yes.")

    previous = _chat(
        kernel,
        conversation.conversation_id,
        "What was my previous project?",
    )
    explanation = _chat(
        kernel,
        conversation.conversation_id,
        "Why do you believe that?",
    )

    assert "Project Alpha" in previous
    assert "Project Beta" not in previous
    assert "Project Alpha" in explanation
    assert "explicitly confirmed in conversation" in explanation
    assert "lifecycle status is superseded" in explanation
    assert "superseded by record" in explanation
    assert "direct record" in explanation
    assert explanation != "I am Sandy."


def test_common_currently_misspelling_creates_project_proposal_not_missing_answer(
    kernel,
) -> None:
    kernel.start()
    conversation = kernel.conversation.create_conversation()

    proposal = _chat(
        kernel,
        conversation.conversation_id,
        "I am working currenly on Project Orion.",
    )
    assert "Project Orion" in proposal
    assert "Should I save" in proposal

    pending = _chat(
        kernel,
        conversation.conversation_id,
        "What is my current project?",
    )
    assert "Project Orion has not been saved yet" in pending


def test_semantic_career_question_uses_confirmed_profession_memory(kernel) -> None:
    kernel.start()
    conversation = kernel.conversation.create_conversation()

    _chat(
        kernel,
        conversation.conversation_id,
        "My profession is software engineering.",
    )
    _chat(kernel, conversation.conversation_id, "Yes.")

    response = _chat(kernel, conversation.conversation_id, "What is my career?")
    assert response == (
        "Based on confirmed memory: Your profession is software engineering."
    )
