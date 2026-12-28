"""Bounded, privacy-first health and operational observability.

This module is deliberately not an executor, permission service, or second
database. Durable events are forwarded to the existing PersistenceService;
the bounded in-memory buffer is only a best-effort diagnostic view.
"""

from __future__ import annotations

import inspect
import json
import re
import threading
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any, Callable
from uuid import uuid4


class OperationalHealth(StrEnum):
    AVAILABLE = "AVAILABLE"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    PERMISSION_REQUIRED = "PERMISSION_REQUIRED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    UNKNOWN = "UNKNOWN"


class ProbeKind(StrEnum):
    PASSIVE = "PASSIVE"
    BOUNDED_LOCAL = "BOUNDED_LOCAL"
    ACTIVE_EXTERNAL = "ACTIVE_EXTERNAL"


class ObservabilityError(ValueError):
    pass


SAFE_REASON_CODES = frozenset({
    "ok", "configured", "not_configured", "unavailable", "permission_required",
    "integrity_failed", "schema_mismatch", "dependency_missing", "timed_out",
    "cancelled", "stale", "recovery_required", "monitoring_degraded",
    "probe_not_allowed", "probe_in_progress", "probe_failed", "unknown",
})
SAFE_EVENT_TYPES = frozenset({
    "startup", "shutdown", "health_check", "configuration_error",
    "dependency_unavailable", "database_error", "schema_error",
    "provider_unavailable", "permission_denied", "timeout",
    "recovery_required", "recovery_started", "recovery_completed",
    "recovery_failed", "unknown_external_effect", "monitoring_error",
})
ALLOWED_METADATA = frozenset({
    "source", "provider", "operation", "failure_count", "transition",
    "deadline_ms", "probe_kind", "status", "component_state",
})
TRANSITION_EVENTS = frozenset({"startup", "shutdown", "recovery_started", "recovery_completed", "recovery_failed"})
SEVERITY_RANK = {"INFO": 0, "WARNING": 1, "ERROR": 2, "CRITICAL": 3}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def new_correlation_id() -> str:
    """Create a diagnostic reference; it has no security or authorization power."""
    return f"corr-{uuid4().hex}"


@dataclass(frozen=True)
class OperationalEvent:
    event_id: str
    timestamp: str
    runtime_id: str | None
    component: str
    event_type: str
    severity: str
    status: OperationalHealth
    reason_code: str
    correlation_id: str
    metadata: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass(frozen=True)
class HealthObservation:
    component: str
    status: OperationalHealth
    observed_at: str
    freshness_seconds: int
    source: str
    provenance: dict[str, str]
    reason_code: str
    correlation_id: str

    def current(self, *, now: datetime | None = None) -> bool:
        observed = datetime.fromisoformat(self.observed_at)
        return (now or _now()) <= observed + timedelta(seconds=self.freshness_seconds)

    def to_dict(self, *, now: datetime | None = None) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value if self.current(now=now) else OperationalHealth.UNKNOWN.value
        data["fresh"] = self.current(now=now)
        return data


