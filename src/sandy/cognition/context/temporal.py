"""Deterministic temporal context adapter for Phase 4.

This module answers only what calendar evidence and trusted system time can
prove: event timing and evidence freshness. It does not infer attendance,
confidence, or cross-source activity.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Callable

from .calendar import CalendarError, CalendarEvent, CalendarService
from .domains import ContextDomain, ContextDomainService, DomainObservation


class EventState(StrEnum):
    UPCOMING = "upcoming"
    ACTIVE = "active"
    ENDED = "ended"
    UNKNOWN = "unknown"


class EvidenceFreshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class TemporalContext:
    current_time: str
    timezone_name: str
    event_id: str
    event_state: EventState
    evidence_freshness: EvidenceFreshness
    source: str
    provenance: dict[str, str]


class SystemClock:
    """Trusted runtime clock; timezone comes from the host environment."""

    def now(self) -> datetime:
        return datetime.now().astimezone()

    def timezone_name(self) -> str:
        return datetime.now().astimezone().tzname() or "UTC"


def _timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


class TemporalContextAdapter:
    def __init__(
        self,
        calendar: CalendarService,
        domains: ContextDomainService,
        *,
        clock: SystemClock | None = None,
        freshness_seconds: int = 900,
    ) -> None:
        if freshness_seconds <= 0:
            raise ValueError("freshness_seconds must be positive")
        self.calendar = calendar
        self.domains = domains
        self.clock = clock or SystemClock()
        self.freshness_seconds = freshness_seconds

    def evaluate_event(
        self,
        event: CalendarEvent,
        *,
        scope: str,
        now: datetime | None = None,
        observed_at: str | None = None,
    ) -> TemporalContext:
        current = (now or self.clock.now()).astimezone(timezone.utc)
        try:
            start = _timestamp(event.starts_at)
            end = _timestamp(event.ends_at) if event.ends_at else None
            if end is not None and end < start:
                raise ValueError("event end precedes start")
            if end is None or current < start:
                state = EventState.UPCOMING if current < start else EventState.UNKNOWN
            elif current < end:
                state = EventState.ACTIVE
            else:
                state = EventState.ENDED
        except (TypeError, ValueError):
            state = EventState.UNKNOWN
        evidence_time = _timestamp(observed_at) if observed_at else current
        age = (current - evidence_time).total_seconds()
        freshness = EvidenceFreshness.FRESH if 0 <= age <= self.freshness_seconds else EvidenceFreshness.STALE
        return TemporalContext(
            current_time=current.isoformat(),
            timezone_name=self.clock.timezone_name(),
            event_id=event.event_id,
            event_state=state,
            evidence_freshness=freshness,
            source=event.provider_id,
            provenance={"provider": event.provider_id, "calendar_id": event.calendar_id},
        )

    def observe_event(
        self, event: CalendarEvent, *, scope: str, now: datetime | None = None,
        observed_at: str | None = None,
    ) -> TemporalContext:
        context = self.evaluate_event(event, scope=scope, now=now, observed_at=observed_at)
        self.domains.record(
            source_id=event.provider_id,
            event=DomainObservation(
                domain=ContextDomain.TEMPORAL,
                subject=f"calendar-event:{event.event_id}",
                predicate="event_state",
                value={
                    "state": context.event_state.value,
                    "freshness": context.evidence_freshness.value,
                    "current_time": context.current_time,
                    "timezone": context.timezone_name,
                },
                observed_at=context.current_time,
                scope=scope,
                confidence=1.0,
                provenance=context.provenance,
            ),
        )
        return context

    def query_and_observe(
        self, *, start: str, end: str, scope: str, categories: set[str] | None = None,
        now: datetime | None = None,
    ) -> list[TemporalContext]:
        try:
            events = self.calendar.list_events(start=start, end=end, categories=categories)
        except CalendarError:
            return []
        return [self.observe_event(event, scope=scope, now=now) for event in events]
