"""Phase 5 recipient resolution over the existing Phase 3 personal graph."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class RecipientResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"
    NOT_FOUND = "not_found"


@dataclass(frozen=True)
class RecipientResolution:
    query: str
    status: RecipientResolutionStatus
    recipient: Any | None = None
    candidates: tuple[Any, ...] = ()
    explanation: str = ""

    @property
    def can_handoff(self) -> bool:
        return self.status is RecipientResolutionStatus.RESOLVED


class RecipientResolutionService:
    """Read-only adapter; it never creates or mutates contacts/entities."""

    def __init__(self, personal_graph: Any) -> None:
        if personal_graph is None or not hasattr(personal_graph, "resolve_entity"):
            raise TypeError("personal_graph with resolve_entity is required")
        self.personal_graph = personal_graph

    def resolve(self, query: str | None) -> RecipientResolution:
        text = str(query or "").strip()
        if not text:
            return RecipientResolution(
                query=text, status=RecipientResolutionStatus.UNRESOLVED,
                explanation="No recipient was provided.",
            )
        result = self.personal_graph.resolve_entity(text, entity_type="person")
        status = str(getattr(result, "status", "missing"))
        if status == "resolved":
            return RecipientResolution(
                query=text, status=RecipientResolutionStatus.RESOLVED,
                recipient=result.entity, candidates=tuple(result.candidates),
                explanation=f"Resolved recipient from the existing personal graph: {result.entity.name}.",
            )
        if status == "ambiguous":
            return RecipientResolution(
                query=text, status=RecipientResolutionStatus.AMBIGUOUS,
                candidates=tuple(result.candidates),
                explanation="More than one graph entity matches; clarification is required.",
            )
        return RecipientResolution(
            query=text, status=RecipientResolutionStatus.NOT_FOUND,
            explanation="No matching person was found in the existing personal graph.",
        )


__all__ = ["RecipientResolution", "RecipientResolutionService", "RecipientResolutionStatus"]