class OperationalEventSink:
    """Allowlisted, bounded event sink with non-recursive failure handling."""

    def __init__(self, persistence: Any | None = None, *, max_events: int = 500,
                 rate_limit_seconds: float = 5.0, max_metadata: int = 12,
                 max_age_seconds: int = 86_400, max_bytes: int = 1_000_000) -> None:
        self.persistence = persistence
        self.max_events = max(1, max_events)
        self.rate_limit_seconds = max(0.0, rate_limit_seconds)
        self.max_metadata = max(1, max_metadata)
        self.max_age_seconds = max(1, max_age_seconds)
        self.max_bytes = max(1024, max_bytes)
        self._events: deque[OperationalEvent] = deque(maxlen=self.max_events)
        self._fallback: deque[OperationalEvent] = deque(maxlen=10)
        self._last: dict[tuple[str, str, str], OperationalEvent] = {}
        self._trusted_correlations: deque[str] = deque(maxlen=4096)
        self._persistence_degraded = False
        self._lock = threading.RLock()

    @property
    def events(self) -> tuple[OperationalEvent, ...]:
        with self._lock:
            self._prune_locked(_now())
            return tuple(self._events)

    @property
    def fallback_events(self) -> tuple[OperationalEvent, ...]:
        with self._lock:
            return tuple(self._fallback)

    @property
    def health(self) -> OperationalHealth:
        """Health of the diagnostic path, never of Security or Agency."""
        with self._lock:
            return (OperationalHealth.DEGRADED if self._persistence_degraded
                    else OperationalHealth.AVAILABLE)

    def issue_correlation_id(self) -> str:
        """Issue an internal diagnostic reference for trusted propagation."""
        correlation_id = new_correlation_id()
        with self._lock:
            self._trusted_correlations.append(correlation_id)
        return correlation_id

    def is_trusted_correlation(self, correlation_id: str | None) -> bool:
        with self._lock:
            return correlation_id is not None and correlation_id in self._trusted_correlations

    def emit(self, *, component: str, event_type: str, severity: str,
              status: OperationalHealth, reason_code: str,
              runtime_id: str | None = None, metadata: dict[str, Any] | None = None,
              correlation_id: str | None = None, now: datetime | None = None) -> OperationalEvent | None:
        if reason_code not in SAFE_REASON_CODES:
            raise ObservabilityError("reason_code is not allowlisted")
        if severity not in SEVERITY_RANK:
            raise ObservabilityError("severity is not supported")
        if event_type not in SAFE_EVENT_TYPES:
            raise ObservabilityError("event_type is not allowlisted")
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", component):
            raise ObservabilityError("component label is not safe")
        if not self.is_trusted_correlation(correlation_id):
            correlation_id = None
        safe_metadata = {
            str(key): str(value)[:80] for key, value in (metadata or {}).items()
            if str(key) in ALLOWED_METADATA and _safe_metadata_value(value)
        }
        safe_metadata = dict(list(safe_metadata.items())[:self.max_metadata])
        event = OperationalEvent(
            event_id=f"ops-{uuid4().hex}", timestamp=_iso(now or _now()),
            runtime_id=runtime_id, component=component, event_type=event_type,
            severity=severity, status=status, reason_code=reason_code,
            correlation_id=correlation_id or self.issue_correlation_id(), metadata=safe_metadata,
        )
        key = (component, event_type, reason_code)
        with self._lock:
            previous = self._last.get(key)
            duplicate = previous is not None and (now or _now()) - datetime.fromisoformat(previous.timestamp) < timedelta(seconds=self.rate_limit_seconds)
            transition = event_type in TRANSITION_EVENTS or (previous is not None and previous.status != event.status)
            escalated = previous is not None and SEVERITY_RANK[severity] > SEVERITY_RANK[previous.severity]
            if duplicate and not (transition or escalated or severity in {"ERROR", "CRITICAL"}):
                return None
            self._events.append(event)
            self._prune_locked(datetime.fromisoformat(event.timestamp))
            self._last[key] = event
        # Routine health checks remain in the bounded diagnostic view, but only
        # the first observation and state/severity transitions become durable
        # infrastructure evidence. Probe frequency cannot grow the authoritative
        # event table without deleting any evidence.
        persist_event = event_type != "health_check" or previous is None or transition or escalated
        if persist_event:
            self._persist_best_effort(event)
        return event

    def _persist_best_effort(self, event: OperationalEvent) -> None:
        if self.persistence is None:
            return
        try:
            persisted = self.persistence.record_event(event.event_type, event.to_dict(), runtime_id=event.runtime_id)
            with self._lock:
                self._persistence_degraded = persisted is False
        except Exception:  # noqa: BLE001
            # Never emit a monitoring_error through this sink: that would recurse.
            with self._lock:
                self._fallback.append(event)
                self._persistence_degraded = True

    def _prune_locked(self, now: datetime) -> None:
        cutoff = now - timedelta(seconds=self.max_age_seconds)
        while self._events:
            oldest = self._events[0]
            if datetime.fromisoformat(oldest.timestamp) >= cutoff:
                break
            self._events.popleft()
        while self._events and sum(_event_size(item) for item in self._events) > self.max_bytes:
            self._events.popleft()


def _safe_metadata_value(value: Any) -> bool:
    text = str(value)
    return len(text) <= 80 and bool(re.fullmatch(r"[A-Za-z0-9_.:/-]+", text))


