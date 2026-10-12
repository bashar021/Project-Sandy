"""Stage 3 — Conversational-intelligence state commits only after model success."""

from __future__ import annotations

from typing import Any

import pytest

from src.sandy.cognition.context.conversation import ConversationError
from src.sandy.cognition.context.conversation_intelligence import ConversationalState
from src.sandy.providers.models import (
    FailingModel,
    ModelInvalidResponseError,
    ModelMessage,
    ModelProviderError,
    ModelResponse,
    ModelStatus,
    ModelUsage,
)


class EmptyContentModel:
    """Returns a SUCCESS ModelResponse with empty content (ok=False)."""

    provider_name = "empty"
    model_name = "empty"

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: Any = None,
    ) -> ModelResponse:
        return ModelResponse(
            content="",
            status=ModelStatus.SUCCESS,
            finish_reason="stop",
            usage=ModelUsage(input_tokens=0, output_tokens=0, total_tokens=0),
            provider=self.provider_name,
            model=self.model_name,
        )


class RaisingEmptyModel:
    """Mirrors provider empty-content failure (raises ModelInvalidResponseError)."""

    provider_name = "fake-provider"
    model_name = "empty-raiser"

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: Any = None,
    ) -> ModelResponse:
        raise ModelInvalidResponseError(
            "Provider returned empty content", provider="fake-provider"
        )


def test_analyze_does_not_persist(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    ci = kernel.conversation.conversation_intelligence
    assert ci is not None
    assert ci.get_state(conv.conversation_id) is None

    candidate = ci.analyze(
        conversation_id=conv.conversation_id,
        user_text="Lets talk about Project Alpha",
        recent_user_texts=["Lets talk about Project Alpha"],
    )
    assert isinstance(candidate, ConversationalState)
    assert candidate.turn_count == 1
    # Not persisted until save().
    assert ci.get_state(conv.conversation_id) is None

    saved = ci.save(candidate)
    loaded = ci.get_state(conv.conversation_id)
    assert loaded is not None
    assert loaded.turn_count == saved.turn_count == 1


def test_analyze_and_save_compatibility_still_persists(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    ci = kernel.conversation.conversation_intelligence
    assert ci is not None
    saved = ci.analyze_and_save(
        conversation_id=conv.conversation_id,
        user_text="Lets talk about caching",
        recent_user_texts=["Lets talk about caching"],
    )
    loaded = ci.get_state(conv.conversation_id)
    assert loaded is not None
    assert loaded.turn_count == saved.turn_count == 1


def test_successful_turn_commits_conversational_state(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    assert kernel.conversation.get_conversational_state(conv.conversation_id) is None

    turn = kernel.conversation.send_message(
        conv.conversation_id, "Lets talk about Project Sandy"
    )
    assert turn.response
    assert turn.assistant_message is not None
    state = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert state is not None
    assert state.turn_count == 1
    assert turn.conversational_state is not None
    assert turn.conversational_state.turn_count == 1
    # User + assistant persisted.
    history = kernel.conversation.get_history(conv.conversation_id)
    roles = [m.role for m in history]
    assert roles.count("user") == 1
    assert roles.count("assistant") == 1


def test_failed_model_turn_does_not_commit_conversational_state(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    # Establish durable prior state via a successful turn.
    kernel.conversation.send_message(
        conv.conversation_id, "Lets talk about Project Alpha"
    )
    prior = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert prior is not None
    prior_topic = prior.current_topic
    prior_turn_count = prior.turn_count

    # Swap in a failing model for the next turn.
    kernel.conversation.intelligence._model = FailingModel("boom")

    with pytest.raises(ModelProviderError):
        kernel.conversation.send_message(
            conv.conversation_id,
            "You know Rahul, right?",
        )

    after = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert after is not None
    assert after.turn_count == prior_turn_count
    assert after.current_topic == prior_topic
    assert after.to_dict() == prior.to_dict()

    # User message may remain; assistant must not.
    history = kernel.conversation.get_history(conv.conversation_id)
    assert any(m.role == "user" and "Rahul" in m.content for m in history)
    assert not any(
        m.role == "assistant" and "Rahul" in (m.content or "") for m in history
    )


def test_rahul_failed_turn_does_not_overwrite_prior_state(kernel):
    """Regression: failed Rahul analysis must not become durable state."""
    kernel.start()
    conv = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conv.conversation_id, "Lets talk about Project Alpha"
    )
    prior = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert prior is not None

    kernel.conversation.intelligence._model = RaisingEmptyModel()
    with pytest.raises((ModelProviderError, ModelInvalidResponseError)):
        kernel.conversation.send_message(
            conv.conversation_id,
            "Tell me everything you remember about my business partner Rahul.",
        )

    after = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert after is not None
    assert after.to_dict() == prior.to_dict()
    assert "rahul" not in (after.current_topic or "").lower()
    assert after.turn_count == prior.turn_count


def test_empty_response_does_not_commit_conversational_state(kernel):
    kernel.start()
    conv = kernel.conversation.create_conversation()
    kernel.conversation.send_message(conv.conversation_id, "Lets talk about caching")
    prior = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert prior is not None

    # Model returns SUCCESS with empty content → IntelligenceResult not ok /
    # or ConversationError for empty response_text depending on normalize path.
    kernel.conversation.intelligence._model = EmptyContentModel()

    with pytest.raises((ConversationError, ModelProviderError)):
        kernel.conversation.send_message(
            conv.conversation_id, "My favorite programming language is Rust."
        )

    after = kernel.conversation.get_conversational_state(conv.conversation_id)
    assert after is not None
    assert after.to_dict() == prior.to_dict()
    # User message may remain; no new assistant for the failed turn.
    history = kernel.conversation.get_history(conv.conversation_id)
    assert any("Rust" in m.content for m in history if m.role == "user")
    assert not any("Rust" in (m.content or "") for m in history if m.role == "assistant")
