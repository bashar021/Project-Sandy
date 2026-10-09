"""Dynamic, provider-neutral calendar read capability for Phase 4.

Calendars are accounts grouped by user-selected categories (for example,
office or personal).  Providers are registered at runtime; no provider is
hard-coded into the service.  The bundled ICS provider reads local `.ics`
files read-only and is useful for real exported calendars.  Network/provider
adapters can implement ``CalendarPort`` without changing this layer.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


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
    description: str | None = None
    timezone_name: str = "UTC"
    all_day: bool = False
    status: str = "confirmed"
    participants: tuple[str, ...] = ()
    recurrence_rule: str | None = None
    reminder_rules: tuple[int, ...] = ()
    source: str = "provider"
    provenance: dict[str, Any] | None = None
    version: int = 1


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
    def __init__(self, router: CalendarProviderRouter, state: SandyState | None = None) -> None:
        self.router = router
        self.state = state
        self._accounts: dict[str, CalendarAccount] = {}
        self.pending_action_id: str | None = None
        self._mutation_guard: Callable[[], bool] | None = None

    def set_mutation_guard(self, guard: Callable[[], bool]) -> None:
        self._mutation_guard = guard

    def _require_mutation_ready(self) -> None:
        if self._mutation_guard is not None and not self._mutation_guard():
            raise CalendarError("runtime is not ready for calendar mutation")

    def initialize(self) -> None:
        if self.state is None:
            return
        self.state.execute("""
            CREATE TABLE IF NOT EXISTS sandy_calendars (
                calendar_id TEXT PRIMARY KEY,
                provider_id TEXT NOT NULL,
                category TEXT NOT NULL,
                display_name TEXT NOT NULL,
                timezone_name TEXT NOT NULL DEFAULT 'UTC',
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self.state.execute("""
            CREATE TABLE IF NOT EXISTS sandy_calendar_events (
                event_id TEXT PRIMARY KEY,
                calendar_id TEXT NOT NULL REFERENCES sandy_calendars(calendar_id),
                title TEXT NOT NULL,
                description TEXT,
                starts_at TEXT NOT NULL,
                ends_at TEXT,
                timezone_name TEXT NOT NULL DEFAULT 'UTC',
                all_day INTEGER NOT NULL DEFAULT 0,
                location TEXT,
                status TEXT NOT NULL DEFAULT 'confirmed',
                participants_json TEXT NOT NULL DEFAULT '[]',
                recurrence_rule TEXT,
                reminder_rules_json TEXT NOT NULL DEFAULT '[]',
                source TEXT NOT NULL DEFAULT 'sandy-local',
                provenance_json TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        # Schema creation may leave the new pages in SQLite's WAL. Checkpoint
        # before callers take file-size/backup snapshots; this does not change
        # the database's durability or introduce a second persistence path.
        self.state.fetch_one("PRAGMA wal_checkpoint(FULL)")

    def register_local_calendar(
        self, calendar_id: str, *, category: str, display_name: str,
        timezone_name: str = "UTC", enabled: bool = True,
    ) -> CalendarAccount:
        if self.state is None:
            raise CalendarError("local calendar persistence is unavailable")
        account = CalendarAccount(calendar_id, "sandy-local", category, display_name, enabled)
        provider = self.router.get("sandy-local")
        if not isinstance(provider, LocalCalendarProvider):
            raise CalendarError("sandy-local provider is unavailable")
        provider.ensure_calendar(account, timezone_name)
        return self.register_account(account)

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

    def create_event(self, event: CalendarEvent) -> CalendarEvent:
        self._require_mutation_ready()
        return self._local_provider().create_event(event)

    def update_event(self, event: CalendarEvent, *, expected_version: int) -> CalendarEvent:
        self._require_mutation_ready()
        return self._local_provider().update_event(event, expected_version=expected_version)

    def delete_event(self, event_id: str, *, expected_version: int) -> CalendarEvent:
        self._require_mutation_ready()
        return self._local_provider().delete_event(event_id, expected_version=expected_version)

    def _local_provider(self) -> "LocalCalendarProvider":
        provider = self.router.get("sandy-local")
        if not isinstance(provider, LocalCalendarProvider):
            raise CalendarError("local calendar mutations are unavailable")
        return provider

    def due_reminders(self, *, now: str, horizon_minutes: int = 0) -> list[CalendarEvent]:
        """Return events whose stored reminder offsets are due; never sends notifications."""
        current = _parse(now)
        horizon = current.timestamp() + max(0, horizon_minutes) * 60
        events = self.list_events(
            start=current.isoformat(),
            end=datetime.fromtimestamp(horizon, tz=timezone.utc).isoformat(),
        )
        due: list[CalendarEvent] = []
        for event in events:
            start = _parse(event.starts_at).timestamp()
            if any(start - (offset * 60) <= current.timestamp() for offset in event.reminder_rules):
                due.append(event)
        return due

    def reminder_events(self, *, start: str, end: str) -> list[CalendarEvent]:
        """Return scheduled reminder-bearing events in a bounded time window."""
        return [
            event for event in self.list_events(start=start, end=end)
            if event.reminder_rules
        ]


class LocalCalendarProvider:
    """Sandy-owned SQLite calendar; mutations are primitives, not user authorization."""

    provider_id = "sandy-local"

    def __init__(self, state: SandyState) -> None:
        self.state = state
        self._runtime_fence: Callable[[Any], None] | None = None
        self._test_boundary_hook: Callable[[str, str], None] | None = None

    def set_runtime_fence(self, fence: Callable[[Any], None] | None) -> None:
        self._runtime_fence = fence

    def set_test_boundary_hook(self, hook: Callable[[str, str], None] | None) -> None:
        """Install a directly injected Gate 4 test hook; inert in production."""
        if hook is not None and os.environ.get("SANDY_GATE4_TEST_HOOKS") != "1":
            raise CalendarError("Gate 4 test hooks are disabled")
        self._test_boundary_hook = hook

    def ensure_calendar(self, account: CalendarAccount, timezone_name: str = "UTC") -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.state.execute("""
            INSERT INTO sandy_calendars(calendar_id, provider_id, category, display_name,
                timezone_name, enabled, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(calendar_id) DO UPDATE SET category=excluded.category,
                display_name=excluded.display_name, timezone_name=excluded.timezone_name,
                enabled=excluded.enabled, updated_at=excluded.updated_at
        """, (account.calendar_id, self.provider_id, account.category, account.display_name,
               timezone_name, int(account.enabled), now, now))

    def list_events(self, account: CalendarAccount, start: str, end: str) -> list[CalendarEvent]:
        start_dt, end_dt = _parse(start), _parse(end)
        rows = self.state.fetch_all("""
            SELECT event_id, calendar_id, title, description, starts_at, ends_at,
              timezone_name, all_day, location, status, participants_json,
              recurrence_rule, reminder_rules_json, source, provenance_json, version
            FROM sandy_calendar_events
            WHERE calendar_id = ? AND status <> 'cancelled'
              AND starts_at < ? AND (ends_at IS NULL OR ends_at > ?)
            ORDER BY starts_at, event_id
        """, (account.calendar_id, end_dt.isoformat(), start_dt.isoformat()))
        return [_event_from_row(row, account.category) for row in rows]

    def create_event(self, event: CalendarEvent) -> CalendarEvent:
        _validate_event(event)
        if event.provider_id not in {self.provider_id, "unknown"}:
            raise CalendarError("only Sandy-owned calendars can be mutated")
        if self.state.fetch_one("SELECT 1 FROM sandy_calendars WHERE calendar_id = ?", (event.calendar_id,)) is None:
            raise CalendarError("calendar is not registered")
        now = datetime.now(timezone.utc).isoformat()
        stored = CalendarEvent(**{**event.__dict__, "provider_id": self.provider_id,
                                  "source": "sandy-local", "version": 1})
        # ``event_id`` is the durable local mutation identity. If a process
        # commits the insert and dies before returning the Agency response, a
        # retry of the same approved command must return the existing row
        # rather than create a second event. A different payload with the same
        # identity is rejected as an idempotency conflict.
        def _existing(connection: Any) -> CalendarEvent | None:
            row = connection.execute("""
                SELECT e.event_id, e.calendar_id, e.title, e.description,
                    e.starts_at, e.ends_at, e.timezone_name, e.all_day,
                    e.location, e.status, e.participants_json,
                    e.recurrence_rule, e.reminder_rules_json, e.source,
                    e.provenance_json, e.version, c.category
                FROM sandy_calendar_events e
                JOIN sandy_calendars c ON c.calendar_id = e.calendar_id
                WHERE e.event_id = ?
            """, (event.event_id,)).fetchone()
            return _event_from_row(row[:-1], row[-1]) if row else None

        try:
            with self.state.transaction() as connection:
                if self._runtime_fence is not None:
                    self._runtime_fence(connection)
                existing = _existing(connection)
                if existing is not None:
                    if _same_create_identity(existing, stored):
                        result = existing
                    else:
                        raise CalendarError(
                            "calendar mutation identity already committed with different parameters"
                        )
                else:
                    connection.execute("""INSERT INTO sandy_calendar_events
                        (event_id, calendar_id, title, description, starts_at, ends_at, timezone_name,
                         all_day, location, status, participants_json, recurrence_rule,
                         reminder_rules_json, source, provenance_json, version, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        _event_values(stored) + (now, now))
                    if self._test_boundary_hook is not None:
                        self._test_boundary_hook("before_create_commit", stored.event_id)
                    result = stored
            if self._test_boundary_hook is not None:
                self._test_boundary_hook("after_create_commit", result.event_id)
            return result
        except sqlite3.IntegrityError as exc:
            # A concurrent request may have committed the same identity after
            # our read. Re-read after rollback and apply the same exact-payload
            # check; never turn a different payload into a duplicate event.
            with self.state._connect() as connection:
                existing = _existing(connection)
            if existing is not None and _same_create_identity(existing, stored):
                if self._test_boundary_hook is not None:
                    self._test_boundary_hook("after_create_commit", stored.event_id)
                return existing
            raise CalendarError("calendar event identity could not be committed safely") from exc

    def update_event(self, event: CalendarEvent, *, expected_version: int) -> CalendarEvent:
        _validate_event(event)
        updated = CalendarEvent(**{**event.__dict__, "provider_id": self.provider_id,
                                   "source": "sandy-local", "version": expected_version + 1})
        now = datetime.now(timezone.utc).isoformat()
        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            current = connection.fetch_one("SELECT version FROM sandy_calendar_events WHERE event_id = ?", (event.event_id,))
            if current is None:
                raise CalendarError("event is not found")
            if current[0] != expected_version:
                raise CalendarError("calendar event version conflict")
            connection.execute("""UPDATE sandy_calendar_events SET title=?, description=?, starts_at=?,
                ends_at=?, timezone_name=?, all_day=?, location=?, status=?, participants_json=?,
                recurrence_rule=?, reminder_rules_json=?, provenance_json=?, version=?, updated_at=?
                WHERE event_id=? AND version=?""", (
                    updated.title, updated.description, updated.starts_at, updated.ends_at,
                    updated.timezone_name, int(updated.all_day), updated.location, updated.status,
                    json.dumps(updated.participants), updated.recurrence_rule,
                    json.dumps(updated.reminder_rules), json.dumps(updated.provenance),
                    updated.version, now, updated.event_id, expected_version,
                ))
        return updated

    def delete_event(self, event_id: str, *, expected_version: int) -> CalendarEvent:
        now = datetime.now(timezone.utc).isoformat()
        with self.state.transaction() as connection:
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            row = connection.fetch_one("""SELECT event_id, calendar_id, title, description, starts_at,
                ends_at, timezone_name, all_day, location, status, participants_json,
                recurrence_rule, reminder_rules_json, source, provenance_json, version
                FROM sandy_calendar_events WHERE event_id=?""", (event_id,))
            if row is None:
                raise CalendarError("event is not found")
            if row[-1] != expected_version:
                raise CalendarError("calendar event version conflict")
            connection.execute("UPDATE sandy_calendar_events SET status='cancelled', version=?, updated_at=? WHERE event_id=? AND version=?",
                               (expected_version + 1, now, event_id, expected_version))
        cancelled = _event_from_row((*row[:-1], expected_version + 1), "unspecified")
        return CalendarEvent(**{**cancelled.__dict__, "status": "cancelled"})


class LocalCalendarAgencyExecutor:
    """Agency executor for exact, already-approved Sandy calendar mutations."""

    name = "sandy-local-calendar"

    def __init__(self, service: CalendarService) -> None:
        self.service = service

    def execute(self, action: Any) -> dict[str, Any]:
        params = dict(action.parameters)
        operation = params.pop("operation", "")
        if operation == "create":
            event = self.service.create_event(_event_from_parameters(params))
            return {"operation": operation, "event_id": event.event_id, "version": event.version}
        if operation == "update":
            expected = int(params.pop("expected_version"))
            event = self.service.update_event(_event_from_parameters(params), expected_version=expected)
            return {"operation": operation, "event_id": event.event_id, "version": event.version}
        if operation == "delete":
            event = self.service.delete_event(str(params["event_id"]), expected_version=int(params["expected_version"]))
            return {"operation": operation, "event_id": event.event_id, "version": event.version}
        raise CalendarError("unsupported calendar Agency operation")


def _validate_event(event: CalendarEvent) -> None:
    if not event.event_id.strip() or not event.calendar_id.strip() or not event.title.strip():
        raise CalendarError("event_id, calendar_id, and title are required")
    starts = _parse(event.starts_at)
    if event.ends_at is not None and _parse(event.ends_at) <= starts:
        raise CalendarError("event end must be after event start")
    if event.status not in {"confirmed", "tentative", "cancelled"}:
        raise CalendarError("unsupported calendar event status")


def _event_values(event: CalendarEvent) -> tuple[Any, ...]:
    return (
        event.event_id, event.calendar_id, event.title, event.description,
        event.starts_at, event.ends_at, event.timezone_name, int(event.all_day),
        event.location, event.status, json.dumps(event.participants),
        event.recurrence_rule, json.dumps(event.reminder_rules), event.source,
        json.dumps(event.provenance), event.version,
    )


def _same_create_identity(existing: CalendarEvent, requested: CalendarEvent) -> bool:
    """Compare immutable create-command fields for idempotent replay."""
    return (
        existing.event_id == requested.event_id
        and existing.calendar_id == requested.calendar_id
        and existing.title == requested.title
        and existing.description == requested.description
        and existing.starts_at == requested.starts_at
        and existing.ends_at == requested.ends_at
        and existing.timezone_name == requested.timezone_name
        and existing.all_day == requested.all_day
        and existing.location == requested.location
        and existing.status == requested.status
        and existing.participants == requested.participants
        and existing.recurrence_rule == requested.recurrence_rule
        and existing.reminder_rules == requested.reminder_rules
        and existing.provenance == requested.provenance
    )


def _event_from_parameters(values: dict[str, Any]) -> CalendarEvent:
    try:
        return CalendarEvent(
            event_id=str(values["event_id"]), calendar_id=str(values["calendar_id"]),
            title=str(values["title"]), starts_at=str(values["starts_at"]),
            ends_at=str(values["ends_at"]) if values.get("ends_at") else None,
            location=str(values["location"]) if values.get("location") else None,
            provider_id="sandy-local", category=str(values.get("category", "personal")),
            description=str(values["description"]) if values.get("description") else None,
            timezone_name=str(values.get("timezone_name", "UTC")),
            all_day=bool(values.get("all_day", False)), status=str(values.get("status", "confirmed")),
            participants=tuple(str(item) for item in values.get("participants", [])),
            recurrence_rule=str(values["recurrence_rule"]) if values.get("recurrence_rule") else None,
            reminder_rules=tuple(int(item) for item in values.get("reminder_rules", [])),
            source="sandy-local", provenance=values.get("provenance"),
            version=int(values.get("version", 1)),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise CalendarError("invalid calendar mutation parameters") from exc


def _event_from_row(row: tuple[Any, ...], category: str) -> CalendarEvent:
    return CalendarEvent(
        event_id=row[0], calendar_id=row[1], title=row[2], description=row[3],
        starts_at=row[4], ends_at=row[5], timezone_name=row[6], all_day=bool(row[7]),
        location=row[8], status=row[9], participants=tuple(json.loads(row[10] or "[]")),
        recurrence_rule=row[11], reminder_rules=tuple(json.loads(row[12] or "[]")),
        source=row[13], provenance=json.loads(row[14]) if row[14] else None,
        version=row[15], provider_id="sandy-local", category=category,
    )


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
