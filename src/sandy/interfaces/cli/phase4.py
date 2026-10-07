"""Explicit, read-only Phase 4 CLI capability routing.

This small boundary prevents provider requests from falling through to a model
response. Mutating file operations are intentionally not routed here.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from src.sandy.cognition.context.files import FileRef
from src.sandy.cognition.context.screen import ScreenCaptureError, ScreenCaptureRequest


def handle_phase4_request(sandy: Any, text: str) -> str | None:
    normalized = text.strip()
    command_text = normalized.rstrip(".!?").strip()
    lowered = command_text.casefold()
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
        return _capture(sandy, ScreenCaptureRequest(target="all"))
    match = re.fullmatch(r"capture display\s+(\d+)", command_text, re.IGNORECASE)
    if match:
        return _capture(sandy, ScreenCaptureRequest(target="display", display=int(match.group(1))))
    if lowered in {"capture the current window", "capture current window"}:
        return "Current-window capture requires an explicitly approved window ID."
    return None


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
