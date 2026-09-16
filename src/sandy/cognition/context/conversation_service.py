from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.context.conversation import (
    Conversation,
    ConversationError,
    ConversationMessage,
    ConversationStore,
)
from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelMessage,
    ModelResponse,
    ModelStatus,
)

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext, PersonalityService


@dataclass(frozen=True)
class ConversationTurnResult:
    """Observable result of one user → assistant conversation turn."""

    conversation_id: str
    user_message: ConversationMessage
    assistant_message: ConversationMessage
    response: str
    interaction_context: Any | None = None


class ConversationService:
    """Orchestrates conversation persistence, short-term context, and the model."""

    def __init__(
        self,
        store: ConversationStore,
        model: ModelInterface,
        context_window: int = 20,
        personality_service: PersonalityService | None = None,
    ) -> None:
        self.store = store
        self.model = model
        self.context_window = context_window
        self.personality_service = personality_service

    def create_conversation(
        self,
        conversation_id: str | None = None,
    ) -> Conversation:
        return self.store.create_conversation(conversation_id=conversation_id)

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        return self.store.get_conversation(conversation_id)

    def list_conversations(self, status: str | None = None) -> list[Conversation]:
        return self.store.list_conversations(status=status)

    def get_history(self, conversation_id: str) -> list[ConversationMessage]:
        return self.store.get_messages(conversation_id)

    def build_short_term_context(
        self,
        conversation_id: str,
        limit: int | None = None,
    ) -> list[ConversationMessage]:
        window = self.context_window if limit is None else limit
        return self.store.get_recent_messages(conversation_id, limit=window)

    def build_interaction_context(
        self,
        conversation_id: str,
    ) -> InteractionContext | None:
        if self.personality_service is None:
            return None
        return self.personality_service.build_interaction_context(conversation_id)

    def send_message(
        self,
        conversation_id: str,
        user_content: str,
    ) -> ConversationTurnResult:
        """
        Process one conversational turn.

        Failure policy:
        - Empty/whitespace input is rejected and not persisted.
        - User message is persisted before the model is called.
        - If the model fails, no assistant message is stored and the error
          propagates so the failure remains observable.
        """
        if not isinstance(user_content, str) or not user_content.strip():
            raise ConversationError("Message content must be non-empty")

        # Ensure conversation exists before writing.
        self.store.require_conversation(conversation_id)

        user_message = self.store.add_message(
            conversation_id=conversation_id,
            role="user",
            content=user_content,
        )

        recent = self.build_short_term_context(conversation_id)
        model_messages = [
            ModelMessage(role=message.role, content=message.content)
            for message in recent
        ]
        interaction_context = self.build_interaction_context(conversation_id)

        try:
            model_result = self.model.generate(
                model_messages,
                interaction_context=interaction_context,
            )
        except ModelError:
            # User message remains; no fake assistant reply is written.
            raise
        except Exception:
            # Unexpected provider leakage — still fail closed without assistant write.
            raise

        response_text = _extract_response_text(model_result)
        if not response_text.strip():
            raise ConversationError("Model returned an empty response")

        assistant_message = self.store.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=response_text,
        )

        return ConversationTurnResult(
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_message=assistant_message,
            response=response_text,
            interaction_context=interaction_context,
        )


def _extract_response_text(model_result: ModelResponse | str) -> str:
    """Accept ModelResponse (preferred) or legacy plain string."""
    if isinstance(model_result, ModelResponse):
        if model_result.status != ModelStatus.SUCCESS:
            raise ConversationError(
                model_result.error_message
                or f"Model returned status {model_result.status.value}"
            )
        return model_result.content
    if isinstance(model_result, str):
        return model_result
    raise ConversationError("Model returned an unsupported response type")
