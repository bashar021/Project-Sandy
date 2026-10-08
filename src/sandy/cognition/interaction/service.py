"""Runtime Phase 5 facade wired into SandyKernel."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping

from .communication import (
    CommunicationDraft,
    CommunicationIntent,
    CommunicationRequest,
    PreparedCommunication,
    create_draft,
)
from .contracts import InteractionIntent, classify_interaction, route_interaction, select_response_mode
from .presentation import (
    AttentionState,
    ContextFreshness,
    PresentationPlan,
    PresentationResolver,
    TrustedSituationAdapter,
    context_signal_from_snapshot,
)
from .working_session import WorkingCommunicationService
from .recipient import RecipientResolutionService
from .voice_trust import VoiceInteractionBoundary, VoiceTranscript, VoiceIngressResult
from .grounding import GroundedCommunicationComposer
from .grounding import GroundingContext
from .preferences import PreferenceLifecycleService


@dataclass(frozen=True)
class Phase5InteractionPlan:
    intent: InteractionIntent
    response_mode: str
    presentation: PresentationPlan


class Phase5InteractionService:
    """Coordinates Phase 5 policies without becoming a new domain authority."""

    def __init__(self, personality_service: Any | None = None, working_communication: WorkingCommunicationService | None = None, personal_graph: Any | None = None, situation_provider: Any | None = None) -> None:
        self.personality_service = personality_service
        self.presentation = PresentationResolver()
        self.situation_adapter = TrustedSituationAdapter()
        self.working_communication = working_communication
        self.recipient_resolution = RecipientResolutionService(personal_graph) if personal_graph is not None else None
        self.voice_boundary = VoiceInteractionBoundary()
        self.situation_provider = situation_provider
        self.composer = GroundedCommunicationComposer()
        self.preferences = PreferenceLifecycleService(personality_service) if personality_service is not None else None

    def initialize(self) -> None:
        if self.working_communication is not None:
            self.working_communication.initialize()

    def resolve_recipient(self, query: str | None):
        if self.recipient_resolution is None:
            raise RuntimeError("Phase 3 personal graph is not connected")
        return self.recipient_resolution.resolve(query)

    def ingest_voice(self, transcript: VoiceTranscript) -> VoiceIngressResult:
        """Return trusted voice routing only when Phase 4 marks it verified."""
        return self.voice_boundary.ingest(transcript)

    def record_communication_turn(self, conversation_id: str, user_text: str, response_text: str) -> str | None:
        """Persist draft/revision state and return a deterministic diff when requested."""
        if self.working_communication is None:
            return None
        lowered = user_text.casefold()
        active = self.working_communication.store.get(conversation_id)
        if "show me what changed" in lowered or "what changed" in lowered:
            return self.working_communication.diff(conversation_id).explain() if active else None
        route = route_interaction(user_text)
        project = re.search(r"(?i)\b(Project\s+[A-Z][\w-]*)\b", user_text)
        recipient = route.primary.recipient
        if route.intent in {InteractionIntent.DRAFT, InteractionIntent.REPLY, InteractionIntent.PREPARE}:
            resolved = self.resolve_recipient(recipient) if recipient and self.recipient_resolution is not None else None
            recipient_state = None
            unresolved = ("recipient",) if resolved is not None and not resolved.can_handoff else ()
            if resolved is not None and resolved.can_handoff:
                recipient_state = {"entity_id": resolved.recipient.entity_id, "display_name": resolved.recipient.name}
            elif recipient:
                recipient_state = {"query": recipient, "status": resolved.status.value if resolved else "unresolved"}
            self.working_communication.start(
                conversation_id, operation=route.intent.value,
                recipient=recipient_state,
                topic=project.group(1) if project else None,
                draft=response_text,
                unresolved_fields=unresolved,
            )
        elif active and any(word in lowered for word in ("actually", "make it", "change", "address", "use ")):
            self.working_communication.revise(
                conversation_id, draft=response_text,
                topic=project.group(1) if project else active.topic,
                recipient={"display_name": recipient} if recipient else active.recipient,
                revision_reason=user_text.strip(),
            )
        return None

    def validate_generated_communication(self, user_text: str, response_text: str) -> str:
        route = route_interaction(user_text)
        if route.intent not in {InteractionIntent.DRAFT, InteractionIntent.REPLY, InteractionIntent.REWRITE, InteractionIntent.PREPARE}:
            return response_text
        result = self.composer.validator.validate(
            response_text,
            GroundingContext(user_intent=user_text, supported_facts=(user_text,)),
        )
        if result.status.value == "rejected":
            return "I could not safely accept that draft because it introduced unsupported facts: " + "; ".join(result.material_issues)
        return response_text

    @staticmethod
    def communication_fallback(
        user_text: str,
        response_text: str,
        *,
        revising: bool = False,
        previous_draft: str | None = None,
    ) -> str:
        """Keep the visible communication result structured when a model falls back to identity/memory prose."""
        requested = re.search(r"(?i)\b(?:saying|that)\s+(.+)$", user_text.strip())
        # When the user supplies exact message content, that content is the
        # grounding authority. Render it deterministically instead of allowing
        # a model to add unrelated facts or commitments.
        if requested and not revising:
            body = requested.group(1).strip().rstrip(".") + "."
            return f"Draft prepared for review:\n\n{body}"
        if revising:
            project = re.search(r"(?i)\b(Project\s+[A-Z][\w-]*)\b", user_text)
            prior = (previous_draft or "").strip()
            if project and prior:
                return (
                    "Revised draft prepared for review:\n\n"
                    f"Regarding {project.group(1)}:\n\n{prior}"
                )
            return f"Revised draft prepared for review from your correction: {user_text.strip()}"
        lowered = response_text.casefold()
        generic = (
            "i am sandy" in lowered
            or "persistent personal intelligence system" in lowered
            or lowered.startswith("the current project is")
            or lowered.startswith("based on confirmed memory")
            or "currently occupied" in lowered
            or "ongoing projects" in lowered
            or "prompt inquiry" in lowered
        )
        if not generic:
            return response_text
        return f"Draft prepared for review from your request: {user_text.strip()}"

    def plan(
        self,
        content: str,
        *,
        context: Mapping[str, Any] | None = None,
        trusted_situation: Any | None = None,
        conversation_id: str | None = None,
        interface: str = "text",
    ) -> Phase5InteractionPlan:
        intent = classify_interaction(content)
        route = route_interaction(content)
        intent = route.intent
        mode = select_response_mode(content, intent)
        preferences = {}
        if self.personality_service is not None:
            preferences = self.personality_service.get_interaction_preferences().to_dict()
        if trusted_situation is None and self.situation_provider is not None:
            trusted_situation = self.situation_provider()
        trusted_context = self.situation_adapter.adapt(trusted_situation) if trusted_situation is not None else context_signal_from_snapshot(context)
        presentation = self.presentation.resolve(
            response_mode=mode.value,
            context=trusted_context,
            preferences=preferences,
            interface=interface,
        )
        return Phase5InteractionPlan(intent, mode.value, presentation)

    def situation_response_guard(self, content: str, plan: Phase5InteractionPlan) -> str | None:
        """Return a safe answer for current-situation questions when evidence
        is authoritative enough to say something, or explicitly insufficient.

        This is presentation policy only. It never invents attendance, changes
        permissions, creates memory, or turns an observation into an action.
        """
        if plan.intent not in {InteractionIntent.ANSWER, InteractionIntent.EXPLAIN}:
            return None
        lowered = content.casefold()
        situation_question = any(token in lowered for token in (
            "currently", "right now", "at the moment", "in the meeting",
            "what appears to be happening", "what is happening",
        ))
        if not situation_question:
            return None
        signal = plan.presentation.context
        if signal.freshness is not ContextFreshness.FRESH:
            return "I cannot determine the current situation reliably because no fresh trusted context evidence is available."
        if signal.conflicts:
            return "Current context evidence conflicts, so I cannot determine the situation reliably."
        if signal.state is AttentionState.MEETING:
            return "A fresh trusted observation says a meeting is scheduled as active. That does not prove that you are attending it."
        if signal.state is AttentionState.FOCUSED:
            return "A fresh trusted observation indicates focused activity, but it does not identify exactly what you are doing."
        return None

    def prepare(
        self,
        request: CommunicationRequest,
        *,
        body: str,
        recipients: tuple[str, ...] = (),
        subject: str | None = None,
        unresolved: tuple[str, ...] = (),
    ) -> PreparedCommunication:
        draft = create_draft(
            channel=request.channel,
            body=body,
            recipients=recipients,
            subject=subject,
            source_ids=request.source_ids,
            unresolved=unresolved or request.unresolved,
            sensitivity=request.sensitivity,
        )
        return PreparedCommunication(
            preparation_id=f"preparation-{draft.draft_id.removeprefix('draft-')}",
            request=request,
            draft=draft,
            provenance=request.source_ids,
        )


__all__ = ["Phase5InteractionPlan", "Phase5InteractionService"]
