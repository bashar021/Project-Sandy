"""Conversation orchestration — persistence + intelligence path (Stage 2F/2G/6/7)."""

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
    from src.sandy.cognition.context.conversation_intelligence import (
        ConversationIntelligenceService,
        ConversationalState,
    )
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
    conversational_state: Any | None = None


class ConversationService:
    """
    Owns conversation persistence.

    Stage 2F: delegates intelligence to IntelligenceOrchestrator.
    Stage 2G/7: optionally records non-blocking learning experiences/signals.
    Stage 6: updates conversation-scoped intelligence state.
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
        conversation_intelligence: ConversationIntelligenceService | None = None,
    ) -> None:
        self.store = store
        self.model = model
        self.context_window = context_window
        self.personality_service = personality_service
        self.intelligence = intelligence
        self.learning = learning
        self.conversation_intelligence = conversation_intelligence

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

    def get_conversational_state(
        self, conversation_id: str
    ) -> ConversationalState | None:
        if self.conversation_intelligence is None:
            return None
        return self.conversation_intelligence.get_state(conversation_id)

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
        - Conversational-intelligence state is analyzed before intelligence,
          but committed only after a successful non-empty model response.
        - On intelligence failure, no assistant message is stored and
          conversational-intelligence state is left unchanged.
        - Learning failure after success does not corrupt the assistant response.
        - Never auto-executes Agency from model text.
        - Conversation state updates never write Memory/Knowledge automatically.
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

        # Analyze without persisting — commit only after successful model turn.
        candidate_state = None
        if self.conversation_intelligence is not None:
            recent_user = [
                m.content
                for m in self.store.get_recent_messages(
                    conversation_id, limit=self.context_window
                )
                if m.role == "user"
            ]
            try:
                candidate_state = self.conversation_intelligence.analyze(
                    conversation_id=conversation_id,
                    user_text=user_content,
                    recent_user_texts=recent_user,
                )
            except Exception:  # noqa: BLE001 — state must not block turns
                candidate_state = None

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
            # Candidate conversational state is discarded (never saved).
            self._raise_intelligence_failure(result)

        response_text = result.response_text.strip()
        if not response_text:
            # Empty response is a failed turn — do not commit conversational state.
            raise ConversationError("Intelligence returned an empty response")

        conversational_state = None
        if (
            candidate_state is not None
            and self.conversation_intelligence is not None
        ):
            try:
                conversational_state = self.conversation_intelligence.save(
                    candidate_state
                )
            except Exception:  # noqa: BLE001 — state must not block turns
                conversational_state = None

        assistant_message = self.store.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=response_text,
        )

        learning_experience_id = self._record_learning_safely(
            request_id=request_id,
            conversation_id=conversation_id,
            user_content=user_content,
            conversational_state=conversational_state,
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
            conversational_state=conversational_state,
        )

    def _record_learning_safely(
        self,
        *,
        request_id: str,
        conversation_id: str,
        user_content: str | None = None,
        conversational_state: Any | None = None,
    ) -> str | None:
        if self.learning is None:
            return None
        try:
            experience = self.learning.record_intelligence_interaction(
                request_id=request_id,
                conversation_id=conversation_id,
                success=True,
            )
            if (
                experience is not None
                and user_content is not None
                and hasattr(self.learning, "ingest_conversation_turn")
            ):
                self.learning.ingest_conversation_turn(
                    request_id=request_id,
                    conversation_id=conversation_id,
                    user_content=user_content,
                    conversational_state=conversational_state,
                    experience_id=experience.experience_id,
                )
            return experience.experience_id if experience is not None else None
        except Exception:  # noqa: BLE001 — learning must not fail the turn
            return None

    def _raise_intelligence_failure(self, result: IntelligenceResult) -> None:
        message = result.error_message or "Intelligence operation failed"
        if result.status == IntelligenceStatus.MODEL_FAILURE:
            error_type = (result.error_type or "").lower()
            if "timeout" in error_type:
                raise ModelTimeoutError(message)
            raise ModelProviderError(message)
        raise ConversationError(message)
