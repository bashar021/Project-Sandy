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
from .contracts import InteractionIntent, classify_interaction, select_response_mode
from .presentation import PresentationPlan, PresentationResolver, context_signal_from_snapshot


@dataclass(frozen=True)
class Phase5InteractionPlan:
    intent: InteractionIntent
    response_mode: str
    presentation: PresentationPlan


class Phase5InteractionService:
    """Coordinates Phase 5 policies without becoming a new domain authority."""

    def __init__(self, personality_service: Any | None = None) -> None:
        self.personality_service = personality_service
        self.presentation = PresentationResolver()

    def plan(
        self,
        content: str,
        *,
        context: Mapping[str, Any] | None = None,
        conversation_id: str | None = None,
        interface: str = "text",
    ) -> Phase5InteractionPlan:
        intent = classify_interaction(content)
        mode = select_response_mode(content, intent)
        preferences = {}
        if self.personality_service is not None:
            preferences = self.personality_service.get_interaction_preferences().to_dict()
        presentation = self.presentation.resolve(
            response_mode=mode.value,
            context=context_signal_from_snapshot(context),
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
