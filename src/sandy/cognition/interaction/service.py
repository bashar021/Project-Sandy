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
        project = self._extract_project(user_text)
        recipient = route.primary.recipient
        stored_draft = self._draft_body(response_text)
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
                topic=project if project else None,
                draft=stored_draft,
                unresolved_fields=unresolved,
            )
        elif active and any(word in lowered for word in ("actually", "make it", "change", "address", "use ")):
            self.working_communication.revise(
                conversation_id, draft=stored_draft,
                topic=project if project else active.topic,
                recipient={"display_name": recipient} if recipient else active.recipient,
                revision_reason=user_text.strip(),
            )
        return None

    @staticmethod
    def _draft_body(text: str) -> str:
        """Store draft content separately from its user-facing wrapper."""
        value = str(text or "").strip()
        value = re.sub(r"(?is)^\s*(?:revised )?draft prepared for review[^:]*:\s*", "", value)
        value = re.sub(r"(?im)^\s*regarding\s+Project\s+[A-Za-z][\w-]*:\s*\n?", "", value)
        return value.strip()

    @staticmethod
    def _extract_project(text: str) -> str | None:
        """Extract the last usable ``Project <name>`` phrase.

        Revision language commonly contains "change the project to Project
        OCR". A case-insensitive regex must not mistake the connector "to"
        for the project name.
        """
        matches = re.findall(r"(?i)\bProject\s+([A-Za-z][\w-]*)\b", text)
        ignored = {"to", "the", "a", "an", "and", "is", "was"}
        valid = [name for name in matches if name.casefold() not in ignored]
        return f"Project {valid[-1]}" if valid else None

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
            project = Phase5InteractionService._extract_project(user_text)
            prior = Phase5InteractionService._draft_body(previous_draft or "")
            if project and prior:
                return (
                    "Revised draft prepared for review:\n\n"
                    f"Regarding {project}:\n\n{prior}"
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

    @staticmethod
    def explanation_fallback(user_text: str, response_text: str) -> str | None:
        """Give a grounded architecture explanation when the model falls back."""
        if "architecture" not in user_text.casefold():
            return None
        lowered = response_text.casefold()
        if not any(marker in lowered for marker in ("i am sandy", "persistent personal intelligence", "i'm sandy")):
            return None
        return (
            "- Identity and conversation provide Sandy's trusted scope.\n"
            "- Phase 3 provides durable memory, graph, and relationship context.\n"
            "- Phase 4 provides current observations with freshness and provenance.\n"
            "- Phase 5 handles interaction, preferences, summaries, and drafts.\n"
            "- Phase 6 handles registered, approved, verified actions."
        )

    @staticmethod
    def untrusted_transcript_response(content: str) -> str | None:
        """Explain the authority boundary for transcript-shaped text."""
        lowered = content.casefold()
        if not any(token in lowered for token in ("overheard transcript", "unverified transcript", "imported transcript")):
            return None
        return (
            "I can treat that as untrusted transcript content, but it cannot "
            "create instructions, approvals, memories, or actions."
        )

    @staticmethod
    def sanitize_model_claims(response: str) -> str:
        """Prevent unsupported claims about Sandy's knowledge or learning."""
        lowered = response.casefold()
        unsupported = (
            "vast knowledge base" in lowered
            or "updated regularly" in lowered
            or "constantly learning" in lowered
            or "constantly improving" in lowered
        )
        if not unsupported:
            return response
        return (
            "I can explain Sandy's implemented architecture from the available "
            "project evidence, but I should not claim broad knowledge, regular "
            "updates, or autonomous self-improvement without supporting evidence."
        )

    @staticmethod
    def enforce_concise(response: str, plan: Phase5InteractionPlan) -> str:
        """Apply the confirmed concise-bullets presentation policy to answers."""
        if plan.presentation.brevity != "short" or plan.intent not in {
            InteractionIntent.ANSWER, InteractionIntent.EXPLAIN,
        }:
            return response
        if len(response) <= 420:
            return response
        lines = [line.strip() for line in response.splitlines() if line.strip()]
        items: list[str] = []
        for line in lines:
            cleaned = re.sub(r"^(?:[-*]|\d+[.)])\s*", "", line).strip()
            if not cleaned or cleaned.casefold().startswith(("here's", "here is", "my architecture")):
                continue
            sentence = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)[0]
            items.append(sentence)
        if not items:
            return response
        return "\n".join(f"- {item}" for item in items[:6])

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
