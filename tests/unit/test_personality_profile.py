from __future__ import annotations

import pytest

from src.sandy.self.personality import (
    DEFAULT_PERSONALITY,
    PersonalityError,
    PersonalityService,
)


def test_default_personality_exists(personality_service: PersonalityService):
    profile = personality_service.get_personality()
    assert profile.communication_style == DEFAULT_PERSONALITY["communication_style"]
    assert profile.verbosity == "medium"
    assert profile.formality == "neutral"
    assert profile.warmth == "warm"
    assert profile.directness == "balanced"
    assert profile.humor == "light"
    assert profile.explanation_depth == "standard"
    assert profile.initiative == "balanced"
    assert profile.version == "1.0.0"


def test_personality_validation(personality_service: PersonalityService):
    with pytest.raises(PersonalityError, match="Invalid warmth"):
        personality_service.update_personality(warmth="ecstatic")
    with pytest.raises(PersonalityError, match="Invalid verbosity"):
        personality_service.update_personality(verbosity="loud")


def test_personality_update_and_version(personality_service: PersonalityService):
    before = personality_service.get_personality()
    updated = personality_service.update_personality(
        verbosity="low",
        humor="none",
        directness="direct",
    )
    assert updated.verbosity == "low"
    assert updated.humor == "none"
    assert updated.directness == "direct"
    assert updated.version != before.version
    assert updated.created_at == before.created_at


def test_personality_reset(personality_service: PersonalityService):
    personality_service.update_personality(verbosity="high", humor="moderate")
    reset = personality_service.reset_personality()
    assert reset.verbosity == "medium"
    assert reset.humor == "light"
    assert reset.version == "1.0.0"


def test_explain_personality(personality_service: PersonalityService):
    explanation = personality_service.explain_personality()
    assert "personality_profile" in explanation
    assert "dimensions" in explanation
    assert explanation["version"] == personality_service.get_personality().version
    assert "reasoning" not in explanation