def _event_size(event: OperationalEvent) -> int:
    return len(json.dumps(event.to_dict(), sort_keys=True, separators=(",", ":")))


class HealthRegistry:
    """Freshness-aware component observations; never executes or authorizes."""

    def __init__(self, sink: OperationalEventSink) -> None:
        self.sink = sink
        self._observations: dict[str, HealthObservation] = {}
        self._lock = threading.RLock()

    def observe(self, *, component: str, status: OperationalHealth,
                source: str, provenance: dict[str, str], reason_code: str,
                freshness_seconds: int = 60, correlation_id: str | None = None,
                now: datetime | None = None) -> HealthObservation:
        if freshness_seconds <= 0:
            raise ObservabilityError("freshness_seconds must be positive")
        observation = HealthObservation(
            component=component, status=status, observed_at=_iso(now or _now()),
            freshness_seconds=freshness_seconds, source=source,
            provenance={str(k): str(v)[:200] for k, v in provenance.items()},
            reason_code=reason_code,
            correlation_id=(correlation_id if self.sink.is_trusted_correlation(correlation_id)
                            else self.sink.issue_correlation_id()),
        )
        with self._lock:
            self._observations[component] = observation
        self.sink.emit(component=component, event_type="health_check", severity="INFO",
                       status=status, reason_code=reason_code,
                       correlation_id=observation.correlation_id,
                       metadata={"source": source, "component_state": status.value})
        return observation

    def snapshot(self, *, now: datetime | None = None) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {key: value.to_dict(now=now) for key, value in self._observations.items()}


@dataclass(frozen=True)
class ProbeContext:
    deadline: datetime
    cancel_event: threading.Event
    kind: ProbeKind

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set() or _now() >= self.deadline


class ProbeCoordinator:
    """Minimal bounded probe runner; no background scheduling framework."""

    def __init__(self, sink: OperationalEventSink, *, max_workers: int = 1,
                 max_duration_seconds: float = 5.0) -> None:
        self.sink = sink
        self.max_workers = max(1, min(max_workers, 4))
        self.max_duration_seconds = max(0.05, min(max_duration_seconds, 30.0))
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="sandy-probe")
        self._active: dict[str, tuple[Future[Any], threading.Event]] = {}
        self._lock = threading.RLock()

    def run(self, key: str, probe: Callable[..., Any], *, kind: ProbeKind = ProbeKind.PASSIVE,
            timeout_seconds: float | None = None) -> Any:
        if kind is ProbeKind.ACTIVE_EXTERNAL:
            raise ObservabilityError("active external probes are not allowed by Gate 2")
        duration = min(self.max_duration_seconds, timeout_seconds or self.max_duration_seconds)
        with self._lock:
            existing = self._active.get(key)
            if existing is not None and not existing[0].done():
                raise ObservabilityError("probe is already in progress")
            self._active = {
                active_key: active_value
                for active_key, active_value in self._active.items()
                if not active_value[0].done()
            }
            if len(self._active) >= self.max_workers:
                raise ObservabilityError("probe concurrency limit reached")
            cancel_event = threading.Event()
            context = ProbeContext(_now() + timedelta(seconds=duration), cancel_event, kind)
            future = self._executor.submit(self._invoke, probe, context)
            self._active[key] = (future, cancel_event)
        try:
            result = future.result(timeout=duration)
            self.sink.emit(component=key, event_type="health_check", severity="INFO",
                           status=OperationalHealth.AVAILABLE, reason_code="ok",
                           metadata={"probe_kind": kind.value, "deadline_ms": int(duration * 1000)})
            return result
        except TimeoutError:
            cancel_event.set()
            self.sink.emit(component=key, event_type="timeout", severity="WARNING",
                           status=OperationalHealth.UNKNOWN, reason_code="timed_out",
                           metadata={"probe_kind": kind.value, "deadline_ms": int(duration * 1000)})
            raise ObservabilityError("probe timed out; termination is not confirmed")
        finally:
            if future.done():
                with self._lock:
                    self._active.pop(key, None)

    @staticmethod
    def _invoke(probe: Callable[..., Any], context: ProbeContext) -> Any:
        if len(inspect.signature(probe).parameters) == 0:
            return probe()
        return probe(context)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
