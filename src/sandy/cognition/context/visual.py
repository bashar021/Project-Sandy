"""Provider-neutral visual observation boundary for Phase 4."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol
from uuid import uuid4

from .domains import ContextDomain, ContextDomainService, DomainObservation


class VisualError(ValueError):
    pass


class VisualInterpretation(StrEnum):
    OBSERVED = "observed"
    AMBIGUOUS = "ambiguous"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class VisualInput:
    artifact_id: str
    mime_type: str
    source: str
    captured_at: str
    source_device: str = "unknown"


@dataclass(frozen=True)
class VisualFinding:
    subject: str
    predicate: str
    value: Any
    interpretation: VisualInterpretation
    confidence: float | None
    provenance: dict[str, str]

    def __post_init__(self) -> None:
        if not self.subject.strip() or not self.predicate.strip():
            raise VisualError("visual finding subject and predicate are required")
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            raise VisualError("visual confidence must be between 0 and 1")


@dataclass(frozen=True)
class VisualObservation:
    observation_id: str
    artifact_id: str
    vision_provider: str
    subject: str
    predicate: str
    value: Any
    interpretation: VisualInterpretation
    confidence: float | None
    captured_at: str
    interpreted_at: str
    source_device: str
    provenance: dict[str, str]


class VisionProvider(Protocol):
    provider_id: str

    def observe(self, visual_input: VisualInput) -> list[VisualFinding]: ...


class VisionProviderRouter:
    def __init__(self) -> None:
        self._providers: dict[str, VisionProvider] = {}

    def register(self, provider: VisionProvider) -> None:
        if not provider.provider_id.strip():
            raise VisualError("vision provider_id is required")
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> VisionProvider:
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise VisualError(f"vision provider is unavailable: {provider_id}") from exc


class VisualObservationService:
    def __init__(self, router: VisionProviderRouter, domains: ContextDomainService) -> None:
        self.router = router
        self.domains = domains

    def interpret(self, provider_id: str, visual_input: VisualInput, *, scope: str, interpreted_at: str) -> list[VisualObservation]:
        findings = self.router.get(provider_id).observe(visual_input)
        observations = [self._normalize(provider_id, visual_input, finding, interpreted_at) for finding in findings]
        for observation in observations:
            self.domains.record(
                source_id=provider_id,
                event=DomainObservation(
                    domain=ContextDomain.VISUAL,
                    subject=observation.subject,
                    predicate=observation.predicate,
                    value={"value": observation.value, "interpretation": observation.interpretation.value,
                           "artifact_id": observation.artifact_id, "source_device": observation.source_device},
                    observed_at=observation.captured_at,
                    scope=scope,
                    confidence=observation.confidence or 0.0,
                    provenance=observation.provenance,
                ),
            )
        return observations

    def _normalize(self, provider_id: str, visual_input: VisualInput, finding: VisualFinding, interpreted_at: str) -> VisualObservation:
        provenance = {**finding.provenance, "artifact_id": visual_input.artifact_id,
                      "vision_provider": provider_id, "source": visual_input.source}
        return VisualObservation(
            observation_id=f"visual-{uuid4().hex}", artifact_id=visual_input.artifact_id,
            vision_provider=provider_id, subject=finding.subject, predicate=finding.predicate,
            value=finding.value, interpretation=finding.interpretation,
            confidence=finding.confidence, captured_at=visual_input.captured_at,
            interpreted_at=interpreted_at, source_device=visual_input.source_device,
            provenance=provenance,
        )
