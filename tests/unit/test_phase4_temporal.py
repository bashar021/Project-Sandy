from datetime import datetime, timezone

from src.sandy.cognition.context.calendar import CalendarEvent, CalendarProviderRouter, CalendarService
from src.sandy.cognition.context.domains import ContextDomainService
from src.sandy.cognition.context.observations import ContextObservationService
from src.sandy.cognition.context.temporal import EventState, EvidenceFreshness, TemporalContextAdapter


def adapter(kernel):
    router = CalendarProviderRouter()
    service = CalendarService(router)
    kernel.context_observations.register_source(
        source_id="calendar-test", source_kind="calendar", scope=kernel.identity.identity_id
    )
    # The event is a normalized provider result; no calendar provider is faked.
    service_router = CalendarProviderRouter()
    return TemporalContextAdapter(service, ContextDomainService(kernel.state))


def test_temporal_boundaries_are_deterministic(kernel):
    event = CalendarEvent(
        event_id="e1", calendar_id="office", title="Standup",
        starts_at="2026-10-07T10:00:00+00:00", ends_at="2026-10-07T11:00:00+00:00",
        provider_id="calendar-test", category="office",
    )
    temporal = adapter(kernel)
    before = temporal.evaluate_event(event, scope=kernel.identity.identity_id,
        now=datetime(2026, 10, 7, 9, 59, tzinfo=timezone.utc))
    active = temporal.evaluate_event(event, scope=kernel.identity.identity_id,
        now=datetime(2026, 10, 7, 10, 0, tzinfo=timezone.utc))
    ended = temporal.evaluate_event(event, scope=kernel.identity.identity_id,
        now=datetime(2026, 10, 7, 11, 0, tzinfo=timezone.utc))
    assert before.event_state == EventState.UPCOMING
    assert active.event_state == EventState.ACTIVE
    assert ended.event_state == EventState.ENDED


def test_temporal_freshness_is_separate_from_event_state(kernel):
    event = CalendarEvent("e2", "office", "Standup", "2026-10-07T10:00:00+00:00", "2026-10-07T11:00:00+00:00", provider_id="calendar-test")
    temporal = adapter(kernel)
    result = temporal.evaluate_event(
        event, scope=kernel.identity.identity_id,
        now=datetime(2026, 10, 7, 10, 30, tzinfo=timezone.utc),
        observed_at="2026-10-07T09:00:00+00:00",
    )
    assert result.event_state == EventState.ACTIVE
    assert result.evidence_freshness == EvidenceFreshness.STALE


def test_invalid_event_is_unknown(kernel):
    event = CalendarEvent("e3", "office", "Broken", "not-a-time", provider_id="calendar-test")
    result = adapter(kernel).evaluate_event(event, scope=kernel.identity.identity_id)
    assert result.event_state == EventState.UNKNOWN
