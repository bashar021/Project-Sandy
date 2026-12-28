"""Phase 6A2 safety contracts for advanced local voice and sensors.

This module deliberately stops at policy and lifecycle boundaries.  It does
not open a microphone, install a wake-word engine, request OS permissions, or
acquire a sensor.  Those operations remain owned by Phase 4 adapters and the
Phase 6A voice session.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import uuid4


class AdvancedLocalError(ValueError):
    """Invalid advanced-local capability request."""


class AdvancedLocalMode(StrEnum):
    DISABLED = "disabled"
    CONSENT_REQUIRED = "consent_required"
    ENABLED = "enabled"
    REVOKED = "revoked"
    FAILED = "failed"


class BargeInState(StrEnum):
    IDLE = "idle"
    SPEAKING = "speaking"
    INTERRUPT_REQUESTED = "interrupt_requested"
    DRAINING = "draining"
    CANCELLED = "cancelled"


class SensorOnboardingStatus(StrEnum):
    REQUESTED = "requested"
    BLOCKED = "blocked"
    REVOKED = "revoked"


@dataclass(frozen=True)
class AdvancedLocalDecision:
    allowed: bool
    reason: str
    mode: AdvancedLocalMode


@dataclass(frozen=True)
class SensorOnboardingRequest:
    """A validated request handed to an existing Phase 4 acquisition gate."""

    request_id: str
    capability: str
    target_id: str | None
    session_id: str
    status: SensorOnboardingStatus
    provenance: tuple[str, ...]


class AdvancedLocalCapabilityController:
    """Deny-by-default lifecycle for Phase 6A2 local capabilities.

    Consent and Security authorization are separate inputs.  Neither speech
    content nor a model response can satisfy either input.  Enabling this
    controller only records an in-memory policy decision; an existing Phase 4
    adapter must still perform the bounded, permission-checked acquisition.
    """

    def __init__(self) -> None:
        self.mode = AdvancedLocalMode.DISABLED
        self._generation = 0

    def request_enable(
        self,
        *,
        consent_granted: bool,
        security_authorized: bool,
        os_permission_granted: bool,
        bounded_session: bool,
    ) -> AdvancedLocalDecision:
        if not consent_granted:
            self.mode = AdvancedLocalMode.CONSENT_REQUIRED
            return AdvancedLocalDecision(False, "explicit_consent_required", self.mode)
        if not security_authorized:
            self.mode = AdvancedLocalMode.DISABLED
            return AdvancedLocalDecision(False, "security_authorization_required", self.mode)
        if not os_permission_granted:
            self.mode = AdvancedLocalMode.DISABLED
            return AdvancedLocalDecision(False, "os_permission_required", self.mode)
        if not bounded_session:
            self.mode = AdvancedLocalMode.DISABLED
            return AdvancedLocalDecision(False, "bounded_session_required", self.mode)
        self._generation += 1
        self.mode = AdvancedLocalMode.ENABLED
        return AdvancedLocalDecision(True, "enabled_for_bounded_session", self.mode)

    def revoke(self) -> AdvancedLocalDecision:
        self._generation += 1
        self.mode = AdvancedLocalMode.REVOKED
        return AdvancedLocalDecision(False, "revoked", self.mode)

    def fail(self, reason: str = "provider_failure") -> AdvancedLocalDecision:
        if not reason.strip():
            raise AdvancedLocalError("failure reason is required")
        self.mode = AdvancedLocalMode.FAILED
        return AdvancedLocalDecision(False, reason, self.mode)

    def generation(self) -> int:
        return self._generation

    def request_sensor(
        self,
        capability: str,
        *,
        session_id: str,
        target_id: str | None = None,
        user_initiated: bool,
    ) -> SensorOnboardingRequest:
        if not capability.strip() or not session_id.strip():
            raise AdvancedLocalError("capability and session_id are required")
        if not user_initiated or self.mode is not AdvancedLocalMode.ENABLED:
            return SensorOnboardingRequest(
                request_id=f"sensor-request-{uuid4().hex}",
                capability=capability,
                target_id=target_id,
                session_id=session_id,
                status=SensorOnboardingStatus.BLOCKED,
                provenance=("advanced_local_gate", "no_acquisition_performed"),
            )
        return SensorOnboardingRequest(
            request_id=f"sensor-request-{uuid4().hex}",
            capability=capability,
            target_id=target_id,
            session_id=session_id,
            status=SensorOnboardingStatus.REQUESTED,
            provenance=("advanced_local_gate", "existing_phase4_gate_required"),
        )


class BargeInController:
    """Pure lifecycle state for interrupting spoken output safely."""

    def __init__(self) -> None:
        self.state = BargeInState.IDLE

    def begin_speaking(self) -> None:
        if self.state not in {BargeInState.IDLE, BargeInState.CANCELLED}:
            raise AdvancedLocalError(f"cannot start speaking from {self.state}")
        self.state = BargeInState.SPEAKING

    def request_interrupt(self) -> bool:
        if self.state is not BargeInState.SPEAKING:
            return False
        self.state = BargeInState.INTERRUPT_REQUESTED
        return True

    def begin_drain(self) -> None:
        if self.state is not BargeInState.INTERRUPT_REQUESTED:
            raise AdvancedLocalError(f"cannot drain from {self.state}")
        self.state = BargeInState.DRAINING

    def complete_cancel(self) -> None:
        if self.state not in {BargeInState.DRAINING, BargeInState.INTERRUPT_REQUESTED}:
            raise AdvancedLocalError(f"cannot cancel from {self.state}")
        self.state = BargeInState.CANCELLED

    def complete(self) -> None:
        if self.state is not BargeInState.SPEAKING:
            raise AdvancedLocalError(f"cannot complete from {self.state}")
        self.state = BargeInState.IDLE
