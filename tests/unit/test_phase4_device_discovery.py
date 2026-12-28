"""Phase 4 Slice 3 — simulated discovery, selection, and hot-plug tests."""

from __future__ import annotations

from datetime import datetime, timezone

from src.sandy.cognition.context.devices import (
    AdapterResultStatus,
    DeviceEventType,
    DeviceHealth,
    DeviceSelectionPolicy,
    DeviceType,
    OSAuthorizationState,
    PermissionDecision,
    PermissionPolicy,
    effective_permission,
)
from src.sandy.cognition.context.device_manager import DeviceInventoryService, DevicePreferenceStore
from src.sandy.providers.platforms.fake import FakePlatformAdapter


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _decision(adapter, capability: str, device_ids: tuple[str, ...]):
    return effective_permission(
        PermissionPolicy(capability=capability, deployment_ceiling=PermissionDecision.ALLOW),
        principal_id="user-primary", requested_scope="test", device_ids=device_ids,
        os_authorization=adapter.os_authorization(capability, device_ids),
        security_authorized=True, settings_decision=PermissionDecision.ALLOW, now=NOW,
    )


def test_inventory_revision_and_preferred_selection_are_deterministic():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic-usb", DeviceType.MICROPHONE, transport_type="usb")
    adapter.add_device("mic-bt", DeviceType.MICROPHONE, transport_type="bluetooth")
    inventory = DeviceInventoryService(adapter)
    snapshot = inventory.snapshot(DeviceType.MICROPHONE)
    assert snapshot.inventory_revision == 2
    result = inventory.select(DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="mic-bt"))
    assert result.status == AdapterResultStatus.OK
    assert [item.device_id for item in result.devices] == ["mic-bt"]


def test_missing_preferred_or_no_default_requires_selection():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic", DeviceType.MICROPHONE)
    inventory = DeviceInventoryService(adapter)
    missing = inventory.select(DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="old-mic"))
    assert missing.status == AdapterResultStatus.ASK_REQUIRED
    explicit = inventory.select(DeviceSelectionPolicy(DeviceType.MICROPHONE, allow_single_default=False))
    assert explicit.status == AdapterResultStatus.ASK_REQUIRED


def test_stale_inventory_is_rejected_without_binding_a_new_device():
    adapter = FakePlatformAdapter()
    adapter.add_device("display-1", DeviceType.DISPLAY)
    revision = adapter.inventory_revision
    adapter.add_device("display-2", DeviceType.DISPLAY)
    result = __import__("src.sandy.cognition.context.devices", fromlist=["select_devices"]).select_devices(
        tuple(adapter.devices.values()),
        DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-1",), expected_inventory_revision=revision),
        inventory_revision=adapter.inventory_revision,
    )
    assert result.status == AdapterResultStatus.STALE_INVENTORY


def test_multiple_displays_preserve_exact_selected_set():
    adapter = FakePlatformAdapter()
    adapter.add_device("display-1", DeviceType.DISPLAY)
    adapter.add_device("display-2", DeviceType.DISPLAY)
    result = DeviceInventoryService(adapter).select(
        DeviceSelectionPolicy(DeviceType.DISPLAY, requested_device_ids=("display-2",), allow_multiple=True)
    )
    assert [item.device_id for item in result.devices] == ["display-2"]


def test_disconnect_reconnect_does_not_restart_session_or_fallback():
    adapter = FakePlatformAdapter()
    adapter.add_device("mic-bt", DeviceType.MICROPHONE)
    adapter.add_device("mic-usb", DeviceType.MICROPHONE)
    adapter.set_permission("mic-bt", OSAuthorizationState.GRANTED)
    started = adapter.start_capture(
        _decision(adapter, "audio.capture", ("mic-bt",)),
        DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id="mic-bt"),
        now=NOW,
    )
    adapter.set_available("mic-bt", False)
    interrupted = adapter.poll_session(started.session.session_id).session
    assert interrupted.state.value == "interrupted"
    adapter.set_available("mic-bt", True)
    assert adapter.poll_session(started.session.session_id).session.state.value == "interrupted"
    assert interrupted.device_ids == ("mic-bt",)


def test_health_and_capability_changes_invalidate_or_require_revalidation():
    adapter = FakePlatformAdapter()
    adapter.add_device("camera", DeviceType.CAMERA)
    adapter.set_permission("camera", OSAuthorizationState.GRANTED)
    started = adapter.start_capture(
        _decision(adapter, "camera.capture", ("camera",)),
        DeviceSelectionPolicy(DeviceType.CAMERA, requested_device_ids=("camera",)), now=NOW,
    )
    adapter.set_health("camera", DeviceHealth.UNHEALTHY)
    assert adapter.poll_session(started.session.session_id).session.state.value == "interrupted"
    assert DeviceInventoryService(adapter).select(
        DeviceSelectionPolicy(DeviceType.CAMERA, preferred_device_id="camera")
    ).status == AdapterResultStatus.DEVICE_UNHEALTHY


def test_inventory_events_are_typed_and_ordered():
    adapter = FakePlatformAdapter()
    events = []
    adapter.subscribe_inventory_events(events.append)
    adapter.add_device("usb", DeviceType.MICROPHONE)
    adapter.set_available("usb", False)
    adapter.set_available("usb", True)
    assert [event.event_type for event in events] == [
        DeviceEventType.CONNECTED, DeviceEventType.DISCONNECTED, DeviceEventType.AVAILABLE
    ]
    assert [event.inventory_revision for event in events] == sorted(event.inventory_revision for event in events)


def test_preferred_device_settings_use_existing_security_and_persist(state, security_service):
    store = DevicePreferenceStore(state, security_service)
    saved = store.set("system-primary", DeviceType.MICROPHONE, ("mic-usb",))
    assert saved.revision == 1
    restarted = DevicePreferenceStore(state, security_service)
    assert restarted.get(DeviceType.MICROPHONE).device_ids == ("mic-usb",)
