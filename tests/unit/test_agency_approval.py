from __future__ import annotations

import pytest

from src.sandy.agency.actions import AgencyError, AgencyService


def test_high_risk_requires_approval(agency_service: AgencyService):
    agency_service.capabilities.create_capability(
        "comm.notify",
        "Notify",
        category="communication",
        risk_level="high",
        enabled=True,
        requires_approval=False,
    )
    # Register a harmless executor so permission can pass after approval.
    agency_service.register_executor(
        "comm.notify", agency_service._executors["test.echo"]
    )
    intent = agency_service.create_intent(
        "Notify user",
        "notify",
        "comm.notify",
        parameters={"message": "hi"},
        intent_id="intent-high",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-high")
    assert action.approval_required is True
    assert action.status == "awaiting_approval"
    with pytest.raises(AgencyError, match="awaiting approval|Approval required"):
        agency_service.execute_action(action.action_id)
    approved = agency_service.approve_action(action.action_id, approved_by="operator")
    assert approved.status == "approved"
    assert approved.approval_status == "approved"
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.success is True
    assert outcome.executed is True


def test_deny_prevents_execution(agency_service: AgencyService):
    agency_service.capabilities.create_capability(
        "comm.alert",
        "Alert",
        category="communication",
        risk_level="high",
        enabled=True,
    )
    agency_service.register_executor(
        "comm.alert", agency_service._executors["test.echo"]
    )
    intent = agency_service.create_intent(
        "Alert",
        "alert",
        "comm.alert",
        parameters={"message": "x"},
        intent_id="intent-deny",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-deny")
    denied = agency_service.deny_action(action.action_id, reason="not allowed")
    assert denied.status == "denied"
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)


def test_disabled_capability_denied(agency_service: AgencyService):
    agency_service.capabilities.set_enabled("test.echo", False)
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        "test.echo",
        parameters={"message": "x"},
        intent_id="intent-disabled",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-disabled")
    permission = agency_service.check_permission(action.action_id)
    assert permission.allowed is False
    assert "disabled" in permission.reason.lower()
    with pytest.raises(AgencyError, match="disabled"):
        agency_service.execute_action(action.action_id)


def test_unknown_capability_denied(agency_service: AgencyService):
    with pytest.raises(AgencyError, match="Unknown capability"):
        agency_service.create_intent(
            "Unknown",
            "unknown",
            "shell.run",
            intent_id="intent-unknown",
        )


def test_approval_does_not_auto_execute(agency_service: AgencyService):
    agency_service.capabilities.create_capability(
        "info.read",
        "Read",
        category="information",
        risk_level="high",
        enabled=True,
    )
    agency_service.register_executor(
        "info.read", agency_service._executors["test.echo"]
    )
    intent = agency_service.create_intent(
        "Read",
        "read",
        "info.read",
        parameters={"message": "data"},
        intent_id="intent-noauto",
    )
    action = agency_service.create_action(intent.intent_id, action_id="action-noauto")
    agency_service.approve_action(action.action_id)
    assert agency_service.get_outcome(action.action_id) is None
    assert agency_service.store.get_action(action.action_id).status == "approved"
    events = [e.event_type for e in agency_service.list_action_history(action.action_id)]
    assert "approval_granted" in events
    assert "execution_started" not in events
