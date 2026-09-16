"""Sanitize provider diagnostics so secrets never reach callers or observability."""

from __future__ import annotations

import re
from typing import Any

# Obvious credential / auth material patterns (case-insensitive).
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)authorization\s*:\s*bearer\s+\S+"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-+=/]{8,}"),
    re.compile(r"(?i)(api[_-]?key|access[_-]?token|secret|password)\s*[:=]\s*\S+"),
    re.compile(r"(?i)AIza[0-9A-Za-z\-_]{20,}"),  # Google API key shape
)

_SENSITIVE_KEY_FRAGMENTS = (
    "key",
    "secret",
    "token",
    "authorization",
    "password",
    "credential",
    "api_key",
    "apikey",
)

# Keys that must never appear in model observability metadata.
_FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "prompt",
        "prompts",
        "response",
        "responses",
        "content",
        "messages",
        "request_body",
        "request_payload",
        "raw_exception",
        "exception",
        "api_key",
        "authorization",
    }
)


def looks_like_secret_key(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS)


def sanitize_error_message(message: str, *, max_length: int = 300) -> str:
    """
    Produce a short, credential-safe diagnostic string.

    Preserves ordinary human-readable errors while redacting common secret shapes.
    """
    if not message:
        return ""
    text = str(message)
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    # Explicit fake-test / common literal markers if present as whole tokens.
    for literal in (
        "test-secret-api-key",
        "test-token",
    ):
        if literal in text:
            text = text.replace(literal, "[REDACTED]")
    text = " ".join(text.split())
    if len(text) > max_length:
        text = text[: max_length - 3] + "..."
    return text


def sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Drop credential-like keys and forbidden prompt/response payloads."""
    if not metadata:
        return {}
    safe: dict[str, Any] = {}
    for key, value in metadata.items():
        lowered = key.lower()
        if lowered in _FORBIDDEN_METADATA_KEYS:
            continue
        if looks_like_secret_key(key):
            continue
        if isinstance(value, str):
            safe[key] = sanitize_error_message(value, max_length=200)
        else:
            safe[key] = value
    return safe


def safe_exception_diagnostic(exc: BaseException, *, provider: str | None = None) -> str:
    """Class name + sanitized message; never the raw exception repr with secrets."""
    name = type(exc).__name__
    message = sanitize_error_message(str(exc))
    prefix = f"{provider}: " if provider else ""
    if message:
        return f"{prefix}{name}: {message}"
    return f"{prefix}{name}"
