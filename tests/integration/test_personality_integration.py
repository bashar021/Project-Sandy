from __future__ import annotations

from src.sandy.cognition.context import ConversationService
from src.sandy.providers.models import MockModel
from src.sandy.self.personality import PersonalityService


def test_conversation_passes_interaction_context(
    conversation_service: ConversationService,
    personality_service: PersonalityService,
):
    model = conversation_service.model
    assert isinstance(model, MockModel)
    conversation = conversation_service.create_conversation(conversation_id="ic-1")
    personality_service.set_interaction_preference(verbosity="low")
    personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="technical",
        tone="direct",
    )
    result = conversation_service.send_message(
        conversation.conversation_id,
        "Explain the plan",
    )
    assert result.interaction_context is not None
    assert result.interaction_context.preferences["verbosity"] == "low"
    assert result.interaction_context.presence["interaction_mode"] == "technical"
    assert model.last_interaction_context is not None
    assert model.last_interaction_context.personality["warmth"] == "warm"
    # Mock response remains deterministic and independent of personality content.
    assert result.response == "Mock response: Explain the plan"


def test_kernel_exposes_personality(kernel):
    kernel.start()
    assert kernel.personality.get_personality().name == "Sandy Default"
    assert kernel.personality_store.get_profile() is not None
    assert kernel.relationship.get_relationship().relationship_type == "user"
    assert kernel.presence.get_presence("missing") is None
    explanation = kernel.personality.explain_personality()
    assert "dimensions" in explanation
