"""macOS platform adapter for Phase 4 Slice 5.

The module is intentionally isolated from Sandy Core. It performs only
supported, non-invasive discovery/authorization checks unless an explicit
caller invokes a bounded acquisition method through Slice 4. Optional PyObjC
bindings are detected at runtime; missing bindings fail closed.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    CaptureSession,
    CaptureSessionState,
    DeviceAvailability,
    DeviceDescriptor,
    DeviceSelectionPolicy,
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PlatformAdapter,
    select_devices,
)
from src.sandy.cognition.context.screen import (
    MacOSScreenProvider,
    ScreenCaptureRequest,
    ScreenCaptureService,
)
from src.sandy.providers.platforms.macos_helper import MacOSHelperClient, HelperOperation, HelperResponse, MacOSHelperError


class MacOSPlatformAdapter(PlatformAdapter):
    """Native macOS adapter with no fallback to another device or platform."""

    platform_id = "macos-platform"
    # Phase 6A's first live-acceptance envelope. Longer or background capture
    # needs a later, separately approved product decision.
    max_local_voice_capture_seconds = 5

    def __init__(
        self,
        *,
        artifact_dir: Path | None = None,
        command_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        helper: MacOSHelperClient | None = None,
    ) -> None:
        self.artifact_dir = Path(artifact_dir or Path.cwd() / "data" / "screen_artifacts").resolve()
        self._run = command_runner or subprocess.run
        self.helper = helper
        self.sessions: dict[str, CaptureSession] = {}
        self._native_capture_active: set[str] = set()
        self._operations: dict[str, HelperOperation] = {}
        self._completed_operations: dict[str, HelperResponse] = {}
        self._screen_provider = MacOSScreenProvider()

    @staticmethod
    def _supported() -> bool:
        return sys.platform == "darwin"

    @staticmethod
    def _opaque(prefix: str, value: str) -> str:
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]
        return f"{prefix}-{digest}"

    def discover(self, device_type: DeviceType) -> AdapterResult:
        if not self._supported():
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "macOS adapter used on a non-macOS host")
        if self.helper is not None:
            capability = {
                DeviceType.DISPLAY: "screen.capture",
                DeviceType.MICROPHONE: "audio.capture",
                DeviceType.LOCATION_PROVIDER: "location.observe",
            }.get(device_type)
            if capability is not None:
                try:
                    result = self.helper.request("discover", capability=capability)
                except MacOSHelperError as exc:
                    return AdapterResult(AdapterResultStatus.FAILED, str(exc))
                if result.status != "ok":
                    return AdapterResult(AdapterResultStatus.UNAVAILABLE, result.payload.get("reason", "native discovery unavailable"))
                descriptors = tuple(self._descriptor_from_helper(item, device_type) for item in result.payload.get("devices", []))
                return AdapterResult(AdapterResultStatus.OK, "macOS helper devices discovered", descriptors, inventory_revision=1)
        if device_type == DeviceType.DISPLAY:
            return self._discover_displays()
        if device_type == DeviceType.MICROPHONE:
            return self._discover_audio_inputs()
        if device_type == DeviceType.LOCATION_PROVIDER:
            return AdapterResult(
                AdapterResultStatus.OK,
                "macOS location capability descriptor",
                (DeviceDescriptor("location-provider", DeviceType.LOCATION_PROVIDER, self.platform_id, ("location.observe",)),),
                inventory_revision=1,
            )
        return AdapterResult(AdapterResultStatus.UNSUPPORTED, f"macOS discovery is not implemented for {device_type.value}")

    def _descriptor_from_helper(self, item: dict[str, Any], device_type: DeviceType) -> DeviceDescriptor:
        device_id = str(item.get("device_id", "")).strip()
        if not device_id:
            raise ValueError("native helper returned a device without an opaque identifier")
        return DeviceDescriptor(
            device_id=device_id,
            device_type=device_type,
            provider_id=self.platform_id,
            capabilities=tuple(str(value) for value in item.get("capabilities", ())),
            display_name=str(item.get("name", "")).strip() or None,
            properties={
                "native_helper": True,
                "is_default": bool(item.get("is_default", False)),
            },
            preferred=bool(item.get("is_default", False)),
        )

    def _discover_displays(self) -> AdapterResult:
        # Core Graphics is preferred when Quartz is installed. It is imported
        # only inside this platform module and never from Sandy Core.
        try:
            import Quartz  # type: ignore[import-not-found]

            max_displays = 32
            displays = (Quartz.CGGetActiveDisplayList(max_displays, None, None) or ())[1]
            descriptors = tuple(
                DeviceDescriptor(
                    device_id=f"display-{int(display_id)}",
                    device_type=DeviceType.DISPLAY,
                    provider_id=self.platform_id,
                    capabilities=("screen.capture",),
                    display_name=f"Display {index + 1}",
                    transport_type="display",
                    properties={"native_display_id": int(display_id)},
                )
                for index, display_id in enumerate(displays)
            )
            if descriptors:
                return AdapterResult(AdapterResultStatus.OK, "macOS displays discovered", descriptors, inventory_revision=1)
        except (ImportError, AttributeError, TypeError, ValueError):
            pass
        return AdapterResult(AdapterResultStatus.UNAVAILABLE, "Core Graphics display discovery bindings are unavailable")

    def _discover_audio_inputs(self) -> AdapterResult:
        if shutil.which("system_profiler") is None:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "macOS audio discovery is unavailable")
        try:
            completed = self._run(
                ["system_profiler", "SPAudioDataType", "-json"],
                check=False, capture_output=True, text=True, timeout=10,
            )
            if completed.returncode != 0:
                return AdapterResult(AdapterResultStatus.UNAVAILABLE, "macOS audio inventory failed")
            payload = json.loads(completed.stdout or "{}")
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "macOS audio inventory failed safely")
        rows: list[dict[str, Any]] = []
        for item in payload.get("SPAudioDataType", []):
            if isinstance(item, dict):
                rows.append(item)
                rows.extend(child for child in item.get("_items", []) if isinstance(child, dict))
        descriptors: list[DeviceDescriptor] = []
        for item in rows:
            name = str(item.get("_name", "")).strip()
            uid = str(item.get("coreaudio_device_uid", item.get("_spdisplays_display-id", name))).strip()
            if not name or not uid:
                continue
            descriptors.append(DeviceDescriptor(
                device_id=self._opaque("microphone", uid),
                device_type=DeviceType.MICROPHONE,
                provider_id=self.platform_id,
                capabilities=("audio.capture",),
                display_name=name,
                transport_type="unknown",
                properties={"native_uid_present": bool(uid)},
            ))
        if not descriptors:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "no macOS audio input devices were discovered")
        return AdapterResult(AdapterResultStatus.OK, "macOS audio inputs discovered", tuple(descriptors), inventory_revision=1)

    def os_authorization(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState:
        if not self._supported():
            return OSAuthorizationState.UNAVAILABLE
        if self.helper is not None:
            try:
                result = self.helper.request("permission_status", capability=capability, device_ids=device_ids)
            except MacOSHelperError:
                return OSAuthorizationState.UNAVAILABLE
            mapping = {
                "granted": OSAuthorizationState.GRANTED,
                "denied": OSAuthorizationState.DENIED,
                "restricted": OSAuthorizationState.RESTRICTED,
                "undetermined": OSAuthorizationState.UNDETERMINED,
                "unknown": OSAuthorizationState.UNAVAILABLE,
                "unavailable": OSAuthorizationState.UNAVAILABLE,
                "unsupported": OSAuthorizationState.UNAVAILABLE,
            }
            return mapping.get(result.status, OSAuthorizationState.UNAVAILABLE)
        if capability.startswith("screen."):
            try:
                import Quartz  # type: ignore[import-not-found]
                allowed = Quartz.CGPreflightScreenCaptureAccess()
                return OSAuthorizationState.GRANTED if allowed else OSAuthorizationState.DENIED
            except (ImportError, AttributeError):
                return OSAuthorizationState.UNKNOWN if hasattr(OSAuthorizationState, "UNKNOWN") else OSAuthorizationState.UNAVAILABLE
        if capability.startswith("audio.") or capability.startswith("microphone."):
            try:
                import AVFoundation  # type: ignore[import-not-found]
                status = AVFoundation.AVCaptureDevice.authorizationStatusForMediaType_(AVFoundation.AVMediaTypeAudio)
                mapping = {0: OSAuthorizationState.UNDETERMINED, 1: OSAuthorizationState.DENIED, 2: OSAuthorizationState.GRANTED, 3: OSAuthorizationState.RESTRICTED}
                return mapping.get(int(status), OSAuthorizationState.UNAVAILABLE)
            except (ImportError, AttributeError, TypeError, ValueError):
                return OSAuthorizationState.UNAVAILABLE
        if capability.startswith("location."):
            try:
                import CoreLocation  # type: ignore[import-not-found]
                status = CoreLocation.CLLocationManager.authorizationStatus()
                mapping = {0: OSAuthorizationState.DENIED, 2: OSAuthorizationState.DENIED, 3: OSAuthorizationState.GRANTED, 4: OSAuthorizationState.GRANTED}
                return mapping.get(int(status), OSAuthorizationState.UNAVAILABLE)
            except (ImportError, AttributeError, TypeError, ValueError):
                return OSAuthorizationState.UNAVAILABLE
        return OSAuthorizationState.UNAVAILABLE

    def start_capture(
        self,
        decision: EffectivePermissionDecision,
        policy: DeviceSelectionPolicy,
        *,
        now: datetime | None = None,
    ) -> AdapterResult:
        if not self._supported():
            return AdapterResult(AdapterResultStatus.UNSUPPORTED, "macOS adapter is unavailable on this host")
        if decision.decision.value != "allow":
            return AdapterResult(AdapterResultStatus.DENIED, "effective permission does not allow acquisition")
        discovered = self.discover(policy.device_type)
        if discovered.status != AdapterResultStatus.OK:
            return discovered
        selected = select_devices(discovered.devices, policy, inventory_revision=discovered.inventory_revision)
        if selected.status != AdapterResultStatus.OK:
            return selected
        device_ids = tuple(item.device_id for item in selected.devices)
        os_state = self.os_authorization(decision.capability, device_ids)
        if os_state != OSAuthorizationState.GRANTED:
            return AdapterResult(AdapterResultStatus.DENIED, f"macOS authorization is {os_state.value}")
        started = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        expires = datetime.fromisoformat(decision.expires_at) if decision.expires_at else started + timedelta(seconds=300)
        session = CaptureSession(
            session_id=f"macos-session-{len(self.sessions) + 1}",
            principal_id=decision.principal_id,
            capability=decision.capability,
            purpose=decision.purpose,
            device_ids=device_ids,
            authorization_reference=f"permission:{decision.policy_version}:{decision.capability}",
            started_at=started.isoformat(), expires_at=expires.isoformat(),
            state=CaptureSessionState.ACTIVE, simulated=False,
        )
        self.sessions[session.session_id] = session
        self._native_capture_active.add(session.session_id)
        return AdapterResult(AdapterResultStatus.OK, "bounded macOS acquisition session started", session=session, inventory_revision=discovered.inventory_revision)

    def stop_capture(self, session_id: str, *, reason: str = "stopped") -> AdapterResult:
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown macOS capture session")
        if session.state != CaptureSessionState.ACTIVE:
            return AdapterResult(AdapterResultStatus.OK, "macOS capture session already terminated", session=session)
        operation_confirmed = False
        if session.capability.startswith("screen."):
            operation_confirmed = self._screen_provider.cancel(session_id)
        if self.helper is not None:
            operation = self._operations.get(session_id)
            if operation is not None:
                if not operation.cancel():
                    uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="native helper operation could not be terminated")
                    self.sessions[session_id] = uncertain
                    return AdapterResult(AdapterResultStatus.FAILED, "native helper termination is unconfirmed", session=uncertain)
                self._operations.pop(session_id, None)
                operation_confirmed = True
            if not operation_confirmed:
                try:
                    helper_result = self.helper.request(
                        "stop", capability=session.capability,
                        authorization_reference=session.authorization_reference,
                        device_ids=session.device_ids,
                    )
                except MacOSHelperError as exc:
                    uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason=str(exc))
                    self.sessions[session_id] = uncertain
                    return AdapterResult(AdapterResultStatus.FAILED, "native helper termination is unconfirmed", session=uncertain)
                if helper_result.status not in {"ok", "pending"}:
                    uncertain = replace(session, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason="native helper did not confirm termination")
                    self.sessions[session_id] = uncertain
                    return AdapterResult(AdapterResultStatus.FAILED, "native helper termination is unconfirmed", session=uncertain)
        stopped = replace(session, state=CaptureSessionState.STOPPED, termination_reason=reason)
        self.sessions[session_id] = stopped
        self._native_capture_active.discard(session_id)
        return AdapterResult(AdapterResultStatus.OK, "macOS capture termination confirmed", session=stopped)

    def capture_microphone(self, session_id: str, *, duration_seconds: int) -> HelperOperation:
        session = self.sessions.get(session_id)
        if session is None or session.state != CaptureSessionState.ACTIVE:
            raise MacOSHelperError("macOS microphone session is not active")
        if session.capability != "audio.capture" or len(session.device_ids) != 1:
            raise MacOSHelperError("Phase 6A requires one explicitly bound microphone")
        if not 1 <= duration_seconds <= self.max_local_voice_capture_seconds:
            raise MacOSHelperError("Phase 6A microphone capture must be between 1 and 5 seconds")
        if self.helper is None:
            raise MacOSHelperError("macOS native helper is not configured")
        # whisper.cpp accepts WAV but not CAF.  The helper writes the selected
        # device's PCM stream to this short-lived, private temporary artifact.
        descriptor, artifact_path = tempfile.mkstemp(prefix="sandy-audio-", suffix=".wav", dir="/tmp")
        os.close(descriptor)
        os.unlink(artifact_path)
        operation = self.helper.start_operation(
            capability=session.capability,
            authorization_reference=session.authorization_reference,
            device_ids=session.device_ids, duration_seconds=duration_seconds,
            target={"artifact_path": artifact_path},
            cleanup_paths=(artifact_path,),
        )
        self._operations[session_id] = operation
        return operation

    def poll_session(self, session_id: str, *, now: datetime | None = None) -> AdapterResult:
        """Reconcile expiry and an active helper without claiming termination."""
        session = self.sessions.get(session_id)
        if session is None:
            return AdapterResult(AdapterResultStatus.INVALID, "unknown macOS capture session")
        if session.state != CaptureSessionState.ACTIVE:
            return AdapterResult(AdapterResultStatus.OK, "macOS capture session is terminal", session=session)
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if current >= datetime.fromisoformat(session.expires_at):
            stopped = self.stop_capture(session_id, reason="session expired")
            if stopped.status != AdapterResultStatus.OK:
                return stopped
            expired = replace(stopped.session, state=CaptureSessionState.EXPIRED)
            self.sessions[session_id] = expired
            return AdapterResult(AdapterResultStatus.OK, "macOS capture session expired", session=expired)
        operation = self._operations.get(session_id)
        if operation is None:
            return AdapterResult(AdapterResultStatus.OK, "macOS capture session active", session=session)
        try:
            result = operation.poll()
        except MacOSHelperError:
            failed = replace(session, state=CaptureSessionState.FAILED, termination_reason="native helper failed")
            self.sessions[session_id] = failed
            return AdapterResult(AdapterResultStatus.FAILED, "native helper failed", session=failed)
        if result is None:
            return AdapterResult(AdapterResultStatus.OK, "macOS capture session active", session=session)
        self._operations.pop(session_id, None)
        if result.status != "ok":
            failed = replace(session, state=CaptureSessionState.FAILED, termination_reason="native audio capture failed")
            self.sessions[session_id] = failed
            return AdapterResult(AdapterResultStatus.FAILED, "native audio capture failed", session=failed)
        completed = replace(session, state=CaptureSessionState.STOPPED, termination_reason="native capture completed")
        self.sessions[session_id] = completed
        self._native_capture_active.discard(session_id)
        # The typed result itself remains available only to the caller that
        # owns this adapter/session.  It is not persisted as sensor history.
        self._completed_operations[session_id] = result
        return AdapterResult(AdapterResultStatus.OK, "native audio capture completed", session=completed)

    def completed_operation(self, session_id: str) -> HelperResponse | None:
        """Consume the native result for a successfully completed session."""
        return self._completed_operations.pop(session_id, None)

    def acquire_location(self, session_id: str, *, timeout_seconds: int = 10) -> HelperOperation:
        session = self.sessions.get(session_id)
        if session is None or session.state != CaptureSessionState.ACTIVE:
            raise MacOSHelperError("macOS location session is not active")
        if self.helper is None:
            raise MacOSHelperError("macOS native helper is not configured")
        operation = self.helper.start_operation(
            capability=session.capability,
            authorization_reference=session.authorization_reference,
            device_ids=session.device_ids, duration_seconds=min(timeout_seconds, 10),
        )
        self._operations[session_id] = operation
        return operation

    def capture_screen(self, session_id: str, request: ScreenCaptureRequest, *, captured_at: str):
        """Explicit bounded screen operation; not called during initialization/tests."""
        session = self.sessions.get(session_id)
        if session is None or session.state != CaptureSessionState.ACTIVE:
            raise RuntimeError("macOS screen session is not active")
        if request.target == "display":
            discovered = self.discover(DeviceType.DISPLAY)
            if discovered.status != AdapterResultStatus.OK or request.display is None or request.display > len(discovered.devices):
                raise RuntimeError("requested display is unavailable")
            target_id = discovered.devices[request.display - 1].device_id
            approved = request.approved_device_ids or (target_id,)
            if target_id not in session.device_ids or target_id not in approved:
                raise RuntimeError("requested display is outside the authorized session scope")
        elif request.target == "all":
            discovered = self.discover(DeviceType.DISPLAY)
            current_ids = tuple(item.device_id for item in discovered.devices) if discovered.status == AdapterResultStatus.OK else ()
            if not current_ids or any(item not in session.device_ids for item in current_ids):
                raise RuntimeError("current display set is outside the authorized session scope")
        elif request.target == "window":
            if not request.approved_device_ids or any(item not in session.device_ids for item in request.approved_device_ids):
                raise RuntimeError("window capture requires an approved display scope")
        service = ScreenCaptureService(self._screen_provider, self.artifact_dir)
        return service.capture(request, captured_at=captured_at, operation_id=session_id)
