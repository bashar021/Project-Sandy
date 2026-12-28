from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.sandy.core.identity import load_or_create_identity
from src.sandy.cognition.knowledge import KnowledgeStore, create_knowledge
from src.sandy.cognition.memory import MemoryStore
from src.sandy.infrastructure.persistence import SandyState


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_identity_memory_knowledge_conversation_and_context_coexist(kernel):
    kernel.start()

    assert kernel.identity.name == "Sandy"
    assert kernel.identity.identity_id == "sandy-primary"

    memory = kernel.memory.remember(
        memory_type="preference",
        content="User likes concise answers.",
        memory_id="mem-regression-1",
    )
    assert kernel.memory.recall(memory.memory_id) is not None
    assert kernel.memory.recall(memory.memory_id).content == memory.content

    knowledge = create_knowledge(
        knowledge_id="know-regression-1",
        knowledge_type="fact",
        subject="user",
        content="User is building Sandy.",
    )
    kernel.knowledge.remember(knowledge)
    loaded_knowledge = kernel.knowledge.recall("know-regression-1")
    assert loaded_knowledge is not None
    assert loaded_knowledge.content == "User is building Sandy."

    conversation = kernel.conversation.create_conversation(
        conversation_id="regression-conversation"
    )
    turn = kernel.conversation.send_message(
        conversation.conversation_id,
        "Hello from regression",
    )
    assert turn.response.startswith("Mock response:")

    # Conversation history must remain separate from durable memory.
    history = kernel.conversation.get_history(conversation.conversation_id)
    assert any(message.content == "Hello from regression" for message in history)
    assert kernel.memory.recall("Hello from regression") is None

    project = kernel.context.create_entity(
        "project",
        "Regression Project",
        entity_id="entity-regression-project",
    )
    snapshot = kernel.context.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    assert project.entity_id in {
        item.entity_id for item in snapshot.active_projects
    }
    assert kernel.context is not None

    from src.sandy.cognition.reasoning import ReasoningRequest

    reasoning_result = kernel.reasoning.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the current project?",
            context=snapshot,
            reasoning_id="reasoning-regression-1",
        )
    )
    assert reasoning_result.status in {"completed", "needs_information"}
    assert kernel.reasoning_store.get("reasoning-regression-1") is not None

    goal = kernel.goals.create_goal(
        "Regression Goal",
        goal_id="goal-regression",
        priority=70,
        related_entity_ids=[project.entity_id],
    )
    value = kernel.goals.create_value(
        "clarity", importance=75, value_id="value-regression"
    )
    kernel.goals.attach_value(goal.goal_id, value.value_id)
    snapshot_with_goals = kernel.context.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    assert any(
        item.goal_id == "goal-regression" for item in snapshot_with_goals.user_goals
    )
    assert kernel.goals is not None

    plan = kernel.planning.create_plan_from_goal(
        goal.goal_id, plan_id="plan-regression"
    )
    kernel.planning.plans.update_plan(plan.plan_id, status="active")
    kernel.planning.plans.add_step(plan.plan_id, "Regression step")
    assert kernel.planning is not None
    assert kernel.plan_store.get_plan("plan-regression") is not None


def test_state_persistence_across_reload(data_dir: Path):
    state = SandyState(data_dir / "sandy.db")
    state.initialize()
    identity = load_or_create_identity(state)

    reloaded_state = SandyState(data_dir / "sandy.db")
    reloaded = load_or_create_identity(reloaded_state)
    assert reloaded.identity_id == identity.identity_id
    assert reloaded.created_at == identity.created_at


def test_memory_crud(state: SandyState):
    memory_store = MemoryStore(state)
    memory_store.initialize()

    created = memory_store.remember(
        memory_type="episodic",
        content="First memory",
        memory_id="mem-crud",
    )
    assert memory_store.recall("mem-crud") == created
    assert memory_store.update("mem-crud", "Updated memory") is True
    assert memory_store.recall("mem-crud").content == "Updated memory"
    assert memory_store.forget("mem-crud") is True
    assert memory_store.recall("mem-crud") is None


def test_knowledge_crud(state: SandyState):
    knowledge_store = KnowledgeStore(state)
    knowledge_store.initialize()

    item = create_knowledge(
        knowledge_id="know-crud",
        knowledge_type="fact",
        subject="project",
        content="Sandy Phase 1",
    )
    knowledge_store.remember(item)
    assert knowledge_store.recall("know-crud").content == "Sandy Phase 1"
    assert knowledge_store.update("know-crud", "Sandy Conversation Layer") is True
    assert knowledge_store.recall("know-crud").content == "Sandy Conversation Layer"
    assert knowledge_store.forget("know-crud") is True
    assert knowledge_store.recall("know-crud") is None


def test_kernel_module_launch_still_works(tmp_path: Path):
    data_dir = tmp_path / "launch-data"
    data_dir.mkdir()

    code = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
kernel = create_kernel(config=config)
kernel.start()
print("KERNEL_OK")
print(kernel.identity.identity_id)
assert kernel.conversation is not None
assert kernel.context is not None
assert kernel.reasoning is not None
assert kernel.reasoning_store is not None
assert kernel.goals is not None
assert kernel.planning is not None
assert kernel.plan_store is not None
assert kernel.decision_store is not None
assert kernel.prediction_store is not None
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={
            **dict(__import__("os").environ),
            "PYTHONPATH": str(PROJECT_ROOT),
        },
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "KERNEL_OK" in result.stdout
    assert "sandy-primary" in result.stdout


def test_python_module_entry_point(tmp_path: Path):
    # Do not inherit a caller's crash-harness or live-acceptance data root.
    # Gate 4 intentionally fails closed on unsafe/symlinked roots; this
    # entry-point smoke test must use its own clean local root.
    data_dir = tmp_path / "entrypoint-data"
    data_dir.mkdir()
    result = subprocess.run(
        [sys.executable, "-m", "src.sandy.kernel"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={
            **dict(__import__("os").environ),
            "PYTHONPATH": str(PROJECT_ROOT),
            "SANDY_DATA_DIR": str(data_dir),
        },
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Sandy is starting..." in result.stdout
