"""Slice 6 Windows adapter tests run without Windows hardware or acquisition."""

from __future__ import annotations

import json
import io
import subprocess
from datetime import datetime, timezone

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    DeviceChangeEvent,
    DeviceDescriptor,
    DeviceEventType,
    DeviceSelectionPolicy,
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PermissionDecision,
)
from src.sandy.providers.platforms.windows import WindowsPlatformAdapter
from src.sandy.providers.platforms.windows_helper import WindowsHelperClient, WindowsHelperError


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class _Bridge:
    def __init__(self, *, permission=OSAuthorizationState.GRANTED, start_status="ok", stop_status="ok"):
        self.permission = permission
        self.start_status = start_status
        self.stop_status = stop_status
        self.devices = (DeviceDescriptor("display-1", DeviceType.DISPLAY, "windows-platform", ("screen.capture",)),)
        self.started = []
        self.stopped = []

    def discover(self, device_type):
        if device_type != DeviceType.DISPLAY:
            return AdapterResult(AdapterResultStatus.UNAVAILABLE, "not configured in test", inventory_revision=1)
        return AdapterResult(AdapterResultStatus.OK, "display inventory", self.devices, inventory_revision=1)

    def permission_status(self, capability, device_ids):
        return self.permission

    def start(self, capability, authorization_reference, device_ids, duration_seconds, target=None):
        self.started.append((capability, authorization_reference, device_ids, duration_seconds, target))
        return type("Response", (), {"status": self.start_status, "payload": {"reason": "native start failed"}})()

    def stop(self, capability, authorization_reference, device_ids):
        self.stopped.append((capability, authorization_reference, device_ids))
        return type("Response", (), {"status": self.stop_status, "payload": {}})()

    def health(self):
        return AdapterResult(AdapterResultStatus.OK, "bridge healthy")


def _decision():
    return EffectivePermissionDecision(
        decision=PermissionDecision.ALLOW,
        principal_id="user-primary",
        capability="screen.capture",
        purpose="explicit acceptance test",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED,
        security_authorized=True,
        policy_version="phase4-test",
        reason="allowed",
        expires_at="2026-01-01T00:00:30+00:00",
    )


def test_non_windows_host_fails_closed_without_native_imports(monkeypatch):
    monkeypatch.setattr(WindowsPlatformAdapter, "_supported", staticmethod(lambda: False))
    adapter = WindowsPlatformAdapter()
    assert adapter.discover(DeviceType.DISPLAY).status == AdapterResultStatus.UNSUPPORTED
    assert adapter.health().status == AdapterResultStatus.UNSUPPORTED
    assert adapter.os_authorization("screen.capture", ()) == OSAuthorizationState.UNAVAILABLE


def test_exact_selection_authorization_and_bounded_session(monkeypatch):
    monkeypatch.setattr(WindowsPlatformAdapter, "_supported", staticmethod(lambda: True))
    bridge = _Bridge()
    adapter = WindowsPlatformAdapter(native=bridge)
    result = adapter.start_capture(
        _decision(),
        DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)),
        now=NOW,
    )
    assert result.status == AdapterResultStatus.OK
    assert result.session.device_ids == ("display-1",)
    assert result.session.simulated is False
    assert bridge.started[0][2] == ("display-1",)
    assert bridge.started[0][3] == 30


def test_denied_os_and_failed_native_start_never_create_session(monkeypatch):
    monkeypatch.setattr(WindowsPlatformAdapter, "_supported", staticmethod(lambda: True))
    denied = WindowsPlatformAdapter(native=_Bridge(permission=OSAuthorizationState.DENIED))
    assert denied.start_capture(_decision(), DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)), now=NOW).status == AdapterResultStatus.DENIED
    failed = WindowsPlatformAdapter(native=_Bridge(start_status="failed"))
    assert failed.start_capture(_decision(), DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)), now=NOW).status == AdapterResultStatus.FAILED
    assert not failed.sessions


