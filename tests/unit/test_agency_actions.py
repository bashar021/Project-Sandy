from __future__ import annotations

import pytest

from src.sandy.agency.actions import AgencyError, AgencyService, TEST_ECHO_CAPABILITY_ID


def _make_echo_action(
    agency_service: AgencyService,
    *,
    message: str = "hello",
    action_id: str | None = None,
    dry_run: bool = False,
    idempotency_key: str | None = None,
    max_attempts: int | None = None,
):
    intent = agency_service.create_intent(
        "Echo a message",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        reason="test",
        parameters={"message": message},
        intent_id=f"intent-{action_id or message}",
    )
    return agency_service.create_action(
        intent.intent_id,
        dry_run=dry_run,
        idempotency_key=idempotency_key,
        max_attempts=max_attempts,
        action_id=action_id,
    )


def test_intent_does_not_execute(agency_service: AgencyService):
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        parameters={"message": "noop"},
        intent_id="intent-noexec",
    )
    assert agency_service.store.list_actions() == []
    assert agency_service.store.list_outcomes() == []
    assert intent.capability_id == TEST_ECHO_CAPABILITY_ID


def test_action_create_does_not_execute(agency_service: AgencyService):
    action = _make_echo_action(agency_service, action_id="action-noexec")
    assert action.status == "proposed"
    assert agency_service.get_outcome(action.action_id) is None
    events = [e.event_type for e in agency_service.list_action_history(action.action_id)]
    assert "action_created" in events
    assert "execution_started" not in events


def test_successful_execution(agency_service: AgencyService):
    action = _make_echo_action(agency_service, message="ping", action_id="action-ok")
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.success is True
    assert outcome.executed is True
    assert outcome.result == {"echo": "ping"}
    updated = agency_service.store.get_action(action.action_id)
    assert updated is not None
    assert updated.status == "succeeded"


def test_failed_execution(agency_service: AgencyService):
    intent = agency_service.create_intent(
        "Fail",
        "fail",
        "test.fail",
        parameters={"message": "boom"},
        intent_id="intent-fail",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-fail")
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.success is False
    assert outcome.executed is True
    assert outcome.error_type == "RuntimeError"
    assert agency_service.store.get_action(action.action_id).status == "failed"


def test_illegal_transition(agency_service: AgencyService):
    action = _make_echo_action(agency_service, action_id="action-illegal")
    agency_service.execute_action(action.action_id)
    with pytest.raises(AgencyError, match="Illegal transition"):
        agency_service.store.update_action_status(action.action_id, "executing")


def test_cancellation(agency_service: AgencyService):
    action = _make_echo_action(agency_service, action_id="action-cancel")
    cancelled = agency_service.cancel_action(action.action_id, reason="user cancel")
    assert cancelled.status == "cancelled"
    with pytest.raises(AgencyError, match="Cannot cancel|prevents execution|status|Cancelled"):
        agency_service.execute_action(action.action_id)


def test_dry_run_preview(agency_service: AgencyService):
    action = _make_echo_action(
        agency_service, message="preview", action_id="action-dry", dry_run=True
    )
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.dry_run is True
    assert outcome.executed is False
    assert outcome.would_execute is True
    assert outcome.success is False
    assert agency_service.store.get_action(action.action_id).status != "succeeded"
    events = [e.event_type for e in agency_service.list_action_history(action.action_id)]
    assert "preview_completed" in events
    assert "execution_succeeded" not in events


def test_idempotency(agency_service: AgencyService):
    action = _make_echo_action(
        agency_service,
        message="once",
        action_id="action-idem",
        idempotency_key="idem-1",
    )
    first = agency_service.execute_action(action.action_id)
    second = agency_service.execute_action(action.action_id)
    assert first.outcome_id == second.outcome_id
    with pytest.raises(AgencyError, match="idempotency_key"):
        _make_echo_action(
            agency_service,
            message="again",
            action_id="action-idem-2",
            idempotency_key="idem-1",
        )
