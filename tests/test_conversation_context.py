from __future__ import annotations

from src.sandy.conversation_service import ConversationService


def test_short_term_context_window(conversation_service: ConversationService):
    conversation = conversation_service.create_conversation(
        conversation_id="context-window"
    )
    conversation_id = conversation.conversation_id

    # Persist five messages directly so context is independent of model replies.
    store = conversation_service.store
    store.add_message(conversation_id, "user", "m1")
    store.add_message(conversation_id, "assistant", "m2")
    store.add_message(conversation_id, "user", "m3")
    store.add_message(conversation_id, "assistant", "m4")
    store.add_message(conversation_id, "user", "m5")

    recent = conversation_service.build_short_term_context(conversation_id)
    assert [message.content for message in recent] == ["m3", "m4", "m5"]
    assert [message.sequence for message in recent] == [3, 4, 5]
    assert all(message.conversation_id == conversation_id for message in recent)

    other = conversation_service.create_conversation(conversation_id="other-context")
    store.add_message(other.conversation_id, "user", "other-only")
    recent_other = conversation_service.build_short_term_context(other.conversation_id)
    assert [message.content for message in recent_other] == ["other-only"]
