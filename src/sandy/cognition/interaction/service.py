"""Runtime Phase 5 facade wired into SandyKernel."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .communication import (
    CommunicationDraft,
    CommunicationIntent,
    CommunicationRequest,
    PreparedCommunication,
    create_draft,
)
from .contracts import InteractionIntent, classify_interaction, route_interaction, select_response_mode
from .presentation import PresentationPlan, PresentationResolver, TrustedSituationAdapter, context_signal_from_snapshot
from .working_session import WorkingCommunicationService
from .recipient import RecipientResolutionService
from .grounding import GroundedCommunicationComposer
from .preferences import PreferenceLifecycleService


@dataclass(frozen=True)
class Phase5InteractionPlan:
    intent: InteractionIntent
    response_mode: str
    presentation: PresentationPlan


class Phase5InteractionService:
    """Coordinates Phase 5 policies without becoming a new domain authority."""

    def __init__(self, personality_service: Any | None = None, working_communication: WorkingCommunicationService | None = None, personal_graph: Any | None = None) -> None:
        self.personality_service = personality_service
        self.presentation = PresentationResolver()
        self.situation_adapter = TrustedSituationAdapter()
        self.working_communication = working_communication
        self.recipient_resolution = RecipientResolutionService(personal_graph) if personal_graph is not None else None
        self.composer = GroundedCommunicationComposer()
        self.preferences = PreferenceLifecycleService(personality_service) if personality_service is not None else None

    def initialize(self) -> None:
        if self.working_communication is not None:
            self.working_communication.initialize()

    def resolve_recipient(self, query: str | None):
        if self.recipient_resolution is None:
            raise RuntimeError("Phase 3 personal graph is not connected")
        return self.recipient_resolution.resolve(query)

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
        trusted_context = self.situation_adapter.adapt(trusted_situation) if trusted_situation is not None else context_signal_from_snapshot(context)
        presentation = self.presentation.resolve(
            response_mode=mode.value,
            context=trusted_context,
            preferences=preferences,
            interface=interface,
        )
        return Phase5InteractionPlan(intent, mode.value, presentation)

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
