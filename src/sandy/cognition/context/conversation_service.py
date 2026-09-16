"""Conversation orchestration — persistence + intelligence path (Stage 2F/2G)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.context.conversation import (
    Conversation,
    ConversationError,
    ConversationMessage,
    ConversationStore,
)
from src.sandy.cognition.orchestration import (
    IntelligenceOrchestrator,
    IntelligenceRequest,
    IntelligenceResult,
    IntelligenceStatus,
    new_intelligence_request_id,
)
from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelProviderError,
    ModelTimeoutError,
)

if TYPE_CHECKING:
    from src.sandy.cognition.learning.learning import LearningService
    from src.sandy.self.personality.personality import InteractionContext, PersonalityService


@dataclass(frozen=True)
class ConversationTurnResult:
    """Observable result of one user → assistant conversation turn."""

    conversation_id: str
    user_message: ConversationMessage
    assistant_message: ConversationMessage
    response: str
    interaction_context: Any | None = None
    request_id: str | None = None
    intelligence_result: IntelligenceResult | None = None
    learning_experience_id: str | None = None


class ConversationService:
    """
    Owns conversation persistence.

    Stage 2F: delegates intelligence to IntelligenceOrchestrator.
    Stage 2G: optionally records a non-blocking learning experience.
    Does not assemble context, run reasoning, execute Agency, or call SDKs.
    """

    def __init__(
        self,
        store: ConversationStore,
        model: ModelInterface,
        context_window: int = 20,
        personality_service: PersonalityService | None = None,
        intelligence: IntelligenceOrchestrator | None = None,
        learning: LearningService | None = None,
    ) -> None:
        self.store = store
        self.model = model
        self.context_window = context_window
        self.personality_service = personality_service
        self.intelligence = intelligence
        self.learning = learning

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
        Process one conversational turn via IntelligenceOrchestrator.

        Failure policy:
        - Empty/whitespace input is rejected and not persisted.
        - User message is persisted before intelligence is called.
        - On intelligence failure, no assistant message is stored.
        - Learning failure after success does not corrupt the assistant response.
        - Never auto-executes Agency from model text.
        """
        if not isinstance(user_content, str) or not user_content.strip():
            raise ConversationError("Message content must be non-empty")

        if self.intelligence is None:
            raise ConversationError(
                "IntelligenceOrchestrator is required for conversation turns"
            )

        self.store.require_conversation(conversation_id)

        user_message = self.store.add_message(
            conversation_id=conversation_id,
            role="user",
            content=user_content,
        )

        interaction_context = self.build_interaction_context(conversation_id)
        request_id = new_intelligence_request_id()
        request = IntelligenceRequest(
            input_text=user_content,
            conversation_id=conversation_id,
            request_id=request_id,
            interaction_context=interaction_context,
        )

        try:
            result = self.intelligence.process(request)
        except ModelError:
            raise
        except Exception:
            raise

        if not result.ok:
            self._raise_intelligence_failure(result)

        response_text = result.response_text.strip()
        if not response_text:
            raise ConversationError("Intelligence returned an empty response")

        assistant_message = self.store.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=response_text,
        )

        learning_experience_id = self._record_learning_safely(
            request_id=request_id,
            conversation_id=conversation_id,
        )

        return ConversationTurnResult(
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_message=assistant_message,
            response=response_text,
            interaction_context=interaction_context,
            request_id=request_id,
            intelligence_result=result,
            learning_experience_id=learning_experience_id,
        )

    def _record_learning_safely(
        self,
        *,
        request_id: str,
        conversation_id: str,
    ) -> str | None:
        """Stage 2G: non-blocking learning. Never writes Memory/Knowledge."""
        if self.learning is None:
            return None
        try:
            experience = self.learning.record_intelligence_interaction(
                request_id=request_id,
                conversation_id=conversation_id,
                success=True,
            )
            return experience.experience_id if experience is not None else None
        except Exception:  # noqa: BLE001 — learning must not reverse success
            return None

    @staticmethod
    def _raise_intelligence_failure(result: IntelligenceResult) -> None:
        message = result.error_message or f"Intelligence status={result.status.value}"
        provider = (
            result.model_response.provider
            if result.model_response is not None
            else None
        )
        if result.status == IntelligenceStatus.MODEL_FAILURE:
            if result.error_type == "ModelTimeoutError":
                raise ModelTimeoutError(message, provider=provider)
            raise ModelProviderError(message, provider=provider)
        if result.status == IntelligenceStatus.VALIDATION_FAILURE:
            raise ConversationError(message)
        raise ConversationError(message)
