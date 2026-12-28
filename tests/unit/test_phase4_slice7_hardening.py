"""Slice 7 hardening tests for trust, expiry, payload, and IPC boundaries."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone

from src.sandy.cognition.context.acquisition import AcquisitionMode, AcquisitionRequest, SensorAcquisitionService
from src.sandy.cognition.context.device_manager import DeviceInventoryService
from src.sandy.cognition.context.devices import (
    AdapterResultStatus,
    DeviceSelectionPolicy,
    DeviceType,
    OSAuthorizationState,
    SensorObservation,
)
from src.sandy.cognition.context.observations import ContextObservationService
from src.sandy.cognition.context.permission_settings import PermissionConfig, PermissionPolicyService
from src.sandy.providers.platforms.fake import FakePlatformAdapter, FakePlatformClock
from src.sandy.providers.platforms.windows_helper import WindowsHelperClient, WindowsHelperError


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _service(state, security_service):
    clock = FakePlatformClock(NOW)
    adapter = FakePlatformAdapter(clock=clock)
    adapter.add_device("mic", DeviceType.MICROPHONE, capabilities=("audio.capture",))
    adapter.set_permission("mic", OSAuthorizationState.GRANTED)
    config = PermissionConfig.from_mapping({"version": "phase4-permission-config.v1", "policies": {
        "audio.capture": {"decision": "allow", "deployment_ceiling": "allow", "duration_seconds": 30},
    }})
    policy = PermissionPolicyService(state, security_service, config)
    observations = ContextObservationService(state)
    observations.initialize()
    service = SensorAcquisitionService(adapter, DeviceInventoryService(adapter), policy, security_service, observations)
    request = AcquisitionRequest(
        principal_id="user-primary", conversation_id="c1", capability="audio.capture",
        purpose="hardening", device_type=DeviceType.MICROPHONE,
        selection=DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("mic",)),
        mode=AcquisitionMode.AUDIO_SAMPLE, max_duration_seconds=10,
        context_scope="user-primary", requested_at=NOW,
    )
    return adapter, service, request, clock


def test_expired_session_rejects_late_callback_before_payload_ingestion(state, security_service):
    adapter, service, request, clock = _service(state, security_service)
    started = service.start(request, now=NOW)
    clock.advance(31)
    observation = SensorObservation(
        "late", "audio.capture", "fake-platform", "mic", NOW.isoformat(),
        value="late", provenance={"mode": "simulated", "session_id": started.session.session_id}, simulated=True,
    )
    result = service.ingest(started.session.session_id, observation, now=NOW + timedelta(seconds=31))
    assert result.status == AdapterResultStatus.DENIED
    assert "not active" in result.reason


def test_provenance_must_be_bound_to_the_session(state, security_service):
    adapter, service, request, _ = _service(state, security_service)
    started = service.start(request, now=NOW)
    observation = SensorObservation(
        "unbound", "audio.capture", "fake-platform", "mic", NOW.isoformat(),
        value="unbound", provenance={"mode": "simulated", "session_id": "other-session"}, simulated=True,
    )
    result = service.ingest(started.session.session_id, observation, now=NOW)
    assert result.status == AdapterResultStatus.INVALID
    assert "provenance" in result.reason


def test_oversized_sensor_payload_is_rejected_before_context_persistence(state, security_service):
    adapter, service, request, _ = _service(state, security_service)
    started = service.start(request, now=NOW)
    observation = SensorObservation(
        "large", "audio.capture", "fake-platform", "mic", NOW.isoformat(),
        value="x" * (service.max_observation_payload_bytes + 1),
        provenance={"mode": "simulated", "session_id": started.session.session_id}, simulated=True,
    )
    result = service.ingest(started.session.session_id, observation, now=NOW)
    assert result.status == AdapterResultStatus.INVALID
    assert "bounded limit" in result.reason


def test_windows_helper_rejects_oversized_response(monkeypatch):
    def runner(command, **kwargs):
        request = json.loads(kwargs["input"])
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({
            "version": request["version"], "request_id": request["request_id"],
            "status": "ok", "payload": "x" * (WindowsHelperClient.max_response_bytes + 1),
        }), stderr="")

    monkeypatch.setattr(subprocess, "run", runner)
    try:
        WindowsHelperClient("native-helper.exe").request("health", capability="platform.health")
    except WindowsHelperError as exc:
        assert "bounded size" in str(exc)
    else:
        raise AssertionError("oversized helper output must fail closed")
