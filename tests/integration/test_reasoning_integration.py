from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_reasoning_uses_conversation_scoped_snapshot_only(
    context_service: ContextService,
    conversation_service: ConversationService,
    reasoning_engine: ReasoningEngine,
):
    a = conversation_service.create_conversation(conversation_id="reasoning-a")
    b = conversation_service.create_conversation(conversation_id="reasoning-b")
    conversation_service.send_message(a.conversation_id, "Secret A only")
    conversation_service.send_message(b.conversation_id, "Secret B only")

    snapshot_a = context_service.build_context_snapshot(conversation_id=a.conversation_id)
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="summarize",
            question="Summarize conversation context",
            context=snapshot_a,
        )
    )
    assert "Secret A only" in result.conclusion or any(
        "Secret A only" in item.fact for item in result.evidence
    )
    assert "Secret B only" not in result.conclusion
    assert all("Secret B only" not in item.fact for item in result.evidence)


def test_active_project_task_goal_and_relationships_usable(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    person = world_store.create_entity("person", "Bashar", entity_id="entity-person")
    project = world_store.create_entity("project", "Sandy", entity_id="entity-project")
    task = world_store.create_entity("task", "Reasoning", entity_id="entity-task")
    goal = world_store.create_entity("goal", "Phase 1", entity_id="entity-goal")
    world_store.create_relationship(person.entity_id, "owns", project.entity_id)
    context_service.set_situation(
        active_project_id=project.entity_id,
        active_task_id=task.entity_id,
        active_goal_id=goal.entity_id,
    )
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="explain",
            question="Explain current situation",
            context=snapshot,
        )
    )
    assert result.status == "completed"
    assert "Sandy" in result.conclusion
    assert any(item.source_type == "relationship" for item in result.evidence) or any(
        "owns" in result.conclusion for _ in [0]
    )


def test_kernel_reasoning_integration(kernel):
    kernel.start()
    assert kernel.reasoning is not None
    assert kernel.reasoning_store is not None

    project = kernel.context.create_entity(
        "project", "Kernel Project", entity_id="entity-kernel-project"
    )
    kernel.context.set_situation(active_project_id=project.entity_id)
    snapshot = kernel.context.build_context_snapshot()
    result = kernel.reasoning.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the current project?",
            context=snapshot,
            reasoning_id="reasoning-kernel-1",
        )
    )
    assert result.status == "completed"
    loaded = kernel.reasoning_store.get("reasoning-kernel-1")
    assert loaded is not None
    assert loaded.conclusion == result.conclusion


def test_evidence_source_types_cover_core_context(
    context_service: ContextService,
    conversation_service: ConversationService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    conversation = conversation_service.create_conversation(conversation_id="ev-convo")
    conversation_service.send_message(conversation.conversation_id, "Hello evidence")
    project = world_store.create_entity("project", "Evidence Project", entity_id="entity-ep")
    goal = world_store.create_entity("goal", "Evidence Goal", entity_id="entity-eg")
    world_store.create_relationship(project.entity_id, "supports", goal.entity_id)
    context_service.set_situation(active_project_id=project.entity_id)

    snapshot = context_service.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="summarize",
            question="Summarize",
            context=snapshot,
        )
    )
    source_types = {item.source_type for item in result.evidence}
    assert "identity" in source_types
    assert "world_entity" in source_types or "current_situation" in source_types
    assert "conversation" in source_types