def test_stop_failure_is_reported_as_unconfirmed(monkeypatch):
    monkeypatch.setattr(WindowsPlatformAdapter, "_supported", staticmethod(lambda: True))
    adapter = WindowsPlatformAdapter(native=_Bridge(stop_status="failed"))
    started = adapter.start_capture(_decision(), DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)), now=NOW)
    stopped = adapter.stop_capture(started.session.session_id)
    assert stopped.status == AdapterResultStatus.FAILED
    assert stopped.session.state.value == "termination_unconfirmed"


def test_disconnect_interrupts_exact_session_without_fallback(monkeypatch):
    monkeypatch.setattr(WindowsPlatformAdapter, "_supported", staticmethod(lambda: True))
    adapter = WindowsPlatformAdapter(native=_Bridge())
    started = adapter.start_capture(_decision(), DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)), now=NOW)
    event = DeviceChangeEvent(
        DeviceEventType.DISCONNECTED,
        adapter.native.devices[0],
        2,
        "display removed",
    )
    adapter.notify_device_event(event)
    assert adapter.sessions[started.session.session_id].state.value == "interrupted"
    assert adapter.sessions[started.session.session_id].device_ids == ("display-1",)


def test_helper_client_validates_correlated_typed_response(monkeypatch):
    def runner(command, **kwargs):
        request = json.loads(kwargs["input"])
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({
            "version": request["version"], "request_id": request["request_id"], "status": "ok",
        }) + "\n", stderr="")

    monkeypatch.setattr(subprocess, "run", runner)
    response = WindowsHelperClient("native-helper.exe").request("health", capability="platform.health")
    assert response.status == "ok"


def test_helper_requires_session_authorization_for_native_operations():
    client = WindowsHelperClient("native-helper.exe")
    try:
        client.request("start", capability="screen.capture")
    except WindowsHelperError as exc:
        assert "authorization" in str(exc)
    else:
        raise AssertionError("start without authorization must fail closed")


def test_helper_start_operation_retains_process_and_cancels_without_sensitive_capture(monkeypatch):
    class TrackingStream(io.StringIO):
        def close(self):
            self.closed_by_client = True

    class FakeProcess:
        def __init__(self):
            self.stdin = TrackingStream()
            self.stdin.closed_by_client = False
            self.stdout = io.StringIO()
            self.stderr = io.StringIO()
            self.returncode = 0
            self.terminated = False

        def poll(self):
            return self.returncode

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            return self.returncode

        def kill(self):
            self.terminated = True

    process = FakeProcess()
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: process)
    operation = WindowsHelperClient("native-helper.exe").start_operation(
        capability="screen.capture",
        authorization_reference="session-auth",
        device_ids=("display-1",),
        duration_seconds=5,
        target={"device_id": "display-1"},
    )
    request = json.loads(process.stdin.getvalue())
    assert request["operation"] == "start"
    assert request["device_ids"] == ["display-1"]
    assert request["target"] == {"device_id": "display-1"}
    assert operation.cancel() is True
    assert process.terminated is False  # already exited; no unsafe kill is attempted


def test_helper_operation_rejects_correlated_protocol_failure(monkeypatch):
    class FakeProcess:
        returncode = 0
        stdin = io.StringIO()
        stderr = io.StringIO()

        def __init__(self):
            self.stdout = io.StringIO(json.dumps({"version": 1, "request_id": "other", "status": "ok"}) + "\n")

        def poll(self):
            return self.returncode

    process = FakeProcess()
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: process)
    operation = WindowsHelperClient("native-helper.exe").start_operation(
        capability="location.observe",
        authorization_reference="session-auth",
        device_ids=("windows-location-provider",),
        duration_seconds=10,
    )
    try:
        operation.poll()
    except WindowsHelperError as exc:
        assert "did not match" in str(exc)
    else:
        raise AssertionError("mismatched helper response must fail closed")


def test_core_contract_does_not_import_windows_apis():
    import src.sandy.cognition.context.devices as devices
    source = open(devices.__file__, encoding="utf-8").read()
    assert "win32api" not in source
    assert "winsdk" not in source
    assert "Windows.Graphics.Capture" not in source

