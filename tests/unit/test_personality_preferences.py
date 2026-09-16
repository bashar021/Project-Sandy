from __future__ import annotations

import pytest

from src.sandy.self.personality import DEFAULT_PREFERENCES, PersonalityError, PersonalityService


def test_default_preferences(personality_service: PersonalityService):
    prefs = personality_service.get_interaction_preferences()
    assert prefs.verbosity == DEFAULT_PREFERENCES["verbosity"]
    assert prefs.source == "system"


def test_set_and_clear_preference(personality_service: PersonalityService):
    updated = personality_service.set_interaction_preference(
        verbosity="low",
        response_style="technical",
        technical_depth="detailed",
    )
    assert updated.verbosity == "low"
    assert updated.response_style == "technical"
    assert updated.source == "explicit"

    cleared = personality_service.clear_interaction_preference("verbosity")
    assert cleared.verbosity == DEFAULT_PREFERENCES["verbosity"]
    assert cleared.response_style == "technical"


def test_reset_preferences(personality_service: PersonalityService):
    personality_service.set_interaction_preference(verbosity="high", language="fr")
    reset = personality_service.reset_interaction_preferences()
    assert reset.verbosity == "medium"
    assert reset.language == "en"
    assert reset.source == "system"


def test_preference_validation(personality_service: PersonalityService):
    with pytest.raises(PersonalityError, match="Invalid verbosity"):
        personality_service.set_interaction_preference(verbosity="chatty")


def test_preference_isolation_from_personality(personality_service: PersonalityService):
    personality_before = personality_service.get_personality()
    personality_service.set_interaction_preference(verbosity="low")
    personality_after = personality_service.get_personality()
    assert personality_before.to_dict() == personality_after.to_dict()

    prefs_before = personality_service.get_interaction_preferences()
    personality_service.update_personality(verbosity="high", warmth="reserved")
    prefs_after = personality_service.get_interaction_preferences()
    assert prefs_before.verbosity == prefs_after.verbosity
    assert prefs_before.to_dict() == prefs_after.to_dict()


def test_explain_preferences(personality_service: PersonalityService):
    personality_service.set_interaction_preference(verbosity="low")
    explanation = personality_service.explain_preferences()
    assert explanation["source"] == "explicit"
    assert explanation["interaction_preferences"]["verbosity"] == "low"
