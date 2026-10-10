"""Explicit, read-only Phase 4 CLI capability routing.

This small boundary prevents provider requests from falling through to a model
response. Mutating file operations are intentionally not routed here.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.sandy.cognition.context.files import FileRef
from src.sandy.cognition.context.screen import ScreenCaptureError, ScreenCaptureRequest
from src.sandy.cognition.context.calendar import CalendarError, CalendarEvent


def handle_phase4_request(sandy: Any, text: str) -> str | None:
    normalized = text.strip()
    command_text = normalized.rstrip(".!?").strip()
    lowered = command_text.casefold()
    if lowered in {"health", "sandy health", "system health", "diagnostics", "system diagnostics"}:
        report = sandy.operational_health()
        lines = ["Sandy operational health:"]
        for component, observation in report["components"].items():
            lines.append(f"- {component}: {observation['status']} ({observation['reason_code']})")
        return "\n".join(lines)
    calendar_response = _handle_calendar(sandy, command_text, lowered)
    if calendar_response is not None:
        return calendar_response
    if "current time" in lowered and "online" in lowered:
        return "Sandy cannot perform an online search because no trusted web capability is available. The local current time is not an online search result."
    if lowered in {"system time", "what time is it", "what is the current time", "what is current time", "what's current time", "what's the current time", "current time", "time", "today time", "today's time", "todat time"}:
        now = datetime.now().astimezone()
        return f"The current time is {now.strftime('%H:%M:%S')} ({now.tzname() or 'local timezone'})."
    if lowered in {"date", "what is the date", "what is today's date", "current date", "today's date", "today date"}:
        now = datetime.now().astimezone()
        return f"Today's date is {now.strftime('%Y-%m-%d')}."
    if lowered in {"date time", "date and time", "what is the date and time", "current date and time", "datetime"}:
        now = datetime.now().astimezone()
        return f"The current date and time is {now.strftime('%Y-%m-%d %H:%M:%S')} ({now.tzname() or 'local timezone'})."
    if lowered in {"timezone", "what is my timezone", "what timezone am i in", "current timezone"}:
        now = datetime.now().astimezone()
        return f"The current timezone is {now.tzname() or str(now.tzinfo)}."
    if lowered in {"what appears to be happening right now", "what is happening right now", "which meeting am i attending", "what meeting am i attending"}:
        scope = sandy.identity.identity_id
        observations = sandy.context_observations.store.list_for_scope(scope)
        result = sandy.fusion.fuse(observations, scope=scope)
        if not result.claims:
            return "I cannot determine the current situation reliably because no fresh trusted context evidence is available."
        conflicted = [claim for claim in result.claims if claim.status == "conflicted"]
        if conflicted:
            return "The current context is conflicting, so I cannot determine the situation reliably. Supporting and conflicting evidence was preserved."
        return "Current evidence is available, but it does not by itself prove attendance or user activity."
    if lowered in {"listen to this audio", "listen to audio", "hear this audio", "speak", "listen"} or lowered.startswith("speak:"):
        if not getattr(sandy.audio.router, "sources", {}) or not getattr(sandy.audio.router, "speech", {}):
            return "No trusted audio capture and speech capability is registered. Sandy will not claim to have heard audio."
        return "A trusted audio capability is registered, but an explicit audio capture request is required."
    if lowered in {"voice microphones", "list microphones", "list voice microphones"}:
        devices = getattr(getattr(sandy, "local_voice", None), "device_service", None)
        if devices is None:
            return "Local voice is unavailable in this Sandy release profile."
        try:
            microphones = devices.microphones()
            selected = devices.selected_device_id()
        except Exception as exc:  # Native discovery must fail closed.
            return f"Microphone discovery is unavailable: {exc}"
        if not microphones:
            return "No microphones are available."
        return "Available microphones:\n" + "\n".join(
            f"- {index}: {item.display_name or item.device_id}"
            + (" (selected)" if item.device_id == selected else "")
            + (" (system default)" if item.preferred or item.properties.get("is_default") else "")
            for index, item in enumerate(microphones, start=1)
        )
    match = re.fullmatch(r"(?:voice\s+)?(?:use|select|change to)\s+microphone\s+(\d+)", lowered)
    if match:
        devices = getattr(getattr(sandy, "local_voice", None), "device_service", None)
        if devices is None:
            return "Local voice is unavailable in this Sandy release profile."
        try:
            microphones = devices.microphones()
            index = int(match.group(1)) - 1
            if index < 0 or index >= len(microphones):
                return "That microphone number is unavailable. Run 'voice microphones' first."
            selected = devices.select("user-primary", microphones[index].device_id)
            return f"Selected microphone: {selected.display_name or selected.device_id}. Sandy will keep using it until you change it."
        except Exception as exc:  # No fallback to a different microphone.
            return f"Microphone selection failed safely: {exc}"
    if lowered in {"allow microphone access", "allow sandy microphone access", "request microphone permission"}:
        if not getattr(sandy.config, "local_voice_enabled", False):
            return "Local voice is unavailable in this Sandy release profile."
        decision = sandy.security.authorize("user-primary", "read", "context")
        if not decision.allowed:
            return "Microphone permission request was denied by Sandy Security."
        adapter = getattr(sandy.acquisition, "adapter", None)
        helper = getattr(adapter, "helper", None)
        if helper is None:
            return "The identified macOS microphone helper is unavailable."
        try:
            result = helper.request("request_permission", capability="audio.capture")
        except Exception:
            return "macOS microphone permission could not be requested safely."
        if result.status == "granted":
            return "macOS microphone access is granted. Use 'voice microphones' to review the selected device, then /voice or Control + Option + Space to speak."
        if result.status in {"denied", "restricted"}:
            return "macOS microphone access was not granted. Sandy will not record or retry automatically."
        return "macOS microphone permission is still undetermined; no recording was started."

    if lowered in {"files.list", "list files", "show my files"}:
        entries = sandy.files.list("local")
        if not entries:
            return "No files are available in Sandy's registered local scope."
        return "Registered files:\n" + "\n".join(f"- {entry.ref.file_id} ({entry.kind})" for entry in entries)

    if lowered == "files.search":
        return "Filesystem search requires a query."
    if re.fullmatch(r"files\.(?:create|write|move|copy|delete)(?:\s+.*)?", command_text, re.IGNORECASE):
        return "Filesystem mutation requires an explicitly registered capability and exact Agency authorization."

    match = re.fullmatch(r"(?:files\.metadata|metadata for file)\s+(.+)", command_text, re.IGNORECASE)
    if match:
        try:
            metadata = sandy.files.metadata(FileRef("local", _safe_file_id(match.group(1))))
        except (ValueError, RuntimeError) as exc:
            return f"Filesystem request failed safely: {exc}"
        return f"{metadata.name}: {metadata.kind}, {metadata.size_bytes} bytes."

    match = re.fullmatch(r"(?:files\.read|read file)\s+(.+)", command_text, re.IGNORECASE)
    if match:
        try:
            content = sandy.files.read(FileRef("local", _safe_file_id(match.group(1))))
        except (ValueError, RuntimeError) as exc:
            return f"Filesystem request failed safely: {exc}"
        return content.decode("utf-8", errors="replace")

    match = re.fullmatch(r"(?:files\.search|search files)\s+(.+)", command_text, re.IGNORECASE)
    if match:
        results = sandy.files.search("local", match.group(1).strip())
        return "Matching files:\n" + "\n".join(f"- {entry.ref.file_id}" for entry in results) if results else "No matching files."

    if lowered in {"take a screenshot", "screen.capture", "capture my screen"}:
        if not sandy.config.native_sensor_capture_enabled:
            return "Screen capture is unavailable in the personal local release. It is intentionally disabled until its separate consent and live-acceptance work is complete."
        return _capture(sandy, ScreenCaptureRequest(target="all"))
    match = re.fullmatch(r"capture display\s+(\d+)", command_text, re.IGNORECASE)
    if match:
        if not sandy.config.native_sensor_capture_enabled:
            return "Screen capture is unavailable in the personal local release. It is intentionally disabled until its separate consent and live-acceptance work is complete."
        return _capture(sandy, ScreenCaptureRequest(target="display", display=int(match.group(1))))
    if lowered in {"capture the current window", "capture current window"}:
        return "Current-window capture requires an explicitly approved window ID."
    return None


def _handle_calendar(sandy: Any, text: str, lowered: str) -> str | None:
    calendar = getattr(sandy, "calendar", None)
    if calendar is None:
        return None
    pending = calendar.pending_action_id
    if pending and lowered in {"yes", "yes save it", "confirm", "approve", "approve it"}:
        try:
            sandy.agency.approve_action(pending, approved_by="user-primary", reason="Explicit calendar confirmation")
            outcome = sandy.agency.execute_action(pending)
            calendar.pending_action_id = None
            if not outcome.success:
                return f"Calendar change failed safely: {outcome.error_message or 'unknown failure'}."
            return "Calendar change completed: " + str(outcome.result.get("operation", "mutation")) + "."
        except Exception as exc:
            return f"Calendar change was not applied safely: {exc}"
    if pending and lowered in {"no", "cancel", "cancel it", "don't save", "do not save"}:
        try:
            sandy.agency.deny_action(pending, approved_by="user-primary", reason="User declined calendar change")
        except Exception:
            pass
        calendar.pending_action_id = None
        return "Calendar change cancelled; no event was modified."

    reminder_mutation = _parse_reminder_mutation(text, calendar)
    if reminder_mutation is not None:
        operation, event = reminder_mutation
        if operation == "remove":
            summary = f"remove all reminders from {event.title}"
        else:
            offsets = ", ".join(f"{offset} minutes before" for offset in event.reminder_rules)
            summary = f"set reminders for {event.title}: {offsets}"
        return _propose_calendar_action(sandy, calendar, "update", event, summary=summary)

    if re.search(r"\b(?:cancel|delete|remove)\b", lowered) and re.search(r"\b(?:event|meeting|appointment)\b", lowered):
        event = _find_calendar_event(calendar, re.sub(r"(?i).*?\b(?:event|meeting|appointment)\b\s*", "", text))
        if event is None:
            return "I could not identify a calendar event to cancel."
        return _propose_calendar_action(sandy, calendar, "delete", event)

    move_match = re.search(r"(?is)\b(?:move|reschedule|update)\b\s+(.+?)\s+to\s+(\d{4}-\d{2}-\d{2})\s+at\s+(\d{1,2}:\d{2})", text)
    if move_match:
        event = _find_calendar_event(calendar, move_match.group(1))
        if event is None:
            return "I could not identify a calendar event to update."
        local = datetime.fromisoformat(f"{move_match.group(2)}T{move_match.group(3)}").astimezone()
        duration = max(1, int((_parse_iso(event.ends_at) - _parse_iso(event.starts_at)).total_seconds() // 60)) if event.ends_at else 60
        updated = CalendarEvent(**{**event.__dict__, "starts_at": local.isoformat(), "ends_at": (local + timedelta(minutes=duration)).isoformat()})
        return _propose_calendar_action(sandy, calendar, "update", updated)

    if "reminder" in lowered:
        now = datetime.now().astimezone()
        if any(word in lowered for word in ("due", "upcoming")):
            events = calendar.due_reminders(now=now.isoformat(), horizon_minutes=24 * 60)
            return _render_reminders(events, due_only=True)
        events = calendar.reminder_events(
            start=now.isoformat(), end=(now + timedelta(days=365)).isoformat()
        )
        return _render_reminders(events, due_only=False)

    if _looks_like_calendar_mutation(lowered):
        event = _parse_calendar_event(text, calendar)
        if event is None:
            return "Please provide an event title and a timezone-qualified date, for example: add event Team review on 2026-10-10 at 14:00 for 60 minutes."
        return _propose_calendar_action(sandy, calendar, "create", event)
    if _is_calendar_query(lowered):
        now = datetime.now().astimezone()
        if "tomorrow" in lowered:
            start_local = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            end_local = start_local + timedelta(days=1)
            label = "tomorrow"
        elif "today" in lowered or "agenda" in lowered:
            start_local = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_local = start_local + timedelta(days=1)
            label = "today"
        else:
            start_local, end_local, label = now, now + timedelta(days=7), "the next 7 days"
        events = calendar.list_events(start=start_local.isoformat(), end=end_local.isoformat())
        return _render_calendar(events, label)
    if "remind" in lowered:
        return "A reminder request needs an event date and time; no reminder was created."
    return None


def _is_calendar_query(text: str) -> bool:
    return any(word in text for word in ("calendar", "agenda", "schedule", "events", "appointments")) and any(
        word in text for word in ("show", "list", "what", "on", "today", "tomorrow", "upcoming", "my")
    )


def _looks_like_calendar_mutation(text: str) -> bool:
    return bool(
        (re.search(r"\b(?:add|create|schedule|book)\b", text) and re.search(r"\b(?:event|meeting|appointment)\b", text))
        or re.search(r"\bremind\s+me\s+to\b", text)
    )


def _parse_calendar_event(text: str, calendar: Any) -> CalendarEvent | None:
    match = re.search(
        r"(?is)\b(?:add|create|schedule|book)\b\s+(?:a\s+)?(?:calendar\s+)?(?:event|meeting|appointment)\s+(.+?)\s+on\s+(\d{4}-\d{2}-\d{2})(?:\s+at\s+(\d{1,2}:\d{2}))?(?:\s+for\s+(\d+)\s+minutes?)?\s*$",
        text,
    )
    if not match:
        match = re.search(
            r"(?is)\bremind\s+me\s+to\s+(.+?)\s+on\s+(\d{4}-\d{2}-\d{2})(?:\s+at\s+(\d{1,2}:\d{2}))?(?:\s+for\s+(\d+)\s+minutes?)?\s*$",
            text,
        )
    if not match:
        return None
    title, day, clock, duration = match.groups()
    local = datetime.fromisoformat(f"{day}T{clock or '09:00'}").astimezone()
    end = local + timedelta(minutes=int(duration or 60))
    category = "work" if re.search(r"\bwork|office\b", title, re.I) else "personal"
    calendar_id = category if category in calendar._accounts else "personal"
    return CalendarEvent(
        event_id=f"event-{uuid4().hex}", calendar_id=calendar_id,
        title=title.strip(), starts_at=local.isoformat(), ends_at=end.isoformat(),
        provider_id="sandy-local", category=category, reminder_rules=(15,),
    )


def _parse_iso(value: str | None) -> datetime:
    if not value:
        raise ValueError("missing timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _find_calendar_event(calendar: Any, phrase: str) -> CalendarEvent | None:
    now = datetime.now().astimezone()
    events = calendar.list_events(start=now.isoformat(), end=(now + timedelta(days=366)).isoformat())
    needle = phrase.casefold().strip(" .?!")
    return next((event for event in events if needle in event.title.casefold()), None)


def _parse_reminder_mutation(text: str, calendar: Any) -> tuple[str, CalendarEvent] | None:
    lowered = text.casefold()
    if "reminder" not in lowered:
        return None
    remove = re.search(r"(?is)\b(?:remove|delete|clear|取消)\s+(?:the\s+)?reminder\s+(?:from|for)\s+(.+?)\s*$", text)
    if remove:
        event = _find_calendar_event(calendar, remove.group(1))
        return ("remove", CalendarEvent(**{**event.__dict__, "reminder_rules": ()})) if event else None
    add = re.search(
        r"(?is)\b(?:add|set|create)\s+(?:a\s+)?reminder\s+(?:for|on)\s+(.+?)\s+(?:(\d+)\s*(minutes?|mins?|hours?|hrs?|days?)\s+before|at\s+(\d{1,2}:\d{2}))\s*$",
        text,
    )
    if not add:
        return None
    event = _find_calendar_event(calendar, add.group(1))
    if event is None:
        return None
    amount, unit, clock = add.group(2), (add.group(3) or ""), add.group(4)
    if clock:
        reminder_time = datetime.fromisoformat(f"{_parse_iso(event.starts_at).date().isoformat()}T{clock}").astimezone()
        offset = max(0, int((_parse_iso(event.starts_at) - reminder_time).total_seconds() // 60))
    else:
        multiplier = 1440 if unit.startswith("day") else 60 if unit.startswith("hour") or unit.startswith("hr") else 1
        offset = int(amount) * multiplier
    return ("add", CalendarEvent(**{**event.__dict__, "reminder_rules": tuple(sorted(set(event.reminder_rules + (offset,)), reverse=True))}))


def _propose_calendar_action(
    sandy: Any, calendar: Any, operation: str, event: CalendarEvent, *, summary: str | None = None
) -> str:
    params = {"operation": operation, **_event_parameters(event)}
    if operation in {"update", "delete"}:
        params["expected_version"] = event.version
    try:
        intent = sandy.agency.create_intent(
            description=f"Modify Sandy calendar: {operation} {event.title}",
            action_type=f"calendar.{operation}", capability_id="calendar.sandy.local.mutate",
            reason="User requested a local calendar mutation", parameters=params, source="explicit",
        )
        action = sandy.agency.create_action(intent.intent_id, requested_by="user-primary", parameters=intent.parameters)
        calendar.pending_action_id = action.action_id
        detail = summary or f"calendar {operation} for {event.title}"
        return (f"I prepared this exact calendar change for review: {detail}. "
                "Reply 'yes' to approve this exact local-calendar change, or 'no' to cancel it.")
    except Exception as exc:
        return f"Calendar proposal failed safely: {exc}"


def _event_parameters(event: CalendarEvent) -> dict[str, Any]:
    return {
        "event_id": event.event_id, "calendar_id": event.calendar_id, "title": event.title,
        "starts_at": event.starts_at, "ends_at": event.ends_at, "category": event.category,
        "timezone_name": event.timezone_name, "all_day": event.all_day,
        "status": event.status, "participants": list(event.participants),
        "reminder_rules": list(event.reminder_rules), "location": event.location,
        "description": event.description,
    }


def _render_calendar(events: list[CalendarEvent], label: str) -> str:
    if not events:
        return f"Your Sandy calendar is clear for {label}."
    lines = [f"Your Sandy calendar for {label}:"]
    for event in events:
        start = datetime.fromisoformat(event.starts_at).astimezone().strftime("%Y-%m-%d %H:%M")
        suffix = f" — {event.location}" if event.location else ""
        lines.append(f"- {start}: {event.title} [{event.category}]{suffix}")
    return "\n".join(lines)


def _render_reminders(events: list[CalendarEvent], *, due_only: bool) -> str:
    if not events:
        return "There are no due Sandy calendar reminders." if due_only else "You have no scheduled Sandy calendar reminders."
    lines = ["Due Sandy calendar reminders:" if due_only else "Your scheduled Sandy calendar reminders:"]
    for event in events:
        start = _parse_iso(event.starts_at).astimezone()
        for offset in event.reminder_rules:
            reminder_at = start - timedelta(minutes=offset)
            state = " (due)" if reminder_at <= datetime.now().astimezone() else ""
            lines.append(f"- {event.title}: {reminder_at.strftime('%Y-%m-%d %H:%M')} ({offset} minutes before){state}")
    return "\n".join(lines)


def _safe_file_id(value: str) -> str:
    candidate = Path(value.strip())
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("file path must remain inside Sandy's registered scope")
    return str(candidate)


def _capture(sandy: Any, request: ScreenCaptureRequest) -> str:
    try:
        artifact = sandy.screen.capture(request, captured_at=datetime.now().astimezone().isoformat())
    except ScreenCaptureError as exc:
        return f"Screen capture unavailable: {exc}"
    return f"Screenshot captured: {artifact.artifact_id} ({artifact.width}x{artifact.height}), saved at {artifact.path}."
