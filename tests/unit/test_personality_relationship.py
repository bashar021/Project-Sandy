from __future__ import annotations

import pytest

from src.sandy.self.personality import PersonalityError, PersonalityService


def test_default_relationship(personality_service: PersonalityService):
    relationship = personality_service.get_relationship()
    assert relationship.relationship_type == "user"
    assert relationship.subject_id == "user-primary"
    assert relationship.familiarity == "new"


def test_update_relationship_explicit(personality_service: PersonalityService):
    updated = personality_service.update_relationship(
        relationship_type="collaborator",
        familiarity="established",
        communication_notes="Prefers structured technical discussion.",
    )
    assert updated.relationship_type == "collaborator"
    assert updated.familiarity == "established"
    assert updated.source == "explicit"


def test_relationship_rejects_social_labels(personality_service: PersonalityService):
    with pytest.raises(PersonalityError, match="operational category"):
        personality_service.update_relationship(relationship_type="friend")


def test_relationship_facts(personality_service: PersonalityService):
    fact = personality_service.add_relationship_fact(
        "The user prefers concise technical explanations.",
        source="explicit",
    )
    facts = personality_service.relationship_store.list_facts()
    assert any(item.fact_id == fact.fact_id for item in facts)
    assert personality_service.remove_relationship_fact(fact.fact_id) is True
    assert personality_service.relationship_store.list_facts() == []


def test_relationship_milestones(personality_service: PersonalityService):
    milestone = personality_service.add_relationship_milestone(
        "first_conversation",
        "First conversation recorded",
        conversation_id="conv-1",
        source="system",
    )
    listed = personality_service.list_relationship_milestones()
    assert listed[0].milestone_id == milestone.milestone_id
    assert listed[0].milestone_type == "first_conversation"


def test_milestone_validation(personality_service: PersonalityService):
    with pytest.raises(PersonalityError, match="Invalid milestone_type"):
        personality_service.add_relationship_milestone(
            "fell_in_love",
            "Not allowed",
        )


def test_explain_relationship(personality_service: PersonalityService):
    personality_service.add_relationship_fact("User wants direct answers.")
    personality_service.add_relationship_milestone(
        "preference_updated",
        "User set verbosity preference",
    )
    explanation = personality_service.explain_relationship()
    assert explanation["relationship_profile"]["relationship_type"] == "user"
    assert len(explanation["facts"]) == 1
    assert len(explanation["milestones"]) == 1
    assert "emotion" not in explanation
    assert "trust_score" not in explanation
