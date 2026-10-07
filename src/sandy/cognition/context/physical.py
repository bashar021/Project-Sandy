"""Generic physical-world observation boundary for Phase 4."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Protocol
from uuid import uuid4

from .domains import ContextDomain, ContextDomainService, DomainObservation


class PhysicalError(ValueError):
    pass


class PhysicalType(StrEnum):
    ROOM = "room"
    OBJECT = "object"
    INVENTORY = "inventory"
    DELIVERY = "delivery"
    VEHICLE = "vehicle"
    PHYSICAL_DEVICE = "physical_device"


class PhysicalState(StrEnum):
    OBSERVED = "observed"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"


class PhysicalFreshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PhysicalObservation:
    observation_id: str
    observation_type: PhysicalType
    value: Any
    observed_at: str
    source: str
    provider: str
    source_device: str
    confidence: float | None
    provenance: dict[str, str]
    state: PhysicalState = PhysicalState.OBSERVED

    def __post_init__(self) -> None:
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            raise PhysicalError("physical confidence must be between 0 and 1")
        if self.state != PhysicalState.OBSERVED and self.value is not None:
            raise PhysicalError("unknown or unsupported physical observations cannot invent values")
        _parse(self.observed_at)


class PhysicalObservationProvider(Protocol):
    provider_id: str

    def observe(self) -> list[PhysicalObservation]: ...


class PhysicalObservationService:
    def __init__(self, domains: ContextDomainService, *, freshness_seconds: int = 900) -> None:
        if freshness_seconds <= 0:
            raise ValueError("freshness_seconds must be positive")
        self.domains = domains
        self.freshness_seconds = freshness_seconds

    def accept(self, observation: PhysicalObservation, *, scope: str, now: datetime | None = None) -> PhysicalObservation:
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        age = (current - _parse(observation.observed_at)).total_seconds()
        freshness = PhysicalFreshness.FRESH if 0 <= age <= self.freshness_seconds else PhysicalFreshness.STALE
        value = {
            "value": observation.value,
            "type": observation.observation_type.value,
            "state": observation.state.value,
            "freshness": freshness.value,
            "source_device": observation.source_device,
            "observation_id": observation.observation_id,
            "execution_authority": False,
        }
        self.domains.record(
            source_id=observation.provider,
            event=DomainObservation(
                domain=ContextDomain.PHYSICAL,
                subject=f"physical:{observation.observation_id}",
                predicate=observation.observation_type.value,
                value=value,
                observed_at=observation.observed_at,
                scope=scope,
                confidence=observation.confidence or 0.0,
                provenance={**observation.provenance, "provider": observation.provider},
            ),
        )
        return observation


def _parse(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PhysicalError("physical observation timestamp must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise PhysicalError("physical observation timestamp requires timezone")
    return parsed.astimezone(timezone.utc)
