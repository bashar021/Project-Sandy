"""Phase 1 final cross-layer boundary tests."""

from __future__ import annotations

import pytest

from src.sandy.agency.actions import AgencyError, AgencyService, TEST_ECHO_CAPABILITY_ID
from src.sandy.agency.agents import AgentService
from src.sandy.cognition.knowledge import create_knowledge
from src.sandy.cognition.learning import LearningError, LearningService
from src.sandy.cognition.memory import MEMORY_SOURCE_USER_CORRECTION
from src.sandy.security.authorization import (
    SYSTEM_PRINCIPAL_ID,
    USER_PRINCIPAL_ID,
    SecurityService,
)


def test_revoked_agent_capability_not_restored_on_rerun(
    agent_service: AgentService,
    security_service: SecurityService,
):
    """P1 fix: run_agent_task must not re-bootstrap revoked execute grants."""
    agent_service.register_agent(
        "agent-revoke-restore",
        "Cross Layer Agent",
        "worker",
        allowed_capability_ids=[TEST_ECHO_CAPABILITY_ID],
    )
    principal_id = "agent:agent-revoke-restore"
    assert security_service.authorize(
        principal_id, "execute", f"capability:{TEST_ECHO_CAPABILITY_ID}"
    ).allowed

    security_service.revoke_permission(
        SYSTEM_PRINCIPAL_ID,
        principal_id,
        "execute",
        f"capability:{TEST_ECHO_CAPABILITY_ID}",
    )
    assert not security_service.authorize(
        principal_id, "execute", f"capability:{TEST_ECHO_CAPABILITY_ID}"
    ).allowed

    task = agent_service.create_agent_task(
        "agent-revoke-restore",
        "Echo after revoke",
        input_data={
            "capability_id": TEST_ECHO_CAPABILITY_ID,
            "operation": "agent_action",
            "parameters": {"message": "should-deny"},
        },
    )
    result = agent_service.run_agent_task(task.agent_task_id)
    assert result.success is False
    assert not security_service.authorize(
        principal_id, "execute", f"capability:{TEST_ECHO_CAPABILITY_ID}"
    ).allowed


def test_approve_action_requires_security_permission(
    agency_service: AgencyService,
    security_service: SecurityService,
):
    agency_service.capabilities.create_capability(
        "test.approve_gate",
        "Approve Gate Cap",
        category="communication",
        risk_level="high",
        enabled=True,
        requires_approval=True,
    )

    class _Echo:
        name = "approve-gate"

        def execute(self, action):
            return {"ok": True}

    agency_service.register_executor("test.approve_gate", _Echo())
    security_service.bootstrap_grant_capability_execute(
        SYSTEM_PRINCIPAL_ID, "test.approve_gate"
    )
    intent = agency_service.create_intent(
        "High risk",
        "run",
        "test.approve_gate",
        parameters={},
        intent_id="intent-high-approve",
    )
    action = agency_service.create_action(
        intent.intent_id,
        requested_by="system",
    )
    assert action.approval_required

    security_service.register_agent_principal(
        SYSTEM_PRINCIPAL_ID,
        "no-approve",
        [TEST_ECHO_CAPABILITY_ID],
    )
    with pytest.raises(AgencyError):
        agency_service.approve_action(
            action.action_id,
            approved_by="agent:no-approve",
        )
    approved = agency_service.approve_action(
        action.action_id,
        approved_by="user",
    )
    assert approved.approval_status == "approved"


def test_check_permission_aligns_with_security(
    agency_service: AgencyService,
    security_service: SecurityService,
):
    intent = agency_service.create_intent(
        "Echo",
        "echo",
        TEST_ECHO_CAPABILITY_ID,
        parameters={"message": "perm"},
        intent_id="intent-perm-align",
    )
    action = agency_service.create_action(
        intent.intent_id,
        requested_by=USER_PRINCIPAL_ID,
    )
    security_service.revoke_permission(
        SYSTEM_PRINCIPAL_ID,
        USER_PRINCIPAL_ID,
        "execute",
        f"capability:{TEST_ECHO_CAPABILITY_ID}",
    )
    result = agency_service.check_permission(action.action_id)
    assert result.allowed is False


def test_correction_follows_memory_related_knowledge_link(
    learning_service: LearningService,
):
    assert learning_service.memory is not None
    assert learning_service.knowledge is not None
    learning_service.knowledge.remember(
        create_knowledge(
            "know-link-only",
            "preference",
            "language",
            "The user prefers Python.",
        )
    )
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-link-only",
        related_knowledge_id="know-link-only",
    )
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
    )
    assert result.knowledge is not None
    assert result.knowledge.content == "The user prefers TypeScript."
    assert learning_service.knowledge.recall("know-link-only").content == (
        "The user prefers TypeScript."
    )
    assert result.memory.source == MEMORY_SOURCE_USER_CORRECTION


def test_correction_denied_before_accept_leaves_no_accepted_signal(
    learning_service: LearningService,
    security_service: SecurityService,
):
    assert learning_service.memory is not None
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-deny-auth",
    )
    security_service.revoke_permission(
        SYSTEM_PRINCIPAL_ID,
        USER_PRINCIPAL_ID,
        "apply_learning",
        "learning_signal",
    )
    before = len(learning_service.signals.list(status="accepted"))
    with pytest.raises(LearningError):
        learning_service.apply_correction(
            "The user prefers TypeScript.",
            memory_id=memory.memory_id,
            principal_id=USER_PRINCIPAL_ID,
        )
    after_accepted = learning_service.signals.list(status="accepted")
    assert len(after_accepted) == before
    assert learning_service.memory.recall(memory.memory_id).content == (
        "The user prefers Python."
    )


def test_conversation_does_not_mutate_memory_or_knowledge(kernel):
    mem = kernel.memory.remember(
        "fact",
        "Durable fact remains.",
        memory_id="mem-cross-conv",
    )
    kernel.knowledge.remember(
        create_knowledge(
            "know-cross-conv",
            "fact",
            "topic",
            "Durable knowledge remains.",
        )
    )
    conversation = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conversation.conversation_id,
        "Please remember that I now prefer Rust forever.",
    )
    assert kernel.memory.recall(mem.memory_id).content == "Durable fact remains."
    assert kernel.knowledge.recall("know-cross-conv").content == (
        "Durable knowledge remains."
    )


def test_context_uses_persisted_relevant_memories(kernel):
    kernel.memory.remember(
        "fact",
        "The user is building Project Sandy as a persistent personal AI assistant.",
        memory_id="mem-ctx-rel",
    )
    snap = kernel.context.build_context_snapshot(
        memory_query="What am I building?"
    )
    assert any(m.memory_id == "mem-ctx-rel" for m in snap.relevant_memories)
    empty = kernel.context.build_context_snapshot()
    assert empty.relevant_memories == []


def test_learning_cannot_target_security(learning_service: LearningService):
    experience = learning_service.record_experience(
        "correction",
        "Attempt privilege escalation",
        source="user",
    )
    signal = learning_service.create_learning_signal(
        experience.experience_id,
        "user_correction",
        "Escalate",
        apply_target="memory",
    )
    learning_service.review_signal(signal.learning_signal_id)
    learning_service.accept_signal(signal.learning_signal_id)
    with pytest.raises(LearningError, match="security"):
        learning_service.apply_signal(signal.learning_signal_id, target="security")
