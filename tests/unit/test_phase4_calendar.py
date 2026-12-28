from pathlib import Path

import pytest

from src.sandy.cognition.context.calendar import (
    CalendarAccount,
    CalendarError,
    CalendarProviderRouter,
    CalendarService,
    IcsCalendarProvider,
)


def test_calendar_is_dynamic_and_category_filterable(tmp_path: Path):
    office = tmp_path / "office.ics"
    office.write_text(
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:o1\nDTSTART:20261008T090000Z\n"
        "DTEND:20261008T100000Z\nSUMMARY:Office standup\nEND:VEVENT\nEND:VCALENDAR\n",
        encoding="utf-8",
    )
    router = CalendarProviderRouter()
    router.register(IcsCalendarProvider({"office": office}))
    service = CalendarService(router)
    service.register_account(CalendarAccount("office", "ics-file", "office", "Office"))
    events = service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00", categories={"office"}
    )
    assert [event.title for event in events] == ["Office standup"]
    assert service.list_events(
        start="2026-10-08T00:00:00+00:00", end="2026-10-09T00:00:00+00:00", categories={"personal"}
    ) == []


def test_calendar_does_not_assume_apple_and_rejects_unavailable_provider():
    router = CalendarProviderRouter()
    service = CalendarService(router)
    with pytest.raises(CalendarError, match="unavailable"):
        service.register_account(CalendarAccount("work", "apple", "office", "Work"))
