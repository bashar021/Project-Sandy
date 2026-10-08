"""Phase 4 Slice 4 — bounded simulated acquisition lifecycle."""

from __future__ import annotations

from datetime import datetime, timezone

from src.sandy.cognition.context.acquisition import (
    AcquisitionMode,
    AcquisitionRequest,
    SensorAcquisitionService,
)
from src.sandy.cognition.context.device_manager import DeviceInventoryService
from src.sandy.cognition.context.devices import (
    AdapterResultStatus,
    DeviceSelectionPolicy,
    DeviceType,
    OSAuthorizationState,
    PermissionDecision,
    SensorObservation,
)
from src.sandy.cognition.context.observations import ContextObservationService
from src.sandy.cognition.context.permission_settings import PermissionConfig, PermissionPolicyService
from src.sandy.providers.platforms.fake import FakePlatformAdapter, FakePlatformClock


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _service(state, security_service):
    adapter = FakePlatformAdapter(clock=FakePlatformClock(NOW))
    adapter.add_device("mic", DeviceType.MICROPHONE, capabilities=("audio.capture",))
    adapter.set_permission("mic", OSAuthorizationState.GRANTED)
    config = PermissionConfig.from_mapping({"version": "phase4-permission-config.v1", "policies": {
        "audio.capture": {"decision": "allow", "deployment_ceiling": "allow", "duration_seconds": 30},
        "location.observe": {"decision": "allow", "deployment_ceiling": "allow", "duration_seconds": 30},
    }})
    policy = PermissionPolicyService(state, security_service, config)
    observations = ContextObservationService(state)
    observations.initialize()
    return adapter, SensorAcquisitionService(
        adapter, DeviceInventoryService(adapter), policy, security_service, observations
    )


def _request(mode=AcquisitionMode.AUDIO_SAMPLE, capability="audio.capture"):
    return AcquisitionRequest(
        principal_id="user-primary", conversation_id="conversation-1", capability=capability,
        purpose="explicit acceptance test", device_type=DeviceType.MICROPHONE,
        selection=DeviceSelectionPolicy(DeviceType.MICROPHONE, requested_device_ids=("mic",)),
        mode=mode, max_duration_seconds=10, context_scope="user-primary",
        requested_at=NOW,
    )


def test_authorized_bounded_capture_and_current_situation_ingestion(state, security_service):
    adapter, service = _service(state, security_service)
    started = service.start(_request(), now=NOW)
    assert started.status == AdapterResultStatus.OK
    emitted = adapter.emit_observation(started.session.session_id, {"transcript": "hello"}, observed_at=NOW)
    accepted = service.ingest(started.session.session_id, emitted.observation, now=NOW)
    assert accepted.status == AdapterResultStatus.OK
    situation = service.observations.current_situation("user-primary", now=NOW.isoformat())
    assert situation.claims[0].value == {"transcript": "hello"}
    assert situation.claims[0].supporting_observation_ids


def test_ask_without_approval_and_denied_security_do_not_start(state, security_service):
    adapter, service = _service(state, security_service)
    service.policy.config = PermissionConfig.from_mapping({"version": "phase4-permission-config.v1", "policies": {
        "audio.capture": {"decision": "ask", "deployment_ceiling": "allow"}
    }})
    assert service.start(_request(), now=NOW).status == AdapterResultStatus.DENIED
    request = _request()
    request = AcquisitionRequest(**{**request.__dict__, "principal_id": "unknown-principal"})
    assert service.start(request, now=NOW).status == AdapterResultStatus.DENIED
    assert not adapter.sessions


def test_duration_is_bounded_and_expiry_is_terminal(state, security_service):
    adapter, service = _service(state, security_service)
    request = AcquisitionRequest(**{**_request().__dict__, "max_duration_seconds": 31})
    assert service.start(request, now=NOW).status == AdapterResultStatus.INVALID
    started = service.start(_request(), now=NOW)
    adapter.clock.advance(31)
    status = service.status(started.session.session_id)
    assert status.session.state.value == "expired"


def test_cancellation_and_unconfirmed_stop_are_truthful(state, security_service):
    adapter, service = _service(state, security_service)
    started = service.start(_request(), now=NOW)
    cancelled = service.cancel(started.session.session_id)
    assert cancelled.session.state.value == "cancelled"
    second = service.start(_request(), now=NOW)
    adapter.stop_failure_sessions.add(second.session.session_id)
    unresolved = service.stop(second.session.session_id, reason="timeout")
    assert unresolved.session.state.value == "termination_unconfirmed"


def test_wrong_device_stale_duplicate_and_late_observations_are_rejected(state, security_service):
    adapter, service = _service(state, security_service)
    started = service.start(_request(), now=NOW)
    wrong = SensorObservation("wrong", "audio.capture", "fake-platform", "other", NOW.isoformat(), value="x", simulated=True, provenance={"mode": "simulated"})
    assert service.ingest(started.session.session_id, wrong, now=NOW).status == AdapterResultStatus.INVALID
    emitted = adapter.emit_observation(started.session.session_id, "ok", observed_at=NOW)
    assert service.ingest(started.session.session_id, emitted.observation, now=NOW).status == AdapterResultStatus.OK
    assert service.ingest(started.session.session_id, emitted.observation, now=NOW).status == AdapterResultStatus.INVALID
    service.cancel(started.session.session_id)
    assert service.ingest(started.session.session_id, emitted.observation, now=NOW).status == AdapterResultStatus.DENIED


def test_policy_revocation_terminates_matching_session(state, security_service):
    adapter, service = _service(state, security_service)
    started = service.start(_request(), now=NOW)
    service.policy.set_override("system-primary", "user-primary", "audio.capture", PermissionDecision.DENY)
    assert service.status(started.session.session_id).session.state.value == "stopped"


def test_device_disconnect_terminates_session_without_substitution(state, security_service):
    adapter, service = _service(state, security_service)
    started = service.start(_request(), now=NOW)
    adapter.set_available("mic", False)
    status = service.status(started.session.session_id)
    assert status.session.state.value == "interrupted"
    assert status.session.device_ids == ("mic",)
