from __future__ import annotations

from datetime import datetime, timezone

import pytest

from src.sandy.cognition.context import devices
from src.sandy.cognition.context.devices import (
    AdapterResultStatus,
    CaptureSessionState,
    DeviceAvailability,
    DeviceError,
    DeviceSelectionPolicy,
    DeviceType,
    OSAuthorizationState,
    PermissionDecision,
    PermissionPolicy,
    SensorObservation,
    effective_permission,
    select_devices,
)
from src.sandy.providers.platforms.fake import FakePlatformAdapter, FakePlatformClock


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _allow(adapter: FakePlatformAdapter, *, capability: str, device_id: str, principal: str = "user-primary"):
    policy = PermissionPolicy(capability=capability, purpose="Phase 4 test", requested_scope="test", deployment_ceiling=PermissionDecision.ALLOW)
    return effective_permission(
        policy,
        principal_id=principal,
        requested_scope="test",
        device_ids=(device_id,),
        os_authorization=adapter.os_authorization(capability, (device_id,)),
        security_authorized=True,
        settings_decision=PermissionDecision.ALLOW,
        now=NOW,
    )


def test_no_devices_returns_typed_unavailable():
    adapter = FakePlatformAdapter()
    assert adapter.discover(DeviceType.MICROPHONE).status == AdapterResultStatus.UNAVAILABLE


def test_one_device_is_discoverable_and_selectable():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic-built-in", DeviceType.MICROPHONE)
    result = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.MICROPHONE))
    assert result.status == AdapterResultStatus.OK
    assert result.devices[0].device_id == "mic-built-in"


def test_preferred_microphone_wins_and_missing_preferred_requires_ask():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic-usb", DeviceType.MICROPHONE)
    adapter.add_device("mic-bt", DeviceType.MICROPHONE)
    preferred = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="mic-bt"))
    assert preferred.devices[0].device_id == "mic-bt"
    missing = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="mic-missing"))
    assert missing.status == AdapterResultStatus.ASK_REQUIRED


def test_bluetooth_disconnect_interrupts_session_without_fallback():
    clock = FakePlatformClock(NOW)
    adapter = FakePlatformAdapter(clock=clock)
    adapter.add_device("mic-bt", DeviceType.MICROPHONE)
    adapter.add_device("mic-usb", DeviceType.MICROPHONE)
    adapter.set_permission("mic-bt", OSAuthorizationState.GRANTED)
    decision = _allow(adapter, capability="audio.capture", device_id="mic-bt")
    started = adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="mic-bt"), now=NOW)
    assert started.session is not None
    adapter.set_available("mic-bt", False)
    state = adapter.poll_session(started.session.session_id)
    assert state.session.state == CaptureSessionState.INTERRUPTED
    assert state.session.device_ids == ("mic-bt",)


def test_multiple_displays_require_explicit_selection_or_allow_display_set():
    adapter = FakePlatformAdapter()
    adapter.add_device("display-1", DeviceType.DISPLAY)
    adapter.add_device("display-2", DeviceType.DISPLAY)
    ask = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.DISPLAY))
    assert ask.status == AdapterResultStatus.ASK_REQUIRED
    selected = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1", "display-2"), allow_multiple=True))
    assert selected.status == AdapterResultStatus.OK
    assert len(selected.devices) == 2


def test_selected_display_disconnects_safely():
    adapter = FakePlatformAdapter(clock=FakePlatformClock(NOW))
    adapter.add_device("display-1", DeviceType.DISPLAY)
    adapter.set_permission("display-1", OSAuthorizationState.GRANTED)
    decision = _allow(adapter, capability="screen.capture", device_id="display-1")
    started = adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",)), now=NOW)
    adapter.set_available("display-1", False)
    assert adapter.poll_session(started.session.session_id).session.state == CaptureSessionState.INTERRUPTED


@pytest.mark.parametrize("permission", [OSAuthorizationState.DENIED, OSAuthorizationState.RESTRICTED, OSAuthorizationState.UNDETERMINED])
def test_os_permission_states_block_acquisition(permission):
    adapter = FakePlatformAdapter(clock=FakePlatformClock(NOW))
    adapter.add_device("mic", DeviceType.MICROPHONE)
    adapter.set_permission("mic", permission)
    policy = PermissionPolicy(capability="audio.capture", deployment_ceiling=PermissionDecision.ALLOW)
    decision = effective_permission(policy, principal_id="user-primary", requested_scope="test", device_ids=("mic",), os_authorization=permission, security_authorized=True, settings_decision=PermissionDecision.ALLOW, now=NOW)
    assert decision.decision == PermissionDecision.DENY
    assert adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("mic",))).status == AdapterResultStatus.DENIED


