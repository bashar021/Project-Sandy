from __future__ import annotations

import pytest

from src.sandy.cognition.context import ConversationError
from src.sandy.cognition.context import ConversationService


def test_empty_messages_rejected(conversation_service: ConversationService):
    conversation = conversation_service.create_conversation()

    with pytest.raises(ConversationError, match="non-empty"):
        conversation_service.send_message(conversation.conversation_id, "")

    with pytest.raises(ConversationError, match="non-empty"):
        conversation_service.send_message(conversation.conversation_id, "   ")

    history = conversation_service.get_history(conversation.conversation_id)
    assert history == []
