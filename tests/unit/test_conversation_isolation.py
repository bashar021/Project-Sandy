from __future__ import annotations

from src.sandy.cognition.context import ConversationStore


def test_conversation_isolation(conversation_store: ConversationStore):
    conversation_a = conversation_store.create_conversation(
        conversation_id="conversation-A"
    )
    conversation_b = conversation_store.create_conversation(
        conversation_id="conversation-B"
    )

    conversation_store.add_message(
        conversation_a.conversation_id, "user", "A-specific message"
    )
    conversation_store.add_message(
        conversation_b.conversation_id, "user", "B-specific message"
    )

    messages_a = conversation_store.get_messages(conversation_a.conversation_id)
    messages_b = conversation_store.get_messages(conversation_b.conversation_id)

    assert [message.content for message in messages_a] == ["A-specific message"]
    assert [message.content for message in messages_b] == ["B-specific message"]
    assert all(message.conversation_id == "conversation-A" for message in messages_a)
    assert all(message.conversation_id == "conversation-B" for message in messages_b)
