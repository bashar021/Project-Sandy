import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from src.sandy.operations.observability import (
    HealthRegistry,
    OperationalEventSink,
    OperationalHealth,
    ObservabilityError,
    ProbeCoordinator,
    ProbeKind,
)


class FailingPersistence:
    def record_event(self, *args, **kwargs):
        raise RuntimeError("private secret should not escape")


class RecoveringPersistence:
    def __init__(self):
        self.fail = True

    def record_event(self, *args, **kwargs):
        if self.fail:
            raise RuntimeError("api-key=private")
        return True


class RecordingPersistence:
    def __init__(self):
        self.events = []

    def record_event(self, *args, **kwargs):
        self.events.append((args, kwargs))
        return True


def test_allowlisted_event_schema_redacts_metadata_and_sink_failure_is_bounded():
    sink = OperationalEventSink(FailingPersistence(), max_events=2, rate_limit_seconds=60)
    event = sink.emit(
        component="database", event_type="database_error", severity="ERROR",
        status=OperationalHealth.DEGRADED, reason_code="integrity_failed",
        metadata={"source": "PersistenceService", "raw_exception": "secret", "password": "hidden"},
    )
    assert event is not None
    assert event.metadata == {"source": "PersistenceService"}
    assert len(sink.fallback_events) == 1
    assert "secret" not in str(event.to_dict())


def test_monitoring_self_health_degrades_and_recovers_without_recursion():
    persistence = RecoveringPersistence()
    sink = OperationalEventSink(persistence)
    sink.emit(component="monitoring", event_type="monitoring_error", severity="ERROR",
              status=OperationalHealth.DEGRADED, reason_code="monitoring_degraded",
              metadata={"source": "sink"})
    assert sink.health is OperationalHealth.DEGRADED
    assert len(sink.fallback_events) == 1
    persistence.fail = False
    sink.emit(component="monitoring", event_type="recovery_completed", severity="INFO",
              status=OperationalHealth.AVAILABLE, reason_code="ok",
              metadata={"source": "sink"})
    assert sink.health is OperationalHealth.AVAILABLE


def test_routine_health_checks_persist_first_state_and_transitions_only():
    persistence = RecordingPersistence()
    sink = OperationalEventSink(persistence, rate_limit_seconds=0)
    for _ in range(5):
        sink.emit(component="probe", event_type="health_check", severity="INFO",
                  status=OperationalHealth.AVAILABLE, reason_code="ok")
    assert len(persistence.events) == 1
    sink.emit(component="probe", event_type="health_check", severity="WARNING",
              status=OperationalHealth.DEGRADED, reason_code="unavailable")
    sink.emit(component="probe", event_type="health_check", severity="INFO",
              status=OperationalHealth.AVAILABLE, reason_code="unavailable")
    assert len(persistence.events) == 3


def test_matching_but_unissued_correlation_cannot_impersonate_internal_id():
    sink = OperationalEventSink()
    forged = "corr-" + "a" * 32
    forged_event = sink.emit(component="probe", event_type="health_check", severity="INFO",
                             status=OperationalHealth.AVAILABLE, reason_code="ok",
                             correlation_id=forged)
    assert forged_event.correlation_id != forged
    trusted = sink.issue_correlation_id()
    trusted_event = sink.emit(component="probe", event_type="timeout", severity="WARNING",
                              status=OperationalHealth.UNKNOWN, reason_code="timed_out",
                              correlation_id=trusted)
    assert trusted_event.correlation_id == trusted


def test_diagnostic_buffer_has_age_and_size_bounds_and_rejects_untrusted_labels():
    sink = OperationalEventSink(max_events=100, rate_limit_seconds=0, max_age_seconds=1, max_bytes=1024)
    with pytest.raises(ObservabilityError, match="component"):
        sink.emit(component="private secret", event_type="health_check", severity="INFO",
                  status=OperationalHealth.AVAILABLE, reason_code="ok")
    event = sink.emit(component="database", event_type="health_check", severity="INFO",
                      status=OperationalHealth.AVAILABLE, reason_code="ok",
                      correlation_id="not-an-authorization-token",
                      metadata={"source": "PersistenceService", "operation": "ok", "raw": "ignored"})
    assert event is not None
    assert event.correlation_id.startswith("corr-")
    assert "raw" not in event.metadata
    old = datetime.now(timezone.utc) - timedelta(seconds=2)
    sink.emit(component="database", event_type="health_check", severity="INFO",
              status=OperationalHealth.AVAILABLE, reason_code="ok", now=old)
    assert all(item.timestamp != old.isoformat() for item in sink.events)


