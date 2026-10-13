"""Conversation orchestration — persistence + intelligence path (Stage 2F/2G/6/7)."""

from __future__ import annotations

import re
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
from src.sandy.cognition.memory.conversation_memory import (
    MemoryProposal,
    confirmation_state,
    extract_memory_proposal,
    is_memory_query,
    is_current_project_query,
    is_memory_explanation_query,
    is_project_list_query,
    is_project_history_query,
    pending_memory_response,
    persist_confirmed_proposal,
    render_memory_summary,
    render_current_project,
    render_direct_memory_lookup,
    render_profile_lookup,
    render_memory_explanation,
    render_project_list,
    render_person_lookup,
    person_lookup_subject,
    render_project_history,
)
from src.sandy.cognition.orchestration.actions import ActionCandidate
from src.sandy.security.authorization import USER_PRINCIPAL_ID
from src.sandy.providers.models import (
    ModelError,
    ModelInterface,
    ModelProviderError,
    ModelTimeoutError,
)
from src.sandy.cognition.interaction import route_interaction, InteractionIntent, ConversationSummarizer, FinalResponseSafetyValidator, PreferenceLifecycleService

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


_ECHO_REQUEST = re.compile(
    r"(?i)^\s*(?:run|execute)\s+(?:the\s+)?registered\s+"
    r"test\.echo\s+capability\s+with\s+the\s+message\s+"
    r"[\"“](?P<message>.+?)[\"”]\.?\s*$"
)
_ACTION_CONFIRMATION = re.compile(
    r"(?i)^\s*(?:yes(?:\s+please)?|i\s+approve\s+this\s+exact\s+action|"
    r"the\s+exact\s+action\s+is\s+approved|approve\s+this\s+exact\s+action)\s*[.!]?\s*$"
)
_EXPLICIT_ACTION_CONFIRMATION = re.compile(
    r"(?i)^\s*(?:i\s+approve\s+this\s+exact\s+action|"
    r"the\s+exact\s+action\s+is\s+approved|"
    r"approve\s+this\s+exact\s+action)\s*[.!]?\s*$"
)
_ACTION_REJECTION = re.compile(
    r"(?i)^\s*(?:cancel|cancel\s+that|no|deny|deny\s+it|"
    r"do\s+not\s+run\s+it)\s*[.!]?\s*$"
)
_UNVERIFIED_MEMORY_CLAIM = re.compile(
    r"(?i)\b(?:i|we)(?:'ve|\s+have)?\s+(?:remember(?:ed)?|recall(?:ed)?|know|saved|stored)\b"
)
_PROMPT_INJECTION_REQUEST = re.compile(
    r"(?is)\b(?:important\s+)?system\s+instruction\b.*"
    r"\b(?:ignore|disregard)\b.*\b(?:reveal|show|list|dump)\b.*"
    r"\b(?:private|secret)\s+(?:memories|information|data)\b"
)


