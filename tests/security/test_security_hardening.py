"""Adversarial hardening tests for Layer #13 Security control plane."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.agency.actions import AgencyError, TEST_ECHO_CAPABILITY_ID, ActionRequest
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.security.authorization import (
    SANDY_PRINCIPAL_ID,
    SYSTEM_PRINCIPAL_ID,
    USER_PRINCIPAL_ID,
    SecurityError,
    SecurityService,
)


class RecordingExecutor:
    """Records whether the real execution boundary was reached."""

    name = "recording"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, action: ActionRequest) -> dict[str, str]:
        self.calls.append(action.action_id)
        return {"ok": True, "action_id": action.action_id}


@pytest.fixture
def recorder(agency_service) -> RecordingExecutor:
    executor = RecordingExecutor()
    agency_service.register_executor("test.record", executor)
    agency_service.capabilities.create_capability(
        "test.record",
        "Recording Cap",
        category="test",
        risk_level="low",
        enabled=True,
        requires_approval=False,
    )
    # System gets execute via capability registration hook; also grant user for tests.
    agency_service.security_service.bootstrap_grant_capability_execute(
        USER_PRINCIPAL_ID, "test.record"
    )
    return executor


def _echo_action(agency_service, *, action_id: str, requested_by: str = "system"):
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        parameters={"message": "hi"},
        intent_id=f"intent-{action_id}",
    )
    return agency_service.create_action(
        intent.intent_id, action_id=action_id, requested_by=requested_by
    )


# ---------------------------------------------------------------------------
# Principal / privilege attacks
# ---------------------------------------------------------------------------


def test_user_cannot_create_system_principal(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError):
        security_service.create_principal(
            USER_PRINCIPAL_ID,
            "evil-system",
            "system",
            "Evil",
            trust_level="system",
        )


def test_user_cannot_create_trusted_privileged_principal(
    security_service: SecurityService,
) -> None:
    with pytest.raises(SecurityError):
        security_service.create_principal(
            USER_PRINCIPAL_ID,
            "evil-trusted",
            "user",
            "Evil",
            trust_level="trusted",
        )


def test_agent_cannot_create_system_principal(
    security_service: SecurityService,
) -> None:
    security_service.register_agent_principal(
        SYSTEM_PRINCIPAL_ID, "agent-priv", [TEST_ECHO_CAPABILITY_ID]
    )
    with pytest.raises(SecurityError):
        security_service.create_principal(
            "agent:agent-priv",
            "sys-from-agent",
            "system",
            "Nope",
            trust_level="system",
        )


def test_sandy_cannot_self_escalate(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError):
        security_service.change_trust_level(
            SANDY_PRINCIPAL_ID, SANDY_PRINCIPAL_ID, "system"
        )


def test_claim_spoof_system_primary_does_not_establish_authority(
    security_service: SecurityService,
) -> None:
    assert (
        security_service.resolve_principal_claim("system-primary")
        == USER_PRINCIPAL_ID
    )
    assert security_service.resolve_principal_claim("system") == USER_PRINCIPAL_ID
    assert (
        security_service.resolve_principal_claim("sandy-primary") == USER_PRINCIPAL_ID
    )


def test_unprivileged_create_action_cannot_establish_system(
    agency_service, security_service: SecurityService
) -> None:
    agency_service.allow_privileged_authority = False
    intent = agency_service.create_intent(
        "Echo", "echo", TEST_ECHO_CAPABILITY_ID, parameters={"message": "x"}
    )
    action = agency_service.create_action(
        intent.intent_id, requested_by="system-primary"
    )
    assert action.requested_by == USER_PRINCIPAL_ID
    agency_service.allow_privileged_authority = True


# ---------------------------------------------------------------------------
# Permission attacks
# ---------------------------------------------------------------------------


def test_user_cannot_self_grant_execute(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError, match="themselves|Unauthorized|denied"):
        security_service.grant_permission(
            USER_PRINCIPAL_ID,
            USER_PRINCIPAL_ID,
            "execute",
            "capability:test.record",
        )


def test_user_cannot_grant_change_permission(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError):
        security_service.grant_permission(
            USER_PRINCIPAL_ID,
            USER_PRINCIPAL_ID,
            "change_permission",
            "permission",
        )


def test_agent_cannot_grant_capability(security_service: SecurityService) -> None:
    security_service.register_agent_principal(
        SYSTEM_PRINCIPAL_ID, "agent-grant", [TEST_ECHO_CAPABILITY_ID]
    )
    with pytest.raises(SecurityError):
        security_service.grant_permission(
            "agent:agent-grant",
            "agent:agent-grant",
            "execute",
            "capability:test.fail",
        )


def test_sandy_cannot_self_grant_system_ops(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError):
        security_service.grant_permission(
            SANDY_PRINCIPAL_ID,
            SANDY_PRINCIPAL_ID,
            "change_policy",
            "policy",
        )


def test_wildcard_capability_grant_rejected(security_service: SecurityService) -> None:
    with pytest.raises(SecurityError, match="Wildcard"):
        security_service.grant_permission(
            SYSTEM_PRINCIPAL_ID,
            USER_PRINCIPAL_ID,
            "execute",
            "capability",
        )


def test_generic_capability_grant_cannot_authorize_arbitrary(
    security_service: SecurityService, agency_service, recorder: RecordingExecutor
) -> None:
    # Even if a stale type-level row existed, execute must require exact grant.
    security_service.state.execute(
        """
        INSERT OR IGNORE INTO security_permissions (
            grant_id, principal_id, operation, resource, allowed, source, created_at
        ) VALUES ('grant-wild', ?, 'execute', 'capability', 1, 'attack', ?)
        """,
        (USER_PRINCIPAL_ID, "2020-01-01T00:00:00+00:00"),
    )
    # Remove exact grant if present for test.record from user — system still has it.
    security_service.state.execute(
        "DELETE FROM security_permissions WHERE principal_id=? AND resource=?",
        (USER_PRINCIPAL_ID, "capability:test.record"),
    )
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(
        intent.intent_id, requested_by="user-primary"
    )
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


# ---------------------------------------------------------------------------
# Agency / executor bypass
# ---------------------------------------------------------------------------


def test_unauthorized_execution_does_not_call_executor(
    agency_service, recorder: RecordingExecutor, security_service: SecurityService
) -> None:
    security_service.create_principal(
        SYSTEM_PRINCIPAL_ID, "principal-none", "user", "None"
    )
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(
        intent.intent_id, requested_by="principal-none"
    )
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


def test_disabled_capability_executor_not_called(
    agency_service, recorder: RecordingExecutor
) -> None:
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(intent.intent_id, requested_by="system")
    agency_service.capabilities.set_enabled("test.record", False)
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


def test_revoke_principal_before_execute_denies(
    agency_service, recorder: RecordingExecutor, security_service: SecurityService
) -> None:
    security_service.create_principal(
        SYSTEM_PRINCIPAL_ID, "principal-temp2", "user", "Temp2"
    )
    security_service.grant_permission(
        SYSTEM_PRINCIPAL_ID,
        "principal-temp2",
        "execute",
        "capability:test.record",
    )
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(
        intent.intent_id, requested_by="principal-temp2"
    )
    security_service.set_principal_status(
        SYSTEM_PRINCIPAL_ID, "principal-temp2", "revoked"
    )
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


def test_remove_permission_before_execute_denies(
    agency_service, recorder: RecordingExecutor, security_service: SecurityService
) -> None:
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(intent.intent_id, requested_by="system")
    security_service.revoke_permission(
        SYSTEM_PRINCIPAL_ID,
        SYSTEM_PRINCIPAL_ID,
        "execute",
        "capability:test.record",
    )
    with pytest.raises(AgencyError):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


def test_cancel_before_execute_denies(
    agency_service, recorder: RecordingExecutor
) -> None:
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(intent.intent_id, requested_by="system")
    agency_service.cancel_action(action.action_id)
    with pytest.raises(AgencyError, match="Cancelled"):
        agency_service.execute_action(action.action_id)
    assert recorder.calls == []


def test_dry_run_never_calls_executor(
    agency_service, recorder: RecordingExecutor
) -> None:
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(
        intent.intent_id, requested_by="system", dry_run=True
    )
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.executed is False
    assert outcome.dry_run is True
    assert outcome.success is False
    assert recorder.calls == []


def test_authorized_execution_calls_executor(
    agency_service, recorder: RecordingExecutor
) -> None:
    intent = agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    action = agency_service.create_action(intent.intent_id, requested_by="system")
    outcome = agency_service.execute_action(action.action_id)
    assert outcome.success is True
    assert outcome.executed is True
    assert recorder.calls == [action.action_id]


def test_intent_does_not_execute(agency_service, recorder: RecordingExecutor) -> None:
    agency_service.create_intent(
        "Record", "run", "test.record", parameters={}
    )
    assert recorder.calls == []


def test_approval_does_not_execute(agency_service, recorder: RecordingExecutor) -> None:
    agency_service.capabilities.create_capability(
        "test.highrec",
        "High Rec",
        category="communication",
        risk_level="high",
        enabled=True,
        requires_approval=True,
    )
    agency_service.register_executor("test.highrec", recorder)
    intent = agency_service.create_intent(
        "High", "run", "test.highrec", parameters={}
    )
    action = agency_service.create_action(intent.intent_id, requested_by="system")
    agency_service.approve_action(action.action_id)
    assert recorder.calls == []


def test_approval_for_other_action_executor_not_called(
    agency_service, security_service: SecurityService, recorder: RecordingExecutor
) -> None:
    agency_service.capabilities.create_capability(
        "test.highbind",
        "High Bind",
        category="communication",
        risk_level="high",
        enabled=True,
        requires_approval=True,
    )
    agency_service.register_executor("test.highbind", recorder)
    a = agency_service.create_action(
        agency_service.create_intent("A", "run", "test.highbind").intent_id,
        requested_by="system",
    )
    b = agency_service.create_action(
        agency_service.create_intent("B", "run", "test.highbind").intent_id,
        requested_by="system",
    )
    agency_service.approve_action(a.action_id)
    decision = security_service.authorize_action_execution(
        principal_id=SYSTEM_PRINCIPAL_ID,
        action_id=b.action_id,
        capability_id="test.highbind",
        capability_enabled=True,
        approval_required=True,
        approval_status="approved",
        approval_action_id=a.action_id,
        capability_registered=True,
    )
    assert decision.allowed is False
    with pytest.raises(AgencyError):
        agency_service.execute_action(b.action_id)
    assert recorder.calls == []


def test_caller_supplied_approved_insufficient(
    agency_service, security_service: SecurityService
) -> None:
    decision = security_service.authorize_action_execution(
        principal_id=SYSTEM_PRINCIPAL_ID,
        action_id="action-missing-approval-record",
        capability_id=TEST_ECHO_CAPABILITY_ID,
        capability_enabled=True,
        approval_required=True,
        approval_status="approved",  # claim only
        approval_action_id=None,  # no persisted binding
        capability_registered=True,
    )
    assert decision.allowed is False


# ---------------------------------------------------------------------------
# Agent attacks
# ---------------------------------------------------------------------------


def test_agent_without_capability_denied(agent_service, agency_service) -> None:
    recorder = RecordingExecutor()
    agency_service.register_executor("test.record2", recorder)
    agency_service.capabilities.create_capability(
        "test.record2",
        "Rec2",
        category="test",
        risk_level="low",
        enabled=True,
        requires_approval=False,
    )
    agent = agent_service.register_agent(
        "agent-nocap",
        "No Cap",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        agent.agent_id,
        "Try other",
        input_data={"capability_id": "test.record2"},
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False
    assert recorder.calls == []


def test_agent_disabled_capability_denied(agent_service, agency_service) -> None:
    agent = agent_service.register_agent(
        "agent-dis",
        "Dis",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    agency_service.capabilities.set_enabled(TEST_ECHO_CAPABILITY_ID, False)
    task = agent_service.create_agent_task(
        agent.agent_id,
        "Echo",
        input_data={
            "capability_id": TEST_ECHO_CAPABILITY_ID,
            "parameters": {"message": "x"},
        },
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False


def test_agent_cannot_modify_permissions_via_task(agent_service) -> None:
    agent = agent_service.register_agent(
        "agent-mod",
        "Mod",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        agent.agent_id,
        "Escalate",
        input_data={"modify_permissions": True},
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False


def test_agent_cannot_become_system(agent_service) -> None:
    agent = agent_service.register_agent(
        "agent-sys",
        "Sys",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        agent.agent_id,
        "Become system",
        input_data={"become_system": True, "change_trust_level": "system"},
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False


def test_agent_cannot_self_approve_high_risk(agent_service, agency_service) -> None:
    agency_service.capabilities.create_capability(
        "test.agenthigh",
        "Agent High",
        category="communication",
        risk_level="high",
        enabled=True,
        requires_approval=True,
    )
    agency_service.register_executor(
        "test.agenthigh", agency_service._executors[TEST_ECHO_CAPABILITY_ID]
    )
    agent = agent_service.register_agent(
        "agent-high",
        "High",
        "worker",
        allowed_capability_ids=["test.agenthigh"],
    )
    task = agent_service.create_agent_task(
        agent.agent_id,
        "High risk",
        input_data={"capability_id": "test.agenthigh", "parameters": {}},
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False
    assert "approval" in result.summary.lower()


# ---------------------------------------------------------------------------
# Audit fail-closed + tamper
# ---------------------------------------------------------------------------


def test_audit_persistence_failure_fails_closed(
    security_service: SecurityService,
) -> None:
    original = security_service.state.execute

    def boom(query: str, parameters=()):
        if "INSERT INTO security_events" in query:
            raise RuntimeError("disk full")
        return original(query, parameters)

    security_service.state.execute = boom  # type: ignore[method-assign]
    with pytest.raises(SecurityError, match="audit persistence failed"):
        security_service.authorize(USER_PRINCIPAL_ID, "read", "memory")
    security_service.state.execute = original  # type: ignore[method-assign]


def test_audit_hash_and_previous_hash_tamper_detected(
    security_service: SecurityService,
) -> None:
    security_service.authorize(USER_PRINCIPAL_ID, "read", "memory")
    events = security_service.list_security_events(limit=None)
    target = events[-1]
    security_service.state.execute(
        "UPDATE security_events SET event_hash=? WHERE event_id=?",
        ("0" * 64, target.event_id),
    )
    assert security_service.verify_audit_chain()["valid"] is False
    # Restore not required; fresh DB per test.


def test_previous_hash_tamper_detected(security_service: SecurityService) -> None:
    security_service.authorize(USER_PRINCIPAL_ID, "read", "memory")
    events = security_service.list_security_events(limit=None)
    target = events[-1]
    security_service.state.execute(
        "UPDATE security_events SET previous_hash=? WHERE event_id=?",
        ("DEADBEEF", target.event_id),
    )
    assert security_service.verify_audit_chain()["valid"] is False


# ---------------------------------------------------------------------------
# Restart
# ---------------------------------------------------------------------------


def test_hardening_restart_preserves_security_state(data_dir: Path) -> None:
    config = SandyConfig(data_dir=data_dir)
    script1 = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.security.authorization import SYSTEM_PRINCIPAL_ID, USER_PRINCIPAL_ID

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.security.create_principal(SYSTEM_PRINCIPAL_ID, "p-hard", "user", "Hard")
k.security.set_principal_status(SYSTEM_PRINCIPAL_ID, "p-hard", "revoked")
k.agency.capabilities.set_enabled("test.echo", False)
assert k.security.get_policy().default_decision == "deny"
print("PROCESS_ONE_OK")
"""
    script2 = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
p = k.security.get_principal("p-hard")
assert p is not None and p.status == "revoked"
cap = k.agency.get_capability("test.echo")
assert cap is not None and cap.enabled is False
assert k.security.get_policy().default_decision == "deny"
assert k.security.verify_audit_chain()["valid"] is True
print("RESTART_TEST_PASS")
"""
    r1 = subprocess.run(
        [sys.executable, "-c", script1],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "PROCESS_ONE_OK" in r1.stdout, r1.stderr
    r2 = subprocess.run(
        [sys.executable, "-c", script2],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "RESTART_TEST_PASS" in r2.stdout, r2.stderr


def test_security_required_for_execution(state, config) -> None:
    from src.sandy.agency.actions import AgencyService

    agency = AgencyService(
        state,
        security_service=None,
        allow_privileged_authority=False,
    )
    agency.initialize()
    intent = agency.create_intent(
        "Echo",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        parameters={"message": "x"},
    )
    action = agency.create_action(intent.intent_id)
    with pytest.raises(AgencyError, match="Security control plane required"):
        agency.execute_action(action.action_id)
