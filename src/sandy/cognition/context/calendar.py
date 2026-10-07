"""Dynamic, provider-neutral calendar read capability for Phase 4.

Calendars are accounts grouped by user-selected categories (for example,
office or personal).  Providers are registered at runtime; no provider is
hard-coded into the service.  The bundled ICS provider reads local `.ics`
files read-only and is useful for real exported calendars.  Network/provider
adapters can implement ``CalendarPort`` without changing this layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from uuid import uuid4


class CalendarError(ValueError):
    pass


@dataclass(frozen=True)
class CalendarAccount:
    calendar_id: str
    provider_id: str
    category: str
    display_name: str
    enabled: bool = True


@dataclass(frozen=True)
class CalendarEvent:
    event_id: str
    calendar_id: str
    title: str
    starts_at: str
    ends_at: str | None = None
    location: str | None = None
    provider_id: str = "unknown"
    category: str = "unspecified"


class CalendarPort(Protocol):
    provider_id: str

    def list_events(self, account: CalendarAccount, start: str, end: str) -> list[CalendarEvent]:
        ...


class CalendarProviderRouter:
    def __init__(self) -> None:
        self._providers: dict[str, CalendarPort] = {}

    def register(self, provider: CalendarPort) -> None:
        if not provider.provider_id.strip():
            raise CalendarError("provider_id is required")
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> CalendarPort:
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise CalendarError(f"calendar provider is unavailable: {provider_id}") from exc


class CalendarService:
    def __init__(self, router: CalendarProviderRouter) -> None:
        self.router = router
        self._accounts: dict[str, CalendarAccount] = {}

    def register_account(self, account: CalendarAccount) -> CalendarAccount:
        if not account.calendar_id.strip() or not account.category.strip():
            raise CalendarError("calendar_id and category are required")
        self.router.get(account.provider_id)
        self._accounts[account.calendar_id] = account
        return account

    def list_events(self, *, start: str, end: str, categories: set[str] | None = None) -> list[CalendarEvent]:
        results: list[CalendarEvent] = []
        for account in self._accounts.values():
            if not account.enabled or (categories and account.category not in categories):
                continue
            results.extend(self.router.get(account.provider_id).list_events(account, start, end))
        return sorted(results, key=lambda event: (event.starts_at, event.event_id))


class IcsCalendarProvider:
    """Read-only local ICS provider; no calendar application is assumed."""

    provider_id = "ics-file"

    def __init__(self, paths: dict[str, Path]) -> None:
        self.paths = {key: Path(value).expanduser().resolve(strict=True) for key, value in paths.items()}

    def list_events(self, account: CalendarAccount, start: str, end: str) -> list[CalendarEvent]:
        path = self.paths.get(account.calendar_id)
        if path is None or not path.is_file():
            raise CalendarError("calendar file is unavailable")
        start_dt = _parse(start)
        end_dt = _parse(end)
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
        events: list[CalendarEvent] = []
        current: dict[str, str] | None = None
        for line in lines + ["END:VEVENT"]:
            if line == "BEGIN:VEVENT":
                current = {}
            elif line == "END:VEVENT" and current is not None:
                begins = current.get("DTSTART")
                if begins:
                    begins_dt = _parse_ics(begins)
                    ends = _parse_ics(current["DTEND"]) if current.get("DTEND") else None
                    if begins_dt < end_dt and (ends is None or ends > start_dt):
                        events.append(CalendarEvent(
                            event_id=current.get("UID", uuid4().hex),
                            calendar_id=account.calendar_id,
                            title=current.get("SUMMARY", "Untitled event"),
                            starts_at=begins_dt.isoformat(),
                            ends_at=ends.isoformat() if ends else None,
                            location=current.get("LOCATION"),
                            provider_id=self.provider_id,
                            category=account.category,
                        ))
                current = None
            elif current is not None and ":" in line:
                key, value = line.split(":", 1)
                current[key.split(";", 1)[0]] = value
        return events


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise CalendarError("calendar timestamps require a timezone")
    return parsed.astimezone(timezone.utc)


def _parse_ics(value: str) -> datetime:
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
