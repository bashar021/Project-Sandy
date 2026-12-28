"""Digital-environment context contracts and safe macOS provider boundary."""

from __future__ import annotations

import platform
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol

from .domains import ContextDomain, ContextDomainService, DomainObservation


class DigitalError(RuntimeError):
    pass


class DigitalState(StrEnum):
    AVAILABLE = "available"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"


class DigitalLifecycle(StrEnum):
    AVAILABLE = "available"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    PERMISSION_DENIED = "permission_denied"
    PERMISSION_REVOKED = "permission_revoked"


class DigitalFreshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DigitalObservation:
    subject: str
    predicate: str
    value: dict[str, str]
    observed_at: str
    source: str
    state: DigitalState
    provenance: dict[str, str]
    source_device: str = "unknown"
    freshness: DigitalFreshness = DigitalFreshness.UNKNOWN
    lifecycle: DigitalLifecycle = DigitalLifecycle.UNKNOWN


class DigitalProvider(Protocol):
    provider_id: str

    def active_application(self) -> DigitalObservation: ...
    def active_device(self) -> DigitalObservation: ...
    def service(self, service_name: str) -> DigitalObservation: ...
    def account(self, account_name: str) -> DigitalObservation: ...


class DigitalContextAdapter:
    def __init__(self, domains: ContextDomainService, *, freshness_seconds: int = 900) -> None:
        if freshness_seconds <= 0:
            raise ValueError("freshness_seconds must be positive")
        self.domains = domains
        self.freshness_seconds = freshness_seconds

    def observe(self, observation: DigitalObservation, *, scope: str) -> DigitalObservation:
        now = datetime.now(timezone.utc)
        try:
            observed = datetime.fromisoformat(observation.observed_at.replace("Z", "+00:00"))
            age = (now - observed.astimezone(timezone.utc)).total_seconds()
            freshness = DigitalFreshness.FRESH if 0 <= age <= self.freshness_seconds else DigitalFreshness.STALE
        except ValueError:
            freshness = DigitalFreshness.UNKNOWN
        self.domains.record(
            source_id=observation.source,
            event=DomainObservation(
                domain=ContextDomain.DIGITAL,
                subject=observation.subject,
                predicate=observation.predicate,
                value={**observation.value, "state": observation.state.value,
                       "freshness": freshness.value, "source_device": observation.source_device},
                observed_at=observation.observed_at,
                scope=scope,
                confidence=1.0 if observation.state == DigitalState.AVAILABLE else 0.0,
                provenance=observation.provenance,
            ),
        )
        return observation


class MacOSDigitalProvider:
    """Real macOS boundary; protected data is reported as unknown, never guessed."""

    provider_id = "macos-digital"

    def _observation(self, subject: str, predicate: str, value: dict[str, str], state: DigitalState, lifecycle: DigitalLifecycle = DigitalLifecycle.AVAILABLE) -> DigitalObservation:
        return DigitalObservation(subject, predicate, value, datetime.now(timezone.utc).isoformat(), self.provider_id, state, {"provider": self.provider_id, "platform": "macos"}, platform.node() or "macos-current", DigitalFreshness.FRESH, lifecycle)

    def active_application(self) -> DigitalObservation:
        if shutil.which("osascript") is None:
            return self._observation("device:current", "active_application", {}, DigitalState.UNAVAILABLE)
        try:
            result = subprocess.run(
                ["osascript", "-e", 'tell application "System Events" to get name of first process whose frontmost is true'],
                check=False, capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            return self._observation("device:current", "active_application", {}, DigitalState.UNAVAILABLE, DigitalLifecycle.UNAVAILABLE)
        if result.returncode != 0 or not result.stdout.strip():
            error = (result.stderr or "").lower()
            lifecycle = DigitalLifecycle.PERMISSION_DENIED if "not authorized" in error or "assistive" in error else DigitalLifecycle.UNKNOWN
            return self._observation("device:current", "active_application", {}, DigitalState.UNKNOWN, lifecycle)
        return self._observation("device:current", "active_application", {"name": result.stdout.strip()}, DigitalState.AVAILABLE)

    def active_device(self) -> DigitalObservation:
        return self._observation("device:current", "active_device", {"system": platform.system(), "release": platform.release()}, DigitalState.AVAILABLE)

    def service(self, service_name: str) -> DigitalObservation:
        if not service_name.strip():
            raise DigitalError("service_name is required")
        available = shutil.which(service_name) is not None
        return self._observation(f"service:{service_name}", "service_availability", {"name": service_name}, DigitalState.AVAILABLE if available else DigitalState.UNKNOWN)

    def account(self, account_name: str) -> DigitalObservation:
        if not account_name.strip():
            raise DigitalError("account_name is required")
        return self._observation(f"account:{account_name}", "account_context", {}, DigitalState.UNKNOWN)

    def active_activity(self) -> DigitalObservation:
        application = self.active_application()
        return DigitalObservation(
            subject=application.subject,
            predicate="active_digital_activity",
            value={"application": application.value.get("name", "")},
            observed_at=application.observed_at,
            source=application.source,
            state=application.state,
            provenance=application.provenance,
            source_device=application.source_device,
            freshness=application.freshness,
            lifecycle=application.lifecycle,
        )