def test_sandy_authorization_denied_blocks_even_when_os_is_granted():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic", DeviceType.MICROPHONE)
    adapter.set_permission("mic", OSAuthorizationState.GRANTED)
    policy = PermissionPolicy(capability="audio.capture", deployment_ceiling=PermissionDecision.ALLOW)
    decision = effective_permission(policy, principal_id="user-primary", requested_scope="test", device_ids=("mic",), os_authorization=OSAuthorizationState.GRANTED, security_authorized=False, settings_decision=PermissionDecision.ALLOW, now=NOW)
    assert decision.decision == PermissionDecision.DENY


def test_unsupported_capability_returns_typed_result():
    adapter = FakePlatformAdapter()
    adapter.unsupported_capabilities.add("camera.capture")
    assert adapter.discover(DeviceType.CAMERA).status == AdapterResultStatus.UNSUPPORTED


def test_session_expiry_and_cancellation():
    clock = FakePlatformClock(NOW)
    adapter = FakePlatformAdapter(clock=clock)
    adapter.add_device("mic", DeviceType.MICROPHONE)
    adapter.set_permission("mic", OSAuthorizationState.GRANTED)
    decision = _allow(adapter, capability="audio.capture", device_id="mic")
    started = adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("mic",)), now=NOW)
    clock.advance(301)
    assert adapter.poll_session(started.session.session_id).session.state == CaptureSessionState.EXPIRED
    second = adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("mic",)), now=clock())
    stopped = adapter.stop_capture(second.session.session_id, reason="user_cancelled")
    assert stopped.session.state == CaptureSessionState.STOPPED
    assert stopped.session.termination_reason == "user_cancelled"


def test_fake_observation_is_explicitly_simulated_untrusted_and_expires():
    clock = FakePlatformClock(NOW)
    adapter = FakePlatformAdapter(clock=clock)
    adapter.add_device("location", DeviceType.LOCATION_PROVIDER)
    adapter.set_permission("location", OSAuthorizationState.GRANTED)
    decision = _allow(adapter, capability="location.observe", device_id="location")
    started = adapter.start_capture(decision, DeviceSelectionPolicy(DeviceType.LOCATION_PROVIDER, requested_device_ids=("location",)), now=NOW)
    observation = adapter.emit_observation(started.session.session_id, {"latitude": 1.0}, expires_at=NOW.replace(second=1)).observation
    assert observation.simulated is True
    assert observation.trust == "untrusted"
    assert observation.provenance["mode"] == "simulated"
    assert observation.is_fresh(NOW) is True
    assert observation.is_fresh(NOW.replace(second=2)) is False


def test_invalid_identifier_never_substitutes():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic", DeviceType.MICROPHONE)
    result = select_devices(tuple(adapter.devices.values()), DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("missing",)))
    assert result.status == AdapterResultStatus.ASK_REQUIRED


def test_device_change_listener_receives_hot_plug_events():
    adapter = FakePlatformAdapter()
    events = []
    adapter.subscribe_device_changes(events.append)
    adapter.add_device("usb-mic", DeviceType.MICROPHONE)
    assert events[0].device_id == "usb-mic"
    adapter.set_available("usb-mic", False)
    assert events[-1].availability == DeviceAvailability.DISCONNECTED


def test_core_contract_module_has_no_platform_specific_imports():
    source = open(devices.__file__, encoding="utf-8").read()
    assert "import subprocess" not in source
    assert "import platform" not in source
    assert "import objc" not in source


def test_permission_policy_cannot_allow_above_deployment_ceiling():
    policy = PermissionPolicy(capability="camera.capture", deployment_ceiling=PermissionDecision.ASK)
    decision = effective_permission(policy, principal_id="user-primary", requested_scope="test", device_ids=("camera",), os_authorization=OSAuthorizationState.GRANTED, security_authorized=True, settings_decision=PermissionDecision.ALLOW, now=NOW)
    assert decision.decision == PermissionDecision.ASK


def test_sensor_observation_rejects_trusted_claims_and_unmarked_simulation():
    with pytest.raises(DeviceError, match="untrusted"):
        SensorObservation("obs", "camera.capture", "provider", "camera", NOW.isoformat(), value="x", trust="trusted")
    with pytest.raises(DeviceError, match="simulated provenance"):
        SensorObservation("obs", "camera.capture", "provider", "camera", NOW.isoformat(), value="x", simulated=True)
