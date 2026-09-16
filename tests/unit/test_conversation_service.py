from __future__ import annotations

import pytest

from src.sandy.cognition.context import ConversationError
from src.sandy.cognition.context import ConversationService
from src.sandy.providers.models import MockModel, ModelMessage


def test_mock_model_is_deterministic():
    model = MockModel()
    response = model.generate([ModelMessage(role="user", content="Hello Sandy")])
    assert response.content == "Mock response: Hello Sandy"
    assert response.provider == "mock"


def test_send_message_updates_conversation_timestamp(
    conversation_service: ConversationService,
):
    conversation = conversation_service.create_conversation()
    before = conversation.updated_at

    conversation_service.send_message(conversation.conversation_id, "ping")
    after = conversation_service.get_conversation(conversation.conversation_id)
    assert after is not None
    assert after.updated_at >= before


def test_conversation_not_written_into_memory(kernel):
    kernel.start()
    conversation = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conversation.conversation_id,
        "Do not promote me to memory",
    )

    memories = kernel.memory.recall_all()
    assert all(
        "Do not promote me to memory" not in memory.content for memory in memories
    )


def test_invalid_context_limit(conversation_service: ConversationService):
    conversation = conversation_service.create_conversation()
    with pytest.raises(ConversationError):
        conversation_service.build_short_term_context(
            conversation.conversation_id,
            limit=0,
        )
