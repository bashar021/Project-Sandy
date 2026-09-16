"""Model-call observability (no secrets, no default prompt/response logging)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .responses import ModelStatus
from .sanitization import sanitize_error_message, sanitize_metadata


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ModelCallRecord:
    """Inspectable metadata for one model invocation."""

    request_id: str
    provider: str
    model: str
    status: str
    started_at: str
    completed_at: str
    latency_ms: float | None = None
    interaction_id: str | None = None
    usage: dict[str, Any] | None = None
    error_type: str | None = None
    finish_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ModelCallRecorder:
    """In-memory recorder for tests and local inspection."""

    def __init__(self) -> None:
        self._records: list[ModelCallRecord] = []

    def record(self, record: ModelCallRecord) -> None:
        """Accept a record after central sanitization of metadata / error fields."""
        safe_meta = sanitize_metadata(record.metadata)
        error_type = record.error_type
        if error_type and any(
            fragment in error_type.lower()
            for fragment in ("key", "secret", "token", "password")
        ):
            # Keep exception class names; strip accidental secret-bearing strings.
            error_type = sanitize_error_message(error_type, max_length=120)

        if safe_meta != record.metadata or error_type != record.error_type:
            record = ModelCallRecord(
                request_id=record.request_id,
                provider=record.provider,
                model=record.model,
                status=record.status,
                started_at=record.started_at,
                completed_at=record.completed_at,
                latency_ms=record.latency_ms,
                interaction_id=record.interaction_id,
                usage=record.usage,
                error_type=error_type,
                finish_reason=record.finish_reason,
                metadata=safe_meta,
            )
        self._records.append(record)

    def list_records(self) -> list[ModelCallRecord]:
        return list(self._records)

    def clear(self) -> None:
        self._records.clear()


def new_request_id() -> str:
    return f"model-req-{uuid4().hex}"


def status_value(status: ModelStatus | str) -> str:
    return status.value if isinstance(status, ModelStatus) else str(status)


def stamp_completed(
    *,
    provider: str,
    model: str,
    status: ModelStatus | str,
    started_monotonic: float,
    started_at: str | None = None,
    interaction_id: str | None = None,
    usage: dict[str, Any] | None = None,
    error_type: str | None = None,
    finish_reason: str | None = None,
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> ModelCallRecord:
    import time

    completed = time.monotonic()
    return ModelCallRecord(
        request_id=request_id or new_request_id(),
        provider=provider,
        model=model,
        status=status_value(status),
        started_at=started_at or _now(),
        completed_at=_now(),
        latency_ms=round((completed - started_monotonic) * 1000.0, 3),
        interaction_id=interaction_id,
        usage=usage,
        error_type=error_type,
        finish_reason=finish_reason,
        # Central sanitization also runs in recorder.record(); sanitize early too.
        metadata=sanitize_metadata(metadata),
    )