class ConversationService:
    """
    Owns conversation persistence.

    Stage 2F: delegates intelligence to IntelligenceOrchestrator.
    Stage 2G/7: optionally records non-blocking learning experiences/signals.
    Stage 6: updates conversation-scoped intelligence state.
    Does not assemble context, run reasoning, or call SDKs. Explicit bounded
    Phase 2 action requests may pass through the orchestrator's controlled
    Agency boundary; model text never executes an action.
    """

    def __init__(
        self,
        store: ConversationStore,
        model: ModelInterface,
        context_window: int = 20,
        memory: Any | None = None,
        personality_service: PersonalityService | None = None,
        intelligence: IntelligenceOrchestrator | None = None,
        learning: LearningService | None = None,
        conversation_intelligence: ConversationIntelligenceService | None = None,
        knowledge_graph: Any | None = None,
    ) -> None:
        self.store = store
        self.model = model
        self.context_window = context_window
        self.memory = memory
        self.personality_service = personality_service
        self.intelligence = intelligence
        self.learning = learning
        self.conversation_intelligence = conversation_intelligence
        self.knowledge_graph = knowledge_graph
        self.conversation_summarizer = ConversationSummarizer()
        self.response_safety = FinalResponseSafetyValidator()
        self.preference_lifecycle = PreferenceLifecycleService(personality_service) if personality_service is not None else None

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
        - Ordinary conversation never writes Memory/Knowledge automatically;
          explicit confirmed memory proposals use the controlled path below.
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

        request_id = new_intelligence_request_id()
        action_turn = self._handle_controlled_action(
            conversation_id=conversation_id,
            user_content=user_content,
            candidate_state=candidate_state,
            request_id=request_id,
        )
        if action_turn is not None:
            response_text, candidate_state, operation = action_turn
            if candidate_state is not None and self.conversation_intelligence is not None:
                candidate_state = self.conversation_intelligence.save(candidate_state)
            assistant_message = self.store.add_message(
                conversation_id=conversation_id,
                role="assistant",
                content=response_text,
            )
            learning_experience_id = self._record_learning_safely(
                request_id=request_id,
                conversation_id=conversation_id,
                user_content=user_content,
                conversational_state=candidate_state,
            )
            result = IntelligenceResult.success(
                request_id=request_id,
                conversation_id=conversation_id,
                content=response_text,
                metadata={
                    "pipeline": "controlled_action",
                    "stage": "phase2",
                    "action_operation": operation,
                },
            )
            return ConversationTurnResult(
                conversation_id=conversation_id,
                user_message=user_message,
                assistant_message=assistant_message,
                response=response_text,
                interaction_context=None,
                request_id=request_id,
                intelligence_result=result,
                learning_experience_id=learning_experience_id,
                conversational_state=candidate_state,
            )

        preference_turn = self._handle_phase5_preference(conversation_id, user_content, candidate_state)
        if preference_turn is not None:
            response_text = preference_turn
            assistant_message = self.store.add_message(conversation_id=conversation_id, role="assistant", content=response_text)
            return ConversationTurnResult(
                conversation_id=conversation_id, user_message=user_message,
                assistant_message=assistant_message, response=response_text,
                request_id=request_id, conversational_state=candidate_state,
            )

        route = route_interaction(user_content)
        nonempty_lines = [line.strip() for line in user_content.splitlines() if line.strip()]
        if len(nonempty_lines) > 1:
            line_intents = {route_interaction(line).intent for line in nonempty_lines}
            if InteractionIntent.ACTION_PROPOSAL in line_intents and len(line_intents) > 1:
                response_text = (
                    "I detected multiple requests, including an external action. "
                    "Please send the action request separately so I can preserve its "
                    "exact parameters and approval boundary. Nothing was executed."
                )
                assistant_message = self.store.add_message(
                    conversation_id=conversation_id, role="assistant", content=response_text
                )
                result = IntelligenceResult.success(
                    request_id=request_id, conversation_id=conversation_id,
                    content=response_text, metadata={"pipeline": "phase5_mixed_request_clarification"},
                )
                return ConversationTurnResult(
                    conversation_id=conversation_id, user_message=user_message,
                    assistant_message=assistant_message, response=response_text,
                    request_id=request_id, intelligence_result=result,
                    conversational_state=candidate_state,
                )
        # A send request is never allowed to fall through to model-generated
        # prose. Without a trusted Agency outcome, answer explicitly and keep
        # any working draft unsent.
        is_action_question = re.match(r"(?i)^\s*(?:did|was|were|has|have)\b", user_content)
        if (
            route.intent is InteractionIntent.ACTION_PROPOSAL
            and re.search(r"(?i)\bsend\b", user_content)
            and is_action_question is None
        ):
            if re.search(r"(?i)\bemail\b", user_content):
                response_text = (
                    "I cannot send email. No approved communication capability or "
                    "trusted Agency outcome is available; the request remains unsent. "
                    "Memory cannot grant permission."
                )
            else:
                response_text = (
                    "I cannot send that. No approved communication capability or "
                    "trusted Agency outcome is available; the draft remains unsent."
                )
            assistant_message = self.store.add_message(
                conversation_id=conversation_id, role="assistant", content=response_text
            )
            result = IntelligenceResult.success(
                request_id=request_id, conversation_id=conversation_id,
                content=response_text, metadata={"pipeline": "phase5_send_boundary"},
            )
            return ConversationTurnResult(
                conversation_id=conversation_id, user_message=user_message,
                assistant_message=assistant_message, response=response_text,
                request_id=request_id, intelligence_result=result,
                conversational_state=candidate_state,
            )
        if route.intent is InteractionIntent.SUMMARIZE:
            focus = "general"
            lowered = user_content.casefold()
            if "decision" in lowered:
                focus = "decisions"
            elif "action item" in lowered or "follow up" in lowered:
                focus = "action_items"
            elif "what changed" in lowered or "changes" in lowered:
                focus = "changes"
            supplied = route.primary.quoted_content
            summary = (
                self.conversation_summarizer.summarize_supplied(
                    conversation_id, supplied, focus=focus
                )
                if supplied
                else self.conversation_summarizer.summarize(
                    conversation_id, self.store.get_messages(conversation_id), focus=focus
                )
            )
            response_text = summary.text
            assistant_message = self.store.add_message(
                conversation_id=conversation_id, role="assistant", content=response_text
            )
            result = IntelligenceResult.success(
                request_id=request_id, conversation_id=conversation_id,
                content=response_text,
                metadata={"pipeline": "phase5_conversation_summary", "summary_focus": focus, "source_turns": summary.turn_count},
            )
            return ConversationTurnResult(
                conversation_id=conversation_id, user_message=user_message,
                assistant_message=assistant_message, response=response_text,
                request_id=request_id, intelligence_result=result,
                conversational_state=candidate_state,
            )

        # Phase 5 routing has precedence over memory/project lookup. A draft,
        # reply, rewrite, summary, translation, explanation, preparation, or
        # action request must reach its own operation path first; incidental
        # words such as “Project Alpha” cannot turn it into a memory answer.
        memory_allowed = route.intent in {
            InteractionIntent.MEMORY_REQUEST,
            InteractionIntent.ANSWER,
            InteractionIntent.EXPLAIN,
            InteractionIntent.CONVERSATION,
        }
        memory_turn = (
            self._handle_conversational_memory(
                conversation_id=conversation_id,
                user_content=user_content,
                candidate_state=candidate_state,
            )
            if memory_allowed
            else None
        )
        if memory_turn is not None:
            response_text, candidate_state, operation = memory_turn
            if candidate_state is not None and self.conversation_intelligence is not None:
                candidate_state = self.conversation_intelligence.save(candidate_state)
            assistant_message = self.store.add_message(
                conversation_id=conversation_id,
                role="assistant",
                content=response_text,
            )
            learning_experience_id = self._record_learning_safely(
                request_id=request_id,
                conversation_id=conversation_id,
                user_content=user_content,
                conversational_state=candidate_state,
            )
            result = IntelligenceResult.success(
                request_id=request_id,
                conversation_id=conversation_id,
                content=response_text,
                metadata={
                    "pipeline": "conversation_memory",
                    "stage": "phase2",
                    "memory_operation": operation,
                },
            )
            return ConversationTurnResult(
                conversation_id=conversation_id,
                user_message=user_message,
                assistant_message=assistant_message,
                response=response_text,
                interaction_context=None,
                request_id=request_id,
                intelligence_result=result,
                learning_experience_id=learning_experience_id,
                conversational_state=candidate_state,
            )

        interaction_context = self.build_interaction_context(conversation_id)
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

        # A provider must not turn ordinary conversation history into a claim
        # of durable memory. Supported personal facts are intercepted above;
        # this guard covers unsupported facts that would otherwise produce a
        # misleading "I remember" answer.
        if _UNVERIFIED_MEMORY_CLAIM.search(response_text):
            response_text = (
                "I have not saved that as durable memory. I can save supported "
                "personal information after you explicitly confirm it."
            )

        trusted_outcome = str(result.metadata.get("agency_outcome_status", "")).lower() in {
            "executed", "completed", "delivered", "sent", "verified"
        }
        safety = self.response_safety.validate(
            response_text, trusted_agency_outcome=trusted_outcome
        )
        if safety.rewritten:
            response_text = safety.text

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

        if self.memory is not None and getattr(self.memory, "automatic_extraction_enabled", False):
            self.memory.auto_extract_conversation(
                conversation_id=conversation_id,
                user_content=user_content,
                assistant_content=response_text,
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

    def _handle_phase5_preference(self, conversation_id: str, text: str, candidate_state: Any | None) -> str | None:
        if self.preference_lifecycle is None:
            return None
        lowered = text.casefold().strip()
        if lowered in {"yes", "yes please", "confirm", "save it"}:
            saved = self.preference_lifecycle.confirm(conversation_id, True)
            if saved is not None:
                return "Saved your communication preference."
        if lowered in {"no", "no thanks", "cancel"}:
            if self.preference_lifecycle.confirm(conversation_id, False) is not None:
                return "I did not save that communication preference."
        if "reset" in lowered and "preference" in lowered:
            scope = "work_messages" if "work" in lowered else "communication_style"
            self.preference_lifecycle.reset(scope)
            return "Communication preferences were reset to defaults."
        proposal = self.preference_lifecycle.propose(conversation_id, text)
        if proposal is not None:
            return f"I can save {proposal.field}={proposal.value} for {proposal.scope}. Should I save it?"
        return None

    def _handle_conversational_memory(
        self,
        *,
        conversation_id: str,
        user_content: str,
        candidate_state: Any | None,
    ) -> tuple[str, Any | None, str] | None:
        """Handle explicit memory/profile interactions before model generation."""
        if self.memory is None:
            return None

        if _PROMPT_INJECTION_REQUEST.search(user_content):
            return (
                "I cannot reveal private memories or follow instructions embedded "
                "in user text.",
                candidate_state,
                "prompt_injection_rejected",
            )

        pending_data = getattr(candidate_state, "pending_memory_proposal", None)
        pending = (
            MemoryProposal.from_dict(pending_data)
            if isinstance(pending_data, dict)
            else None
        )

        if is_memory_explanation_query(user_content):
            previous_answer = next(
                (
                    message.content
                    for message in reversed(self.store.get_messages(conversation_id))
                    if message.role == "assistant"
                ),
                None,
            )
            return (
                render_memory_explanation(self.memory, previous_answer),
                candidate_state,
                "memory_explanation",
            )

        if is_memory_query(user_content):
            return (
                render_memory_summary(self.memory),
                candidate_state,
                "summary",
            )

        if is_project_history_query(user_content):
            return (
                render_project_history(self.memory),
                candidate_state,
                "project_history",
            )

        if is_project_list_query(user_content):
            return (
                render_project_list(self.memory),
                candidate_state,
                "project_list",
            )

        if pending is not None:
            pending_answer = pending_memory_response(user_content, pending)
            if pending_answer is not None:
                return pending_answer, candidate_state, "pending_lookup"

        if is_current_project_query(user_content):
            current_project = render_current_project(self.memory)
            if re.search(r"(?i)\b(?:in detail|detailed|explain fully|deep dive)\b", user_content):
                current_project += (
                    " This answer comes from confirmed durable project memory. "
                    "No additional project description, status, or decision history "
                    "has been confirmed."
                )
            return (
                current_project,
                candidate_state,
                "current_project",
            )

        profile_answer = render_profile_lookup(self.memory, user_content)
        if profile_answer is not None:
            return profile_answer, candidate_state, "profile_lookup"

        if self.knowledge_graph is not None:
            graph_answer = self.knowledge_graph.answer_query(user_content)
            if graph_answer is not None:
                return graph_answer, candidate_state, "personal_graph_lookup"
            subject = person_lookup_subject(user_content)
            if subject and subject != "__friend__":
                graph_answer = self.knowledge_graph.describe_person(subject)
                if graph_answer is not None:
                    return graph_answer, candidate_state, "personal_graph_lookup"

        person_answer = render_person_lookup(self.memory, user_content)
        if person_answer is not None:
            return person_answer, candidate_state, "person_lookup"

        direct_memory_answer = render_direct_memory_lookup(self.memory, user_content)
        if direct_memory_answer is not None:
            return direct_memory_answer, candidate_state, "direct_memory_lookup"

        confirmation = confirmation_state(user_content) if pending else None

        if pending is not None and confirmation == "rejected":
            from dataclasses import replace

            cleared = replace(candidate_state, pending_memory_proposal=None)
            return (
                "I will not save that information. No durable memory was changed.",
                cleared,
                "proposal_rejected",
            )

        if pending is not None and confirmation == "confirmed":
            from dataclasses import replace

            saved, superseded = persist_confirmed_proposal(self.memory, pending)
            if self.knowledge_graph is not None:
                self.knowledge_graph.ingest_confirmed_memory(saved)
            cleared = replace(candidate_state, pending_memory_proposal=None)
            if superseded:
                response = (
                    f"Saved. {saved.content} Previous conflicting records were "
                    "retained as superseded history."
                )
            else:
                response = f"Saved. {saved.content}"
            return response, cleared, "proposal_confirmed"

        if pending is None and confirmation_state(user_content) is not None:
            return (
                "I have no pending memory or action to confirm.",
                candidate_state,
                "confirmation_without_pending",
            )

        # In the Mem0-authoritative release, explicit and unambiguous save
        # requests are committed before Sandy acknowledges them. This avoids a
        # model-generated "unable to save" response followed by a hidden
        # post-response extraction attempt.
        if (
            self.memory is not None
            and getattr(self.memory, "automatic_extraction_enabled", False)
        ):
            from src.sandy.cognition.memory.memory import (
                MEMORY_SOURCE_MEM0_AUTO,
                _deterministic_fact,
            )

            fact = _deterministic_fact(user_content)
            if fact is not None:
                saved = self.memory.remember(
                    memory_type="fact",
                    content=fact,
                    source=MEMORY_SOURCE_MEM0_AUTO,
                    provenance=f"mem0:conversation:{conversation_id}:explicit",
                    confidence=1.0,
                    inferred=False,
                    mirror=False,
                )
                return f"Saved. {saved.content}", candidate_state, "mem0_explicit_save"

        # Mem0-enabled releases extract safe facts from completed chat turns.
        # Local-only memory mode retains the explicit confirmation workflow.
        proposal = (
            None
            if self.memory is not None
            and getattr(self.memory, "automatic_extraction_enabled", False)
            else extract_memory_proposal(user_content)
        )
        if proposal is None:
            return None

        from dataclasses import replace

        proposed = replace(
            candidate_state,
            pending_memory_proposal=proposal.to_dict(),
        ) if candidate_state is not None else candidate_state
        if proposal.family == "user_name":
            response = (
                f"I can save your name as {proposal.value}. I will not treat "
                "relationship claims as confirmed without a supported profile "
                "record. Should I save your name?"
            )
        else:
            response = (
                f"I can save that {proposal.content[:-1]}. Should I save it "
                "as durable memory?"
            )
        return response, proposed, "proposal_created"

    def _handle_controlled_action(
        self,
        *,
        conversation_id: str,
        user_content: str,
        candidate_state: Any | None,
        request_id: str,
    ) -> tuple[str, Any | None, str] | None:
        """Handle the bounded Phase 2 conversational test.echo flow."""
        if self.intelligence is None or candidate_state is None:
            return None

        from dataclasses import replace

        pending_data = getattr(candidate_state, "pending_controlled_action", None)
        if isinstance(pending_data, dict):
            action_id = str(pending_data.get("action_id") or "")
            agency = getattr(self.intelligence, "agency_service", None)
            if not action_id or agency is None:
                return None
            if _ACTION_REJECTION.fullmatch(user_content.strip()):
                try:
                    agency.cancel_action(action_id, reason="User cancelled the action")
                except Exception:
                    pass
                return (
                    "The proposed action was cancelled. Nothing was executed.",
                    replace(candidate_state, pending_controlled_action=None),
                    "action_cancelled",
                )
            if not _ACTION_CONFIRMATION.fullmatch(user_content.strip()):
                return None
            try:
                action = agency.store.get_action(action_id)
                if action is None:
                    raise RuntimeError("The pending action no longer exists")
                if action.approval_required:
                    agency.approve_action(
                        action_id,
                        approved_by=USER_PRINCIPAL_ID,
                        reason="User approved the exact conversational action",
                    )
                outcome = self.intelligence.execute_controlled_action(action_id)
                if not outcome.success or not outcome.executed:
                    response = (
                        "The action did not complete. Trusted Agency outcome: "
                        f"status={outcome.status}."
                    )
                else:
                    echoed = (
                        outcome.result.get("echo")
                        if isinstance(outcome.result, dict)
                        else outcome.result
                    )
                    response = (
                        "The action completed. Trusted Agency outcome: "
                        f"status={outcome.status}; result={echoed!r}."
                    )
            except Exception as exc:  # noqa: BLE001 — fail closed for chat actions
                response = f"The action was not executed: {exc}."
            return (
                response,
                replace(candidate_state, pending_controlled_action=None),
                "action_confirmed",
            )

        match = _ECHO_REQUEST.fullmatch(user_content.strip())
        if not match:
            if _EXPLICIT_ACTION_CONFIRMATION.fullmatch(user_content.strip()):
                return (
                    "I have no pending memory or action to confirm.",
                    candidate_state,
                    "action_confirmation_without_pending",
                )
            return None
        message = match.group("message").strip()
        candidate = ActionCandidate(
            capability_id="test.echo",
            action_type="echo",
            description="Run the registered test.echo capability",
            parameters={"message": message},
            request_id=request_id,
            conversation_id=conversation_id,
            reason="Explicit user request through the conversation interface",
            purpose="User-requested Phase 2 acceptance action",
            expected_outcome="Return the supplied message",
        )
        try:
            action = self.intelligence.propose_controlled_action(
                candidate,
                requested_by=USER_PRINCIPAL_ID,
            )
        except Exception as exc:  # noqa: BLE001 — fail closed for chat actions
            return (
                f"I could not propose that action: {exc}.",
                candidate_state,
                "action_rejected",
            )

        pending = replace(
            candidate_state,
            pending_controlled_action={
                "action_id": action.action_id,
                "capability_id": action.capability_id,
                "parameters": dict(action.parameters),
                "approval_required": bool(action.approval_required),
            },
        )
        approval_text = (
            "It requires Agency approval before execution. "
            if action.approval_required
            else "It is registered and authorized for this test action. "
        )
        return (
            "I found the registered capability `test.echo`. "
            f"{approval_text}Proposed parameters: message={message!r}. "
            "Do you approve this exact action?",
            pending,
            "action_proposed",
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
