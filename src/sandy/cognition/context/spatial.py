"""Bounded spatial context contracts for Phase 4.

This layer represents location evidence only. It deliberately does not infer
movement, arrival, travel, navigation, ownership, or historical trajectories.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol

from .domains import ContextDomain, ContextDomainService, DomainObservation


class SpatialError(RuntimeError):
    pass


class LocationState(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


class LocationProviderStatus(StrEnum):
    AVAILABLE = "available"
    DENIED = "denied"
    REVOKED = "revoked"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


@dataclass(frozen=True)
class LocationObservation:
    latitude: float
    longitude: float
    accuracy_meters: float | None
    observed_at: str
    source: str
    provenance: dict[str, str]

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise SpatialError("location coordinates are invalid")
        if self.accuracy_meters is not None and self.accuracy_meters < 0:
            raise SpatialError("location accuracy cannot be negative")
        _parse(self.observed_at)


@dataclass(frozen=True)
class SpatialContext:
    state: LocationState
    provider_status: LocationProviderStatus
    observed_at: str | None
    freshness_seconds: float | None
    observation: LocationObservation | None


class LocationProvider(Protocol):
    provider_id: str

    def status(self) -> LocationProviderStatus: ...
    def current_location(self) -> LocationObservation: ...


class SpatialContextAdapter:
    def __init__(self, domains: ContextDomainService, *, freshness_seconds: int = 900) -> None:
        if freshness_seconds <= 0:
            raise ValueError("freshness_seconds must be positive")
        self.domains = domains
        self.freshness_seconds = freshness_seconds

    def evaluate(
        self,
        observation: LocationObservation | None,
        *,
        provider_status: LocationProviderStatus,
        now: datetime | None = None,
    ) -> SpatialContext:
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if observation is None or provider_status != LocationProviderStatus.AVAILABLE:
            return SpatialContext(LocationState.UNKNOWN, provider_status, None, None, None)
        age = (current - _parse(observation.observed_at)).total_seconds()
        state = LocationState.FRESH if 0 <= age <= self.freshness_seconds else LocationState.STALE
        return SpatialContext(state, provider_status, observation.observed_at, age, observation)

    def observe(
        self,
        observation: LocationObservation | None,
        *,
        provider_status: LocationProviderStatus,
        scope: str,
        now: datetime | None = None,
    ) -> SpatialContext:
        context = self.evaluate(observation, provider_status=provider_status, now=now)
        if context.observation is not None:
            value = {
                "latitude": context.observation.latitude,
                "longitude": context.observation.longitude,
                "accuracy_meters": context.observation.accuracy_meters,
                "state": context.state.value,
                "provider_status": context.provider_status.value,
                "freshness_seconds": context.freshness_seconds,
            }
            self.domains.record(
                source_id=context.observation.source,
                event=DomainObservation(
                    domain=ContextDomain.SPATIAL,
                    subject="user:location",
                    predicate="current_location",
                    value=value,
                    observed_at=context.observation.observed_at,
                    scope=scope,
                    confidence=1.0,
                    provenance=context.observation.provenance,
                ),
            )
        return context


def _parse(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SpatialError("location timestamp must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise SpatialError("location timestamp must include timezone")
    return parsed.astimezone(timezone.utc)
