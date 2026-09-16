from __future__ import annotations

import pytest

from src.sandy.cognition.context import ConversationStore
from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.orchestration import IntelligenceOrchestrator
from src.sandy.providers.models import FailingModel, ModelProviderError


def test_model_failure_keeps_user_message_and_no_assistant_reply(
    conversation_store: ConversationStore,
):
    model = FailingModel("boom")
    service = ConversationService(
        store=conversation_store,
        model=model,
        context_window=10,
        intelligence=IntelligenceOrchestrator(model=model),
    )
    conversation = service.create_conversation(conversation_id="fail-model")

    with pytest.raises(ModelProviderError, match="boom"):
        service.send_message(conversation.conversation_id, "Hello Sandy")

    history = service.get_history(conversation.conversation_id)
    assert len(history) == 1
    assert history[0].role == "user"
    assert history[0].content == "Hello Sandy"
    assert all(message.role != "assistant" for message in history)
