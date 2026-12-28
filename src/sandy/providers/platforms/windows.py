"""Windows platform adapter for Phase 4 Slice 6.

This module is the only Windows-specific boundary.  Sandy Core never imports
Win32, Windows Runtime, Core Audio, or Graphics Capture APIs.  On Windows,
the adapter can be backed by a native bridge or a supervised helper.  On all
other hosts it fails closed with ``UNSUPPORTED`` and performs no discovery or
acquisition.

The adapter owns native translation and lifecycle bookkeeping only.  Identity,
Security, effective permission policy, device selection, Slice 4 sessions,
observation validation, and Current Situation remain shared Sandy services.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Protocol

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    CaptureSession,
    CaptureSessionState,
    DeviceChangeEvent,
    DeviceDescriptor,
    DeviceEventType,
    DeviceSelectionPolicy,
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PlatformAdapter,
    select_devices,
)
from src.sandy.providers.platforms.windows_helper import (
    WindowsHelperClient,
    WindowsHelperError,
    WindowsHelperOperation,
    WindowsHelperResponse,
)


class WindowsNativeBridge(Protocol):
    """Typed seam for Win32/WinRT code or a supervised native helper."""

    def discover(self, device_type: DeviceType) -> AdapterResult: ...

    def permission_status(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState: ...

    def start(
        self,
        capability: str,
        authorization_reference: str,
        device_ids: tuple[str, ...],
        duration_seconds: int,
        target: dict[str, Any] | None = None,
    ) -> WindowsHelperResponse: ...

    def stop(self, capability: str, authorization_reference: str, device_ids: tuple[str, ...]) -> WindowsHelperResponse: ...

    def health(self) -> AdapterResult: ...


class WindowsHelperBridge:
    """Adapt the optional local helper to the shared native bridge contract."""

    def __init__(self, client: WindowsHelperClient) -> None:
        self.client = client

    def discover(self, device_type: DeviceType) -> AdapterResult:
        capability = {
            DeviceType.DISPLAY: "screen.capture",
            DeviceType.MICROPHONE: "audio.capture",
            DeviceType.LOCATION_PROVIDER: "location.observe",
        }.get(device_type)
        if capability is None:
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, f"Windows discovery is not implemented for {device_type.value}")
        try:
            response = self.client.request("discover", capability=capability)
        except WindowsHelperError as exc:
            return AdapterResult(AdapterResultStatus.FAILED, str(exc))
        if response.status != "ok":
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, response.payload.get("reason", "Windows discovery unavailable"))
        devices = tuple(self._descriptor(item, device_type) for item in response.payload.get("devices", ()))
        revision = int(response.payload.get("inventory_revision", 1))
        return AdapterResult(AdapterResultStatus.OK, "Windows helper devices discovered", devices, inventory_revision=revision)

    @staticmethod
    def _descriptor(item: dict[str, Any], device_type: DeviceType) -> DeviceDescriptor:
        device_id = str(item.get("device_id", "")).strip()
        if not device_id:
            raise WindowsHelperError("Windows helper returned a device without an opaque identifier")
        return DeviceDescriptor(
            device_id=device_id,
            device_type=device_type,
            provider_id="windows-platform",
            capabilities=tuple(str(value) for value in item.get("capabilities", ())),
            display_name=str(item.get("name", "")).strip() or None,
            transport_type=str(item.get("transport_type", "")).strip() or None,
            properties={"native_helper": True},
            inventory_revision=int(item.get("inventory_revision", 0)),
        )

    def permission_status(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState:
        try:
            response = self.client.request("permission_status", capability=capability, device_ids=device_ids)
        except WindowsHelperError:
            return OSAuthorizationState.UNAVAILABLE
        return {
            "granted": OSAuthorizationState.GRANTED,
            "denied": OSAuthorizationState.DENIED,
            "restricted": OSAuthorizationState.RESTRICTED,
            "undetermined": OSAuthorizationState.UNDETERMINED,
            "unknown": OSAuthorizationState.UNAVAILABLE,
            "unavailable": OSAuthorizationState.UNAVAILABLE,
            "unsupported": OSAuthorizationState.UNAVAILABLE,
        }.get(response.status, OSAuthorizationState.UNAVAILABLE)

    def start(self, capability: str, authorization_reference: str, device_ids: tuple[str, ...], duration_seconds: int, target: dict[str, Any] | None = None) -> WindowsHelperResponse:
        return self.client.request("start", capability=capability, authorization_reference=authorization_reference, device_ids=device_ids, duration_seconds=duration_seconds, target=target)

    def stop(self, capability: str, authorization_reference: str, device_ids: tuple[str, ...]) -> WindowsHelperResponse:
        return self.client.request("stop", capability=capability, authorization_reference=authorization_reference, device_ids=device_ids)

    def health(self) -> AdapterResult:
        try:
            response = self.client.request("health", capability="platform.health")
        except WindowsHelperError as exc:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, str(exc))
        return AdapterResult(AdapterResultStatus.OK if response.status == "ok" else AdapterResultStatus.UNAVAILABLE, response.payload.get("reason", "Windows helper health check"))


class WindowsPlatformAdapter(PlatformAdapter):
    """Windows adapter with exact target binding and fail-closed host checks."""

    platform_id = "windows-platform"

    def __init__(self, *, native: WindowsNativeBridge | None = None, helper: WindowsHelperClient | None = None, clock: Callable[[], datetime] | None = None) -> None:
        if native is not None and helper is not None:
            raise ValueError("provide native or helper, not both")
        self.native = native or (WindowsHelperBridge(helper) if helper is not None else None)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.sessions: dict[str, CaptureSession] = {}
        self._listeners: list[Callable[[DeviceDescriptor], None]] = []
        self._event_listeners: list[Callable[[DeviceChangeEvent], None]] = []
        self._operations: dict[str, WindowsHelperOperation] = {}

    @staticmethod
    def _supported() -> bool:
        return sys.platform == "win32"

    def health(self) -> AdapterResult:
        if not self._supported():
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "Windows adapter used on a non-Windows host")
        if self.native is None:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "Windows native bridge is not configured")
        return self.native.health()

    def discover(self, device_type: DeviceType) -> AdapterResult:
        if not self._supported():
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "Windows adapter used on a non-Windows host")
        if self.native is None:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "Windows native bridge is not configured")
        return self.native.discover(device_type)

    def os_authorization(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState:
        if not self._supported() or self.native is None:
            return OSAuthorizationState.UNAVAILABLE
        return self.native.permission_status(capability, device_ids)

    def start_capture(self, decision: EffectivePermissionDecision, policy: DeviceSelectionPolicy, *, now: datetime | None = None) -> AdapterResult:
        if not self._supported():
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "Windows adapter is unavailable on this host")
        if self.native is None:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "Windows native bridge is not configured")
        if decision.decision.value != "allow":
            return AdapterResult(AdapterResultStatus.DENIED, "effective permission does not allow acquisition")
        discovered = self.discover(policy.device_type)
        if discovered.status != AdapterResultStatus.OK:
            return discovered
        selected = select_devices(discovered.devices, policy, inventory_revision=discovered.inventory_revision)
        if selected.status != AdapterResultStatus.OK:
            return selected
        device_ids = tuple(item.device_id for item in selected.devices)
        if self.os_authorization(decision.capability, device_ids) != OSAuthorizationState.GRANTED:
            return AdapterResult(AdapterResultStatus.DENIED, "Windows OS authorization is not granted")
        started = (now or self.clock()).astimezone(timezone.utc)
        expires = datetime.fromisoformat(decision.expires_at) if decision.expires_at else started + timedelta(seconds=300)
        authorization_reference = f"permission:{decision.policy_version}:{decision.capability}"
        session = CaptureSession(
            session_id=f"windows-session-{len(self.sessions) + 1}",
            principal_id=decision.principal_id,
            capability=decision.capability,
            purpose=decision.purpose,
            device_ids=device_ids,
            authorization_reference=authorization_reference,
            started_at=started.isoformat(),
            expires_at=expires.isoformat(),
            state=CaptureSessionState.ACTIVE,
            simulated=False,
            policy_revision=decision.policy_revision,
            inventory_revision=discovered.inventory_revision,
        )
        self.sessions[session.session_id] = session
        try:
            if isinstance(self.native, WindowsHelperBridge):
                operation = self.native.client.start_operation(
                    capability=decision.capability,
                    authorization_reference=authorization_reference,
                    device_ids=device_ids,
                    duration_seconds=max(1, int((expires - started).total_seconds())),
                    target={"device_id": device_ids[0]} if policy.device_type == DeviceType.DISPLAY else None,
                )
                self._operations[session.session_id] = operation
            else:
                response = self.native.start(decision.capability, authorization_reference, device_ids, max(1, int((expires - started).total_seconds())))
                if response.status not in {"ok", "pending"}:
                    self.sessions.pop(session.session_id, None)
                    return AdapterResult(AdapterResultStatus.FAILED, response.payload.get("reason", "Windows native start failed"))
        except Exception as exc:  # native boundary must fail closed
            self.sessions.pop(session.session_id, None)
            return AdapterResult(AdapterResultStatus.FAILED, f"Windows native start failed safely: {exc}")
        return AdapterResult(AdapterResultStatus.OK, "bounded Windows acquisition session started", session=session, inventory_revision=discovered.inventory_revision)

    def stop_capture(self, session_id: str, *, reason: str = "stopped") -> AdapterResult:
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown Windows capture session")
        if session.state != CaptureSessionState.ACTIVE:
            return AdapterResult(AdapterResultStatus.OK, "Windows capture session already terminated", session=session)
        if self.native is None:
            uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="Windows native bridge unavailable")
            self.sessions[session_id] = uncertain
            return AdapterResult(AdapterResultStatus.FAILED, "Windows native termination is unconfirmed", session=uncertain)
        operation = self._operations.pop(session_id, None)
        if operation is not None:
            if not operation.cancel():
                uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="Windows helper operation could not be terminated")
                self.sessions[session_id] = uncertain
                return AdapterResult(AdapterResultStatus.FAILED, "Windows native termination is unconfirmed", session=uncertain)
            stopped = replace(session, state=CaptureSessionState.STOPPED, termination_reason=reason)
            self.sessions[session_id] = stopped
            return AdapterResult(AdapterResultStatus.OK, "Windows capture termination confirmed", session=stopped)
        try:
            response = self.native.stop(session.capability, session.authorization_reference, session.device_ids)
        except Exception as exc:
            uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason=str(exc))
            self.sessions[session_id] = uncertain
            return AdapterResult(AdapterResultStatus.FAILED, "Windows native termination is unconfirmed", session=uncertain)
        if response.status not in {"ok", "pending"}:
            uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="native stop was not confirmed")
            self.sessions[session_id] = uncertain
            return AdapterResult(AdapterResultStatus.FAILED, "Windows native termination is unconfirmed", session=uncertain)
        stopped = replace(session, state=CaptureSessionState.STOPPED, termination_reason=reason)
        self.sessions[session_id] = stopped
        return AdapterResult(AdapterResultStatus.OK, "Windows capture termination confirmed", session=stopped)

    def start_native_operation(self, session_id: str, *, target: dict[str, Any] | None = None) -> WindowsHelperOperation:
        session = self.sessions.get(session_id)
        if session is None or session.state != CaptureSessionState.ACTIVE:
            raise WindowsHelperError("Windows capture session is not active")
        if not isinstance(self.native, WindowsHelperBridge):
            raise WindowsHelperError("active operation requires the supervised Windows helper")
        duration = max(1, int((datetime.fromisoformat(session.expires_at) - self.clock().astimezone(timezone.utc)).total_seconds()))
        operation = self.native.client.start_operation(
            capability=session.capability,
            authorization_reference=session.authorization_reference,
            device_ids=session.device_ids,
            duration_seconds=min(duration, 3600),
            target=target,
        )
        self._operations[session_id] = operation
        return operation

    def poll_session(self, session_id: str, *, now: datetime | None = None) -> AdapterResult:
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown Windows capture session")
        if session.state == CaptureSessionState.ACTIVE and (now or self.clock()).astimezone(timezone.utc) >= datetime.fromisoformat(session.expires_at):
            operation = self._operations.pop(session_id, None)
            if operation is not None and not operation.cancel():
                session = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="Windows helper operation could not be terminated at expiry")
                self.sessions[session_id] = session
                return AdapterResult(AdapterResultStatus.FAILED, "Windows session expired with unconfirmed termination", session=session)
            session = replace(session, state=CaptureSessionState.EXPIRED, termination_reason="session duration exceeded")
            self.sessions[session_id] = session
        return AdapterResult(AdapterResultStatus.OK, "Windows session state", session=session)

    def notify_device_event(self, event: DeviceChangeEvent) -> None:
        """Apply a native hot-plug event without selecting a replacement."""
        if event.device is not None:
            for listener in tuple(self._listeners):
                listener(event.device)
        for session_id, session in tuple(self.sessions.items()):
            if event.device and event.device.device_id in session.device_ids and event.event_type in {
                DeviceEventType.DISCONNECTED, DeviceEventType.UNAVAILABLE,
            } and session.state == CaptureSessionState.ACTIVE:
                operation = self._operations.pop(session_id, None)
                if operation is not None:
                    operation.cancel()
                self.sessions[session_id] = replace(session, state=CaptureSessionState.INTERRUPTED, termination_reason=event.reason)
        for listener in tuple(self._event_listeners):
            listener(event)

    def subscribe_device_changes(self, listener: Callable[[DeviceDescriptor], None]) -> None:
        self._listeners.append(listener)

    def subscribe_inventory_events(self, listener: Callable[[DeviceChangeEvent], None]) -> None:
        self._event_listeners.append(listener)
