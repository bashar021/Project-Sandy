from src.sandy.cognition.interaction import (
    InteractionIntent,
    InteractionRequestError,
    ResponseMode,
    classify_interaction,
    normalize_interaction,
    select_response_mode,
)


def test_stage1_normalizes_and_strips_authority_metadata() -> None:
    request = normalize_interaction(
        "  hello Sandy  ",
        interface_id="interface-text",
        session_id="session-1",
        conversation_id="conversation-1",
        metadata={"locale": "en-IN", "approval": "approved"},
    )
    assert request.content == "hello Sandy"
    assert request.metadata == {"locale": "en-IN"}
    assert request.to_dict()["conversation_id"] == "conversation-1"


def test_stage1_rejects_empty_input() -> None:
    try:
        normalize_interaction(
            " ", interface_id="text", session_id="s", conversation_id=None
        )
    except InteractionRequestError as exc:
        assert "content" in str(exc)
    else:
        raise AssertionError("empty interaction was accepted")


def test_stage2_classifies_presentation_without_execution() -> None:
    assert classify_interaction("What is my current project?") is InteractionIntent.ANSWER
    assert classify_interaction("Summarize the meeting") is InteractionIntent.SUMMARIZE
    assert classify_interaction("Draft a professional reply") is InteractionIntent.DRAFT
    assert classify_interaction("Be quiet, do not interrupt") is InteractionIntent.SILENCE
    assert classify_interaction("Send an email to Alex") is InteractionIntent.ACTION_PROPOSAL
    assert classify_interaction("Reply politely to this message") is InteractionIntent.REPLY
    assert classify_interaction("Rewrite this to be less aggressive") is InteractionIntent.REWRITE
    assert classify_interaction("Translate this into Hindi") is InteractionIntent.TRANSLATE


def test_stage2_selects_explicit_response_modes() -> None:
    assert select_response_mode("Answer briefly") is ResponseMode.SHORT
    assert select_response_mode("Explain this step by step") is ResponseMode.DETAILED
    assert select_response_mode("Draft a response") is ResponseMode.DRAFT
    assert select_response_mode("Send the file") is ResponseMode.PROPOSAL
    assert select_response_mode("Stay silent") is ResponseMode.SILENT
