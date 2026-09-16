from __future__ import annotations

from src.sandy.conversation_service import ConversationService


def test_end_to_end_conversation_with_mock_model(
    conversation_service: ConversationService,
):
    conversation = conversation_service.create_conversation(
        conversation_id="e2e-mock"
    )

    first = conversation_service.send_message(
        conversation.conversation_id, "Hello Sandy"
    )
    assert first.response == "Mock response: Hello Sandy"

    second = conversation_service.send_message(
        conversation.conversation_id, "How are you?"
    )
    assert second.response == "Mock response: How are you?"

    history = conversation_service.get_history(conversation.conversation_id)
    assert [message.role for message in history] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert [message.content for message in history] == [
        "Hello Sandy",
        "Mock response: Hello Sandy",
        "How are you?",
        "Mock response: How are you?",
    ]
