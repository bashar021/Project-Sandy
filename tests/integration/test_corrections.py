"""Phase 1 closure — explicit correction → memory/knowledge tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.cognition.knowledge import create_knowledge
from src.sandy.cognition.learning import LearningError, LearningService
from src.sandy.cognition.memory import MEMORY_SOURCE_USER_CORRECTION


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_correction_updates_existing_memory(learning_service: LearningService):
    assert learning_service.memory is not None
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-lang-pref",
    )
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
        principal_id="user-primary",
    )
    assert result.memory.content == "The user prefers TypeScript."
    assert result.previous_content == "The user prefers Python."
    assert result.signal.status == "applied"
    assert result.signal.applied_reference == memory.memory_id
    loaded = learning_service.memory.recall(memory.memory_id)
    assert loaded is not None
    assert loaded.content == "The user prefers TypeScript."
    assert loaded.source == MEMORY_SOURCE_USER_CORRECTION


def test_stale_duplicate_superseded(learning_service: LearningService):
    assert learning_service.memory is not None
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-lang-stale",
    )
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
    )
    assert result.archive_memory is not None
    assert result.archive_memory.status == "superseded"
    assert result.archive_memory.superseded_by == memory.memory_id
    assert result.archive_memory.content == "The user prefers Python."

    active = learning_service.memory.recall_all(include_superseded=False)
    active_contents = [m.content for m in active if "prefers" in m.content]
    assert "The user prefers TypeScript." in active_contents
    assert "The user prefers Python." not in active_contents

    matches = learning_service.memory.search_relevant(
        "What language does the user prefer?",
        limit=5,
    )
    contents = [m.memory.content for m in matches]
    assert "The user prefers TypeScript." in contents
    assert "The user prefers Python." not in contents


def test_correction_provenance(learning_service: LearningService):
    assert learning_service.memory is not None
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-prov",
    )
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
        source="user",
    )
    assert result.memory.source == MEMORY_SOURCE_USER_CORRECTION
    assert result.experience.experience_type == "correction"
    assert result.signal.signal_type == "user_correction"
    assert result.signal.source == "user"
    explained = learning_service.explain_learning(result.signal.learning_signal_id)
    assert explained["applied"] is True
    assert explained["accepted"] is True


def test_correction_updates_related_knowledge(learning_service: LearningService):
    assert learning_service.memory is not None
    assert learning_service.knowledge is not None
    knowledge = create_knowledge(
        knowledge_id="know-lang",
        knowledge_type="preference",
        subject="project_language",
        content="The user prefers Python.",
    )
    learning_service.knowledge.remember(knowledge)
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-know-link",
        related_knowledge_id="know-lang",
    )
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
        knowledge_id="know-lang",
    )
    assert result.knowledge is not None
    assert result.knowledge.content == "The user prefers TypeScript."
    reloaded = learning_service.knowledge.recall("know-lang")
    assert reloaded is not None
    assert reloaded.content == "The user prefers TypeScript."
    assert result.memory.related_knowledge_id == "know-lang"


def test_ordinary_conversation_does_not_mutate_durable_state(
    kernel,
):
    memory = kernel.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-no-auto",
    )
    knowledge = create_knowledge(
        knowledge_id="know-no-auto",
        knowledge_type="preference",
        subject="language",
        content="The user prefers Python.",
    )
    kernel.knowledge.remember(knowledge)
    before_memories = len(kernel.memory.recall_all())
    before_knowledge = kernel.knowledge.recall("know-no-auto")
    assert before_knowledge is not None

    conversation = kernel.conversation.create_conversation()
    kernel.conversation.send_message(
        conversation.conversation_id,
        "Actually, that's wrong. I use TypeScript.",
    )

    after = kernel.memory.recall(memory.memory_id)
    assert after is not None
    assert after.content == "The user prefers Python."
    assert after.source != MEMORY_SOURCE_USER_CORRECTION
    after_knowledge = kernel.knowledge.recall("know-no-auto")
    assert after_knowledge is not None
    assert after_knowledge.content == "The user prefers Python."
    # Conversation may add messages but must not silently rewrite durable facts.
    assert kernel.memory.recall(memory.memory_id).content == "The user prefers Python."
    assert len(kernel.memory.recall_all()) == before_memories or all(
        m.memory_id != memory.memory_id or m.content == "The user prefers Python."
        for m in kernel.memory.recall_all()
    )


def test_learning_lifecycle_required(learning_service: LearningService):
    assert learning_service.memory is not None
    memory = learning_service.memory.remember(
        "preference",
        "The user prefers Python.",
        memory_id="mem-lifecycle",
    )
    experience, signal = learning_service.record_correction(
        "Would correct to TypeScript"
    )
    assert signal.status == "observed"
    with pytest.raises(LearningError, match="accepted"):
        learning_service.apply_signal(signal.learning_signal_id)

    # apply_correction itself walks observed → reviewed → accepted → applied
    result = learning_service.apply_correction(
        "The user prefers TypeScript.",
        memory_id=memory.memory_id,
    )
    assert result.signal.status == "applied"
    assert experience.experience_id != result.experience.experience_id


PROCESS_CORRECT_A = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.cognition.knowledge import create_knowledge
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
kernel.knowledge.remember(
    create_knowledge(
        "know-restart-lang",
        "preference",
        "project_language",
        "The user prefers Python.",
    )
)
kernel.memory.remember(
    "preference",
    "The user prefers Python.",
    memory_id="mem-restart-lang",
    related_knowledge_id="know-restart-lang",
)
result = kernel.learning.apply_correction(
    "The user prefers TypeScript.",
    memory_id="mem-restart-lang",
    knowledge_id="know-restart-lang",
    principal_id="user-primary",
)
assert result.signal.status == "applied"
kernel.shutdown()
print("CORRECT_A_OK")
"""

PROCESS_CORRECT_B = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
memory = kernel.memory.recall("mem-restart-lang")
assert memory is not None
assert memory.content == "The user prefers TypeScript."
assert memory.source == "user_correction"
knowledge = kernel.knowledge.recall("know-restart-lang")
assert knowledge is not None
assert knowledge.content == "The user prefers TypeScript."
active = kernel.memory.recall_all(include_superseded=False)
assert all(
    m.content != "The user prefers Python." or m.memory_id != "mem-restart-lang"
    for m in active
)
kernel.shutdown()
print("CORRECT_B_OK")
"""


def _run(code: str, data_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_correction_survives_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    first = _run(PROCESS_CORRECT_A.format(data_dir=str(data_dir)), data_dir)
    assert first.returncode == 0, first.stderr
    assert "CORRECT_A_OK" in first.stdout
    second = _run(PROCESS_CORRECT_B.format(data_dir=str(data_dir)), data_dir)
    assert second.returncode == 0, second.stderr
    assert "CORRECT_B_OK" in second.stdout
