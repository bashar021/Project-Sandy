"""Phase 4 Slice 5 macOS adapter tests without sensitive acquisition."""

from __future__ import annotations

import subprocess

from src.sandy.cognition.context.devices import AdapterResultStatus, DeviceType, OSAuthorizationState
from src.sandy.providers.platforms.macos import MacOSPlatformAdapter
from src.sandy.providers.platforms.macos_helper import HelperResponse


def test_non_macos_host_fails_closed(monkeypatch):
    monkeypatch.setattr(MacOSPlatformAdapter, "_supported", staticmethod(lambda: False))
    adapter = MacOSPlatformAdapter()
    assert adapter.discover(DeviceType.DISPLAY).status == AdapterResultStatus.UNSUPPORTED
    assert adapter.os_authorization("screen.capture", ()).value == "unavailable"


def test_audio_discovery_uses_sanitized_opaque_ids(tmp_path):
    payload = '{"SPAudioDataType": [{"_name": "USB Microphone", "coreaudio_device_uid": "uid-123"}]}'

    def runner(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 0, stdout=payload, stderr="")

    adapter = MacOSPlatformAdapter(artifact_dir=tmp_path, command_runner=runner)
    result = adapter._discover_audio_inputs()
    assert result.status == AdapterResultStatus.OK
    assert result.devices[0].device_id.startswith("microphone-")
    assert "uid-123" not in result.devices[0].device_id
    assert result.devices[0].display_name == "USB Microphone"


def test_audio_discovery_failure_is_typed(tmp_path):
    def runner(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 1, stdout="", stderr="permission denied")

    adapter = MacOSPlatformAdapter(artifact_dir=tmp_path, command_runner=runner)
    assert adapter._discover_audio_inputs().status == AdapterResultStatus.UNAVAILABLE


def test_adapter_has_no_core_platform_dependency():
    import src.sandy.cognition.context.devices as core_devices
    source = open(core_devices.__file__, encoding="utf-8").read()
    assert "Quartz" not in source
    assert "AVFoundation" not in source
    assert "CoreLocation" not in source


class _Helper:
    def __init__(self, status="denied"):
        self.status = status
        self.calls = []

    def request(self, operation, **kwargs):
        self.calls.append((operation, kwargs))
        if operation == "discover":
            return HelperResponse("id", "ok", {"devices": [{"device_id": "native-mic", "name": "Mic", "capabilities": ["audio.capture"]}]})
        return HelperResponse("id", self.status, {"permission_state": self.status})


def test_helper_discovery_and_permission_are_adapter_bound(monkeypatch):
    monkeypatch.setattr(MacOSPlatformAdapter, "_supported", staticmethod(lambda: True))
    helper = _Helper(status="denied")
    adapter = MacOSPlatformAdapter(helper=helper)
    discovered = adapter.discover(DeviceType.MICROPHONE)
    assert discovered.status == AdapterResultStatus.OK
    assert discovered.devices[0].device_id == "native-mic"
    assert adapter.os_authorization("audio.capture", ("native-mic",)) == OSAuthorizationState.DENIED
    assert [call[0] for call in helper.calls] == ["discover", "permission_status"]
