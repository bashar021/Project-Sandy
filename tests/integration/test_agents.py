from __future__ import annotations

import pytest

from src.sandy.agency.agents import AgentError, AgentService
from src.sandy.agency.actions import AgencyService, TEST_ECHO_CAPABILITY_ID


def test_agent_register_and_capability_boundary(agent_service: AgentService):
    agent = agent_service.register_agent(
        "test-agent",
        "Test Agent",
        "tester",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
        allowed_operation_types=["echo"],
    )
    assert agent.status == "active"
    assert agent_service.get_agent("test-agent") is not None
    agent_service.disable_agent("test-agent")
    assert agent_service.get_agent("test-agent").status == "disabled"
    agent_service.enable_agent("test-agent")


def test_task_create_does_not_execute(agent_service: AgentService):
    agent_service.register_agent(
        "echo-agent",
        "Echo Agent",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        "echo-agent",
        "Echo hello",
        input_data={"capability_id": TEST_ECHO_CAPABILITY_ID, "parameters": {"message": "hi"}},
        agent_task_id="task-noexec",
    )
    assert task.status == "proposed"
    assert agent_service.store.get_result(task.agent_task_id) is None


def test_run_agent_task_uses_agency(agent_service: AgentService, agency_service: AgencyService):
    agent_service.register_agent(
        "runner",
        "Runner",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    task = agent_service.create_agent_task(
        "runner",
        "Run echo",
        input_data={
            "capability_id": TEST_ECHO_CAPABILITY_ID,
            "parameters": {"message": "agent-hi"},
            "operation": "echo",
        },
        agent_task_id="task-run",
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is True
    assert result.action_ids
    outcome = agency_service.get_outcome(result.action_ids[0])
    assert outcome is not None and outcome.executed is True


def test_unauthorized_capability_denied(agent_service: AgentService):
    agent_service.register_agent(
        "limited",
        "Limited",
        "worker",
        allowed_capability_ids=[],
    )
    task = agent_service.create_agent_task(
        "limited",
        "Try echo",
        input_data={
            "capability_id": TEST_ECHO_CAPABILITY_ID,
            "parameters": {"message": "nope"},
        },
        agent_task_id="task-denied",
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False
    assert "not allowed" in (result.error or "").lower()


def test_delegation_depth_and_no_spawn(agent_service: AgentService):
    agent_service.register_agent(
        "depth-agent",
        "Depth",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
        max_delegation_depth=0,
    )
    parent = agent_service.create_agent_task(
        "depth-agent",
        "Parent",
        agent_task_id="task-parent",
    )
    with pytest.raises(AgentError, match="Delegation depth"):
        agent_service.create_agent_task(
            "depth-agent",
            "Child",
            parent_agent_task_id=parent.agent_task_id,
            agent_task_id="task-child",
        )
    spawn = agent_service.create_agent_task(
        "depth-agent",
        "Spawn",
        input_data={"create_agent": True},
        agent_task_id="task-spawn",
    )
    result = agent_service.run_agent_task(spawn.agent_task_id)
    assert result.success is False
    assert "cannot spawn" in (result.error or "").lower()


def test_iteration_limit(agent_service: AgentService):
    agent_service.register_agent(
        "iter-agent",
        "Iter",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
        max_iterations=1,
    )
    task = agent_service.create_agent_task(
        "iter-agent",
        "Once",
        input_data={
            "capability_id": "test.fail",
            "parameters": {"message": "x"},
        },
        max_iterations=1,
        agent_task_id="task-iter",
    )
    # Unauthorized capability fails first run.
    first = agent_service.run_agent_task(task.agent_task_id)
    assert first.success is False
    with pytest.raises(AgentError, match="Cannot run from status|Iteration"):
        agent_service.run_agent_task(task.agent_task_id)


def test_agent_cannot_self_approve_high_risk(
    agent_service: AgentService, agency_service: AgencyService
):
    agency_service.capabilities.create_capability(
        "comm.agent",
        "Agent Comm",
        category="communication",
        risk_level="high",
        enabled=True,
    )
    agency_service.register_executor(
        "comm.agent", agency_service._executors[TEST_ECHO_CAPABILITY_ID]
    )
    agent_service.register_agent(
        "risky",
        "Risky",
        "worker",
        allowed_capability_ids=["comm.agent"],
    )
    task = agent_service.create_agent_task(
        "risky",
        "Notify",
        input_data={
            "capability_id": "comm.agent",
            "parameters": {"message": "hi"},
        },
        agent_task_id="task-risky",
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False
    assert "approval" in (result.error or "").lower()
