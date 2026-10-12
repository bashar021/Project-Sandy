from src.sandy.cognition.context.advanced_local import (
    AdvancedLocalCapabilityController,
    AdvancedLocalMode,
    BargeInController,
    BargeInState,
    SensorOnboardingStatus,
)


def test_advanced_local_is_denied_without_all_independent_gates() -> None:
    controller = AdvancedLocalCapabilityController()
    decision = controller.request_enable(
        consent_granted=True,
        security_authorized=True,
        os_permission_granted=True,
        bounded_session=False,
    )
    assert not decision.allowed
    assert decision.reason == "bounded_session_required"
    assert controller.mode is AdvancedLocalMode.DISABLED


def test_advanced_local_sensor_request_never_acquires_when_disabled() -> None:
    request = AdvancedLocalCapabilityController().request_sensor(
        "camera.observe", session_id="session-1", user_initiated=True
    )
    assert request.status is SensorOnboardingStatus.BLOCKED
    assert "no_acquisition_performed" in request.provenance


def test_revocation_blocks_future_sensor_requests() -> None:
    controller = AdvancedLocalCapabilityController()
    assert controller.request_enable(
        consent_granted=True,
        security_authorized=True,
        os_permission_granted=True,
        bounded_session=True,
    ).allowed
    controller.revoke()
    request = controller.request_sensor(
        "location.observe", session_id="session-2", user_initiated=True
    )
    assert request.status is SensorOnboardingStatus.BLOCKED


def test_barge_in_lifecycle_is_explicit_and_ordered() -> None:
    controller = BargeInController()
    assert controller.state is BargeInState.IDLE
    controller.begin_speaking()
    assert controller.request_interrupt()
    controller.begin_drain()
    controller.complete_cancel()
    assert controller.state is BargeInState.CANCELLED


def test_barge_in_cannot_interrupt_idle_output() -> None:
    assert not BargeInController().request_interrupt()
