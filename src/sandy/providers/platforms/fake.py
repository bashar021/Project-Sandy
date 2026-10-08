"""Deterministic simulated platform adapter for Phase 4 Slice 1.

This adapter never imports OS APIs, scans hardware, requests permissions, or
performs network/provider work. It is intentionally explicit about simulated
provenance so its results cannot be mistaken for live evidence.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Any, Callable

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    CaptureSession,
    CaptureSessionState,
    DeviceChangeEvent,
    DeviceAvailability,
    DeviceDescriptor,
    DeviceEventType,
    DeviceHealth,
    DeviceSelectionPolicy,
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PlatformAdapter,
    SensorObservation,
    select_devices,
)


class FakePlatformClock:
    def __init__(self, current: datetime | None = None) -> None:
        self.current = (current or datetime(2026, 1, 1, tzinfo=timezone.utc)).astimezone(timezone.utc)

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: int) -> None:
        self.current += timedelta(seconds=seconds)


class FakePlatformAdapter(PlatformAdapter):
    """Configurable fake supporting device, permission, and session failures."""

    platform_id = "fake-platform"

    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        self.clock = clock or FakePlatformClock()
        self.devices: dict[str, DeviceDescriptor] = {}
        self.permissions: dict[str, OSAuthorizationState] = {}
        self.sessions: dict[str, CaptureSession] = {}
        self.fail_capabilities: set[str] = set()
        self.stop_failure_sessions: set[str] = set()
        self.crash_capabilities: set[str] = set()
        self.unsupported_capabilities: set[str] = set()
        self._listeners: list[Callable[[DeviceDescriptor], None]] = []
        self._event_listeners: list[Callable[[DeviceChangeEvent], None]] = []
        self.inventory_revision = 0
        self._lock = RLock()

    def add_device(
        self,
        device_id: str,
        device_type: DeviceType,
        *,
        capabilities: tuple[str, ...] = (),
        properties: dict[str, Any] | None = None,
        preferred: bool = False,
        display_name: str | None = None,
        transport_type: str | None = None,
        health: DeviceHealth = DeviceHealth.HEALTHY,
    ) -> DeviceDescriptor:
        self.inventory_revision += 1
        descriptor = DeviceDescriptor(
            device_id=device_id,
            device_type=device_type,
            provider_id=self.platform_id,
            capabilities=capabilities,
            properties=properties or {},
            preferred=preferred,
            display_name=display_name,
            transport_type=transport_type,
            health=health,
            inventory_revision=self.inventory_revision,
        )
        self.devices[device_id] = descriptor
        self.permissions.setdefault(device_id, OSAuthorizationState.UNDETERMINED)
        self._notify(descriptor)
        self._notify_event(DeviceEventType.CONNECTED, descriptor, "device connected")
        return descriptor

    def set_permission(self, device_id: str, state: OSAuthorizationState) -> None:
        if device_id not in self.devices:
            raise ValueError(f"unknown fake device: {device_id}")
        self.permissions[device_id] = state

    def set_available(self, device_id: str, available: bool, *, failed: bool = False) -> None:
        current = self.devices.get(device_id)
        if current is None:
            raise ValueError(f"unknown fake device: {device_id}")
        state = DeviceAvailability.FAILED if failed else DeviceAvailability.CONNECTED if available else DeviceAvailability.DISCONNECTED
        self.inventory_revision += 1
        updated = replace(current, availability=state, inventory_revision=self.inventory_revision)
        self.devices[device_id] = updated
        if not available:
            for session_id, session in list(self.sessions.items()):
                if device_id in session.device_ids and session.state == CaptureSessionState.ACTIVE:
                    self.sessions[session_id] = replace(
                        session, state=CaptureSessionState.INTERRUPTED,
                        termination_reason="selected device disconnected",
                    )
        self._notify(updated)
        self._notify_event(
            DeviceEventType.AVAILABLE if available else (DeviceEventType.UNAVAILABLE if failed else DeviceEventType.DISCONNECTED),
            updated,
            "device availability changed",
        )

    def set_health(self, device_id: str, health: DeviceHealth) -> None:
        current = self.devices.get(device_id)
        if current is None:
            raise ValueError(f"unknown fake device: {device_id}")
        self.inventory_revision += 1
        updated = replace(current, health=health, inventory_revision=self.inventory_revision)
        self.devices[device_id] = updated
        if health != DeviceHealth.HEALTHY:
            for session_id, session in list(self.sessions.items()):
                if device_id in session.device_ids and session.state == CaptureSessionState.ACTIVE:
                    self.sessions[session_id] = replace(
                        session, state=CaptureSessionState.INTERRUPTED,
                        termination_reason="selected device became unhealthy",
                    )
        self._notify(updated)
        self._notify_event(DeviceEventType.HEALTH_CHANGED, updated, "device health changed")

    def set_capabilities(self, device_id: str, capabilities: tuple[str, ...]) -> None:
        current = self.devices.get(device_id)
        if current is None:
            raise ValueError(f"unknown fake device: {device_id}")
        self.inventory_revision += 1
        updated = replace(current, capabilities=capabilities, inventory_revision=self.inventory_revision)
        self.devices[device_id] = updated
        for session_id, session in list(self.sessions.items()):
            if (
                device_id in session.device_ids
                and session.state == CaptureSessionState.ACTIVE
                and session.capability not in capabilities
            ):
                self.sessions[session_id] = replace(
                    session, state=CaptureSessionState.INTERRUPTED,
                    termination_reason="selected device capability changed",
                )
        self._notify(updated)
        self._notify_event(DeviceEventType.CAPABILITIES_CHANGED, updated, "device capabilities changed")

    def discover(self, device_type: DeviceType) -> AdapterResult:
        if device_type.value in self.unsupported_capabilities or f"{device_type.value}.capture" in self.unsupported_capabilities:
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "fake platform capability is unsupported", inventory_revision=self.inventory_revision)
        devices = tuple(item for item in self.devices.values() if item.device_type == device_type)
        if not devices:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "no simulated devices are available", inventory_revision=self.inventory_revision)
        return AdapterResult(AdapterResultStatus.OK, "simulated devices discovered", devices, inventory_revision=self.inventory_revision, event_type=DeviceEventType.INVENTORY_REFRESHED)

    def os_authorization(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState:
        if capability in self.unsupported_capabilities:
            return OSAuthorizationState.UNAVAILABLE
        states = [self.permissions.get(device_id, OSAuthorizationState.UNDETERMINED) for device_id in device_ids]
        if not states:
            return OSAuthorizationState.UNDETERMINED
        if OSAuthorizationState.DENIED in states:
            return OSAuthorizationState.DENIED
        if OSAuthorizationState.RESTRICTED in states:
            return OSAuthorizationState.RESTRICTED
        if OSAuthorizationState.UNDETERMINED in states:
            return OSAuthorizationState.UNDETERMINED
        return OSAuthorizationState.GRANTED

    def start_capture(
        self,
        decision: EffectivePermissionDecision,
        policy: DeviceSelectionPolicy,
        *,
        now: datetime | None = None,
    ) -> AdapterResult:
        if decision.capability in self.unsupported_capabilities:
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "simulated capability is unsupported")
        if decision.decision.value != "allow":
            return AdapterResult(AdapterResultStatus.DENIED, "effective permission does not allow acquisition")
        selected = select_devices(tuple(self.devices.values()), policy, inventory_revision=self.inventory_revision)
        if selected.status != AdapterResultStatus.OK:
            return selected
        device_ids = tuple(item.device_id for item in selected.devices)
        if any(self.devices[item].availability != DeviceAvailability.CONNECTED for item in device_ids):
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "selected device is unavailable")
        os_state = self.os_authorization(decision.capability, device_ids)
        if os_state != OSAuthorizationState.GRANTED:
            return AdapterResult(AdapterResultStatus.DENIED, f"OS authorization is {os_state.value}")
        if decision.capability in self.fail_capabilities:
            return AdapterResult(AdapterResultStatus.FAILED, "simulated provider failure")
        started = (now or self.clock()).astimezone(timezone.utc)
        expiry = datetime.fromisoformat(decision.expires_at) if decision.expires_at else started + timedelta(seconds=300)
        session = CaptureSession(
            session_id=f"fake-session-{len(self.sessions) + 1}",
            principal_id=decision.principal_id,
            capability=decision.capability,
            purpose=decision.purpose,
            device_ids=device_ids,
            authorization_reference=f"permission:{decision.policy_version}:{decision.capability}",
            started_at=started.isoformat(),
            expires_at=expiry.isoformat(),
            state=CaptureSessionState.ACTIVE,
            simulated=True,
        )
        self.sessions[session.session_id] = session
        return AdapterResult(AdapterResultStatus.OK, "simulated capture session started", session=session)

    def stop_capture(self, session_id: str, *, reason: str = "stopped") -> AdapterResult:
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown capture session")
        if session_id in self.stop_failure_sessions:
            return AdapterResult(AdapterResultStatus.FAILED, "simulated stop acknowledgement failure", session=session)
        if session.state != CaptureSessionState.ACTIVE:
            return AdapterResult(AdapterResultStatus.OK, "capture session was already terminated", session=session)
        stopped = replace(session, state=CaptureSessionState.STOPPED, termination_reason=reason)
        self.sessions[session_id] = stopped
        return AdapterResult(AdapterResultStatus.OK, "simulated capture session stopped", session=stopped)

    def poll_session(self, session_id: str) -> AdapterResult:
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown capture session")
        if session.state == CaptureSessionState.ACTIVE and self.clock() >= datetime.fromisoformat(session.expires_at):
            session = replace(session, state=CaptureSessionState.EXPIRED, termination_reason="session duration exceeded")
            self.sessions[session_id] = session
        return AdapterResult(AdapterResultStatus.OK, "simulated session state", session=session)

    def emit_observation(
        self,
        session_id: str,
        value: Any,
        *,
        quality: float | None = 1.0,
        observed_at: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> AdapterResult:
        result = self.poll_session(session_id)
        if result.session is None or result.session.state != CaptureSessionState.ACTIVE:
            return AdapterResult(AdapterResultStatus.FAILED, "capture session is not active", session=result.session)
        session = result.session
        observation = SensorObservation(
            observation_id=f"fake-observation-{session_id}-{len(self.sessions)}",
            capability=session.capability,
            source_reference=self.platform_id,
            device_id=session.device_ids[0],
            observed_at=(observed_at or self.clock()).astimezone(timezone.utc).isoformat(),
            value=value,
            quality=quality,
            provenance={"mode": "simulated", "platform": self.platform_id, "session_id": session_id},
            expires_at=expires_at.astimezone(timezone.utc).isoformat() if expires_at else None,
            simulated=True,
        )
        return AdapterResult(AdapterResultStatus.OK, "simulated observation emitted", session=session, observation=observation)

    def subscribe_device_changes(self, listener: Callable[[DeviceDescriptor], None]) -> None:
        self._listeners.append(listener)

    def subscribe_inventory_events(self, listener: Callable[[DeviceChangeEvent], None]) -> None:
        self._event_listeners.append(listener)

    def health(self) -> AdapterResult:
        return AdapterResult(AdapterResultStatus.OK, "fake adapter is available")

    def _notify(self, descriptor: DeviceDescriptor) -> None:
        for listener in tuple(self._listeners):
            listener(descriptor)

    def _notify_event(self, event_type: DeviceEventType, device: DeviceDescriptor, reason: str) -> None:
        event = DeviceChangeEvent(event_type, device, self.inventory_revision, reason)
        for listener in tuple(self._event_listeners):
            listener(event)
