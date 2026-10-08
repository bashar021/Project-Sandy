import pytest

from src.sandy.cognition.context.calendar import (
    CalendarError,
    CalendarAccount,
    CalendarEvent,
    CalendarProviderRouter,
    CalendarService,
    IcsCalendarProvider,
    LocalCalendarProvider,
)
from src.sandy.infrastructure.persistence.state import SandyState


def _service(tmp_path):
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    router = CalendarProviderRouter()
    service = CalendarService(router, state)
    service.initialize()
    router.register(LocalCalendarProvider(state))
    service.register_local_calendar("personal", category="personal", display_name="Personal")
    service.register_local_calendar("work", category="work", display_name="Work")
    return service


def _event(**changes):
    values = dict(
        event_id="evt-1", calendar_id="personal", title="Dentist",
        starts_at="2026-10-08T09:00:00+00:00", ends_at="2026-10-08T10:00:00+00:00",
        provider_id="sandy-local", category="personal",
    )
    values.update(changes)
    return CalendarEvent(**values)


def test_local_calendar_persists_query_and_categories(tmp_path):
    service = _service(tmp_path)
    saved = service.create_event(_event())
    assert saved.version == 1
    assert [e.title for e in service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00",
    )] == ["Dentist"]
    assert service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00",
        categories={"work"},
    ) == []


def test_local_calendar_create_replay_is_idempotent_and_conflicting_identity_fails(tmp_path):
    service = _service(tmp_path)
    event = _event(event_id="commit-before-response")
    first = service.create_event(event)
    replay = service.create_event(event)
    assert replay == first
    assert len(service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00",
    )) == 1
    with pytest.raises(CalendarError, match="identity already committed"):
        service.create_event(_event(event_id="commit-before-response", title="different"))


def test_local_calendar_optimistic_versioning_and_soft_delete(tmp_path):
    service = _service(tmp_path)
    service.create_event(_event())
    updated = service.update_event(_event(title="Dentist follow-up"), expected_version=1)
    assert updated.version == 2
    with pytest.raises(CalendarError, match="version conflict"):
        service.update_event(_event(title="stale"), expected_version=1)
    cancelled = service.delete_event("evt-1", expected_version=2)
    assert cancelled.status == "cancelled"
    assert service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00",
    ) == []


def test_local_calendar_rejects_invalid_ranges_and_external_mutation(tmp_path):
    service = _service(tmp_path)
    with pytest.raises(CalendarError, match="after"):
        service.create_event(_event(ends_at="2026-10-08T08:00:00+00:00"))
    with pytest.raises(CalendarError, match="only Sandy-owned"):
        service.create_event(_event(provider_id="ics-file"))


def test_external_ics_provider_remains_read_only(tmp_path):
    ics = tmp_path / "work.ics"
    ics.write_text(
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:w1\nDTSTART:20261008T110000Z\n"
        "DTEND:20261008T120000Z\nSUMMARY:Standup\nEND:VEVENT\nEND:VCALENDAR\n",
        encoding="utf-8",
    )
    router = CalendarProviderRouter()
    router.register(IcsCalendarProvider({"work": ics}))
    service = CalendarService(router)
    service.register_account(CalendarAccount("work", "ics-file", "work", "Work"))
    assert service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00",
    )[0].title == "Standup"
    with pytest.raises(CalendarError, match="unavailable"):
        service.create_event(_event(calendar_id="work", provider_id="ics-file"))
