from __future__ import annotations

import pytest

from src.sandy.cognition.context import ConversationError, ConversationNotFoundError


def test_create_conversation_has_stable_id_and_timestamps(conversation_store):
    conversation = conversation_store.create_conversation()

    assert conversation.conversation_id.startswith("conversation-")
    assert conversation.created_at
    assert conversation.updated_at
    assert conversation.status == "active"

    loaded = conversation_store.get_conversation(conversation.conversation_id)
    assert loaded == conversation


def test_create_conversation_with_explicit_id(conversation_store):
    conversation = conversation_store.create_conversation(
        conversation_id="conversation-fixed"
    )
    assert conversation.conversation_id == "conversation-fixed"


def test_duplicate_conversation_id_rejected(conversation_store):
    conversation_store.create_conversation(conversation_id="conversation-dup")
    with pytest.raises(ConversationError, match="already exists"):
        conversation_store.create_conversation(conversation_id="conversation-dup")


def test_add_and_get_messages_with_roles_and_order(conversation_store):
    conversation = conversation_store.create_conversation(
        conversation_id="conversation-order"
    )

    m1 = conversation_store.add_message(conversation.conversation_id, "user", "one")
    m2 = conversation_store.add_message(
        conversation.conversation_id, "assistant", "two"
    )
    m3 = conversation_store.add_message(conversation.conversation_id, "user", "three")
    m4 = conversation_store.add_message(
        conversation.conversation_id, "assistant", "four"
    )

    messages = conversation_store.get_messages(conversation.conversation_id)
    assert [message.sequence for message in messages] == [1, 2, 3, 4]
    assert [message.role for message in messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert [message.content for message in messages] == ["one", "two", "three", "four"]
    assert all(message.created_at for message in messages)
    assert m1.message_id != m2.message_id != m3.message_id != m4.message_id


def test_get_message_by_id(conversation_store):
    conversation = conversation_store.create_conversation()
    message = conversation_store.add_message(
        conversation.conversation_id, "user", "hello"
    )
    loaded = conversation_store.get_message(message.message_id)
    assert loaded == message


def test_unknown_conversation_fails_cleanly(conversation_store):
    with pytest.raises(ConversationNotFoundError):
        conversation_store.require_conversation("missing")

    with pytest.raises(ConversationNotFoundError):
        conversation_store.add_message("missing", "user", "hello")

    with pytest.raises(ConversationNotFoundError):
        conversation_store.get_messages("missing")


def test_list_conversations(conversation_store):
    a = conversation_store.create_conversation(conversation_id="list-a")
    b = conversation_store.create_conversation(conversation_id="list-b")
    conversation_store.archive_conversation(b.conversation_id)

    all_conversations = conversation_store.list_conversations()
    assert {item.conversation_id for item in all_conversations} == {"list-a", "list-b"}

    active = conversation_store.list_conversations(status="active")
    assert [item.conversation_id for item in active] == ["list-a"]


def test_archive_and_delete_do_not_corrupt_other_conversations(conversation_store):
    a = conversation_store.create_conversation(conversation_id="keep-a")
    b = conversation_store.create_conversation(conversation_id="drop-b")
    conversation_store.add_message(a.conversation_id, "user", "A message")
    conversation_store.add_message(b.conversation_id, "user", "B message")

    conversation_store.archive_conversation(b.conversation_id)
    conversation_store.delete_conversation(b.conversation_id)

    assert conversation_store.get_conversation(b.conversation_id) is None
    remaining = conversation_store.get_messages(a.conversation_id)
    assert len(remaining) == 1
    assert remaining[0].content == "A message"


def test_duplicate_message_id_rejected(conversation_store):
    conversation = conversation_store.create_conversation()
    conversation_store.add_message(
        conversation.conversation_id,
        "user",
        "first",
        message_id="message-fixed",
    )
    with pytest.raises(ConversationError, match="already exists"):
        conversation_store.add_message(
            conversation.conversation_id,
            "user",
            "second",
            message_id="message-fixed",
        )


def test_invalid_role_rejected(conversation_store):
    conversation = conversation_store.create_conversation()
    with pytest.raises(ConversationError, match="Invalid message role"):
        conversation_store.add_message(conversation.conversation_id, "robot", "hi")
