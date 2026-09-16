from __future__ import annotations

import pytest

from src.sandy.self.personality import PersonalityError, PersonalityService


def test_presence_create_and_get(
    personality_service: PersonalityService,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="pres-a")
    presence = personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="technical",
        tone="direct",
        focus="planning",
    )
    loaded = personality_service.get_presence(conversation.conversation_id)
    assert loaded is not None
    assert loaded.interaction_mode == "technical"
    assert loaded.tone == "direct"
    assert loaded.focus == "planning"
    assert loaded.presence_id == presence.presence_id


def test_presence_conversation_scoping(
    personality_service: PersonalityService,
    conversation_service,
):
    a = conversation_service.create_conversation(conversation_id="pres-scope-a")
    b = conversation_service.create_conversation(conversation_id="pres-scope-b")
    personality_service.set_presence(
        a.conversation_id,
        interaction_mode="technical",
        tone="direct",
    )
    assert personality_service.get_presence(b.conversation_id) is None
    personality_service.set_presence(
        b.conversation_id,
        interaction_mode="supportive",
        tone="warm",
    )
    assert personality_service.get_presence(a.conversation_id).interaction_mode == "technical"
    assert personality_service.get_presence(b.conversation_id).interaction_mode == "supportive"


def test_presence_update_and_clear(
    personality_service: PersonalityService,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="pres-clear")
    personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="focused",
        tone="neutral",
    )
    updated = personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="exploratory",
        tone="casual",
        focus="brainstorm",
    )
    assert updated.interaction_mode == "exploratory"
    assert personality_service.clear_presence(conversation.conversation_id) is True
    assert personality_service.get_presence(conversation.conversation_id) is None


def test_presence_validation(personality_service: PersonalityService):
    with pytest.raises(PersonalityError, match="Invalid interaction_mode"):
        personality_service.set_presence("c1", interaction_mode="moody")
    with pytest.raises(PersonalityError, match="Invalid tone"):
        personality_service.set_presence("c1", tone="melancholy")


def test_explain_presence(
    personality_service: PersonalityService,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="pres-explain")
    personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="planning",
        tone="direct",
    )
    explanation = personality_service.explain_presence(conversation.conversation_id)
    assert explanation["presence"]["interaction_mode"] == "planning"
    assert "personality" in explanation
    assert "preferences" in explanation
    assert "relationship" in explanation
