"""Provider-neutral Phase 4 domain contracts.

Real providers submit evidence through these contracts; this module does not
pretend to implement calendar, OS, sensor, vision, or audio integrations.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .observations import ContextObservationService, Observation


class ContextDomain(StrEnum):
    TEMPORAL = "temporal"
    SPATIAL = "spatial"
    ENVIRONMENTAL = "environmental"
    DIGITAL = "digital"
    INFORMATION = "information"
    VISUAL = "visual"
    AUDIO = "audio"
    PHYSICAL = "physical"


@dataclass(frozen=True)
class DomainObservation:
    domain: ContextDomain
    subject: str
    predicate: str
    value: Any
    observed_at: str
    scope: str
    confidence: float
    expires_at: str | None = None
    provenance: dict[str, Any] | None = None


class ContextDomainService:
    """Translate provider evidence into the existing observation authority."""

    def __init__(self, observations: ContextObservationService) -> None:
        self.observations = observations

    def record(
        self, *, source_id: str, event: DomainObservation,
        received_at: str | None = None, observation_id: str | None = None,
    ) -> Observation:
        provenance = dict(event.provenance or {})
        provenance.setdefault("domain", event.domain.value)
        return self.observations.record_observation(
            source_id=source_id, subject=event.subject,
            predicate=event.predicate, value=event.value,
            observed_at=event.observed_at, received_at=received_at,
            expires_at=event.expires_at, scope=event.scope,
            confidence=event.confidence, provenance=provenance,
            observation_id=observation_id,
        )
