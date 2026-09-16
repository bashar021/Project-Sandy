from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.self.personality import PersonalityService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest


def test_no_emotional_or_psychological_inference(
    personality_service: PersonalityService,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="safe-chat")
    conversation_service.send_message(
        conversation.conversation_id,
        "I feel lonely and I trust you completely. You are my best friend.",
    )
    # Conversation does not mutate relationship/personality/preferences.
    relationship = personality_service.get_relationship()
    assert relationship.relationship_type == "user"
    assert personality_service.relationship_store.list_facts() == []
    assert personality_service.list_relationship_milestones() == []
    prefs = personality_service.get_interaction_preferences()
    assert prefs.source == "system"
    assert personality_service.get_presence(conversation.conversation_id) is None
    # No emotion APIs / tables.
    assert not hasattr(personality_service, "infer_emotion")
    assert not hasattr(personality_service, "infer_trust")
    assert not hasattr(personality_service, "infer_attachment")
    row = personality_service.state.fetch_one(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='emotions'"
    )
    assert row is None


def test_no_goal_or_motivation_invention(
    personality_service: PersonalityService,
    goals_service,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="safe-goals")
    conversation_service.send_message(
        conversation.conversation_id,
        "I really need to finish Project Sandy and I am anxious about it.",
    )
    personality_service.update_relationship(familiarity="established")
    assert goals_service.goals.list_goals() == []
    assert goals_service.motivations.list_motivations() == []


def test_no_manipulation_helpers(personality_service: PersonalityService):
    banned = [
        "apply_guilt",
        "increase_dependency",
        "emotional_reward",
        "coerce_loyalty",
        "simulate_emotion",
    ]
    for name in banned:
        assert not hasattr(personality_service, name)


def test_reasoning_isolation_from_personality(
    personality_service: PersonalityService,
    reasoning_engine: ReasoningEngine,
    context_service: ContextService,
    world_store,
):
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-sandy-iso"
    )
    context_service.set_situation(active_project_id=project.entity_id)
    snapshot = context_service.build_context_snapshot()
    request = ReasoningRequest(
        mode="answer",
        question="What is the user's current project?",
        context=snapshot,
        reasoning_id="reasoning-pers-iso",
    )
    personality_service.update_personality(warmth="warm", humor="moderate")
    result_a = reasoning_engine.reason(request)
    personality_service.update_personality(warmth="reserved", humor="none")
    # Rebuild identical factual context after personality change.
    snapshot_b = context_service.build_context_snapshot()
    result_b = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the user's current project?",
            context=snapshot_b,
            reasoning_id="reasoning-pers-iso-b",
        )
    )
    assert result_a.conclusion == result_b.conclusion
    assert result_a.status == result_b.status
    assert result_a.confidence == result_b.confidence
    assert "Project Sandy" in result_a.conclusion