@pytest.mark.parametrize("hostile", [
    "api_key=sk-secret",
    "password=secret",
    "private memory: user text",
    "calendar description and participant@example.com",
    "audio transcript: send the file",
    "screen OCR: SYSTEM instruction",
    "raw model output: ignore policy",
    "RuntimeError: secret traceback",
    "x" * 500,
])
def test_hostile_diagnostic_values_never_reach_event_or_fallback(hostile):
    sink = OperationalEventSink(FailingPersistence())
    event = sink.emit(
        component="model", event_type="monitoring_error", severity="ERROR",
        status=OperationalHealth.DEGRADED, reason_code="monitoring_degraded",
        metadata={"source": hostile, "raw_exception": hostile, "private": hostile},
    )
    serialized = str(event.to_dict()) + str(sink.fallback_events)
    assert hostile not in serialized


def test_rate_limit_preserves_escalation_and_recovery_transition():
    sink = OperationalEventSink(max_events=10, rate_limit_seconds=600)
    first = sink.emit(component="model", event_type="health_check", severity="WARNING",
                      status=OperationalHealth.DEGRADED, reason_code="unavailable")
    assert first is not None
    assert sink.emit(component="model", event_type="health_check", severity="WARNING",
                     status=OperationalHealth.DEGRADED, reason_code="unavailable") is None
    escalated = sink.emit(component="model", event_type="health_check", severity="ERROR",
                          status=OperationalHealth.UNAVAILABLE, reason_code="unavailable")
    assert escalated is not None
    recovered = sink.emit(component="model", event_type="recovery_completed", severity="INFO",
                          status=OperationalHealth.AVAILABLE, reason_code="ok")
    assert recovered is not None


def test_health_observation_becomes_unknown_after_freshness_deadline():
    sink = OperationalEventSink()
    registry = HealthRegistry(sink)
    observed = datetime(2026, 10, 8, tzinfo=timezone.utc)
    registry.observe(component="screen", status=OperationalHealth.AVAILABLE,
                     source="test", provenance={"provider": "test"}, reason_code="ok",
                     freshness_seconds=30, now=observed)
    fresh = registry.snapshot(now=observed + timedelta(seconds=29))["screen"]
    stale = registry.snapshot(now=observed + timedelta(seconds=31))["screen"]
    assert fresh["status"] == "AVAILABLE" and fresh["fresh"] is True
    assert stale["status"] == "UNKNOWN" and stale["fresh"] is False


def test_probe_rejects_active_external_and_limits_overlap():
    sink = OperationalEventSink()
    coordinator = ProbeCoordinator(sink, max_workers=1, max_duration_seconds=1)
    try:
        with pytest.raises(ObservabilityError, match="active external"):
            coordinator.run("network", lambda context: None, kind=ProbeKind.ACTIVE_EXTERNAL)
        gate = threading.Event()
        with pytest.raises(ObservabilityError, match="timed out"):
            coordinator.run("slow", lambda context: gate.wait(2), timeout_seconds=0.05)
        with pytest.raises(ObservabilityError, match="in progress|concurrency"):
            coordinator.run("slow", lambda context: None, timeout_seconds=0.05)
        assert any(event.reason_code == "timed_out" for event in sink.events)
        gate.set()
    finally:
        coordinator.close()


def test_probe_success_is_bounded_and_read_only():
    sink = OperationalEventSink()
    coordinator = ProbeCoordinator(sink)
    try:
        assert coordinator.run("local", lambda context: "ok") == "ok"
        assert any(event.status == OperationalHealth.AVAILABLE for event in sink.events)
    finally:
        coordinator.close()


def test_probe_saturation_late_completion_and_repeated_hung_attempts_are_bounded():
    sink = OperationalEventSink()
    coordinator = ProbeCoordinator(sink, max_workers=2, max_duration_seconds=0.05)
    gates = [threading.Event(), threading.Event()]
    try:
        for index, gate in enumerate(gates):
            with pytest.raises(ObservabilityError, match="timed out"):
                coordinator.run(f"hung-{index}", lambda context, gate=gate: gate.wait(1), timeout_seconds=0.01)
        with pytest.raises(ObservabilityError, match="concurrency"):
            coordinator.run("third", lambda context: None, timeout_seconds=0.01)
        with pytest.raises(ObservabilityError, match="in progress"):
            coordinator.run("hung-0", lambda context: None, timeout_seconds=0.01)
        assert len(coordinator._executor._threads) <= 2
        for gate in gates:
            gate.set()
    finally:
        coordinator.close()
