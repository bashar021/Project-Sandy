from __future__ import annotations

from src.sandy.cognition.context import ConversationStore


def test_message_ordering_is_deterministic(conversation_store: ConversationStore):
    conversation = conversation_store.create_conversation(conversation_id="ordered")

    conversation_store.add_message(conversation.conversation_id, "user", "1 user")
    conversation_store.add_message(
        conversation.conversation_id, "assistant", "2 assistant"
    )
    conversation_store.add_message(conversation.conversation_id, "user", "3 user")
    conversation_store.add_message(
        conversation.conversation_id, "assistant", "4 assistant"
    )

    messages = conversation_store.get_messages(conversation.conversation_id)
    assert [message.content for message in messages] == [
        "1 user",
        "2 assistant",
        "3 user",
        "4 assistant",
    ]
    assert [message.sequence for message in messages] == [1, 2, 3, 4]
