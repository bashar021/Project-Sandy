"""Phase 1 closure — relevant memory retrieval tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from src.sandy.cognition.memory import MemoryStore


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_topic_relevance_ranks_project_above_unrelated(memory_store: MemoryStore):
    sandy = memory_store.remember(
        "fact",
        "The user is building Project Sandy.",
        memory_id="mem-sandy-1",
    )
    memory_store.remember(
        "fact",
        "Project Sandy is intended to become a persistent personal AI assistant.",
        memory_id="mem-sandy-2",
    )
    memory_store.remember(
        "fact",
        "The user's favorite food is pizza with mushrooms.",
        memory_id="mem-food",
    )
    memory_store.remember(
        "fact",
        "The user once visited a museum about ancient pottery.",
        memory_id="mem-pottery",
    )

    matches = memory_store.search_relevant("What am I building?", limit=5)
    assert matches
    ids = [m.memory.memory_id for m in matches]
    assert sandy.memory_id in ids
    assert ids.index("mem-sandy-1") < ids.index("mem-food") if "mem-food" in ids else True
    assert matches[0].memory.memory_id.startswith("mem-sandy")
    # Food/pottery should not outrank project memories.
    top_ids = {m.memory.memory_id for m in matches[:2]}
    assert top_ids <= {"mem-sandy-1", "mem-sandy-2"}


def test_wording_variation_retrieves_correct_memory(memory_store: MemoryStore):
    memory_store.remember(
        "fact",
        "The user is developing Project Sandy as a persistent personal AI assistant.",
        memory_id="mem-assistant",
    )
    memory_store.remember(
        "fact",
        "The user likes hiking on weekends.",
        memory_id="mem-hiking",
    )
    matches = memory_store.search_relevant(
        "What AI assistant am I working on?",
        limit=3,
    )
    assert matches
    assert matches[0].memory.memory_id == "mem-assistant"
    assert "assistant" in matches[0].matched_terms or "ai" in matches[0].matched_terms


def test_no_exact_memory_id_required(memory_store: MemoryStore):
    memory_store.remember(
        "fact",
        "The user prefers building Sandy incrementally.",
        memory_id="mem-incremental",
    )
    matches = memory_store.search_relevant("prefer building Sandy", limit=5)
    assert any(m.memory.content.startswith("The user prefers") for m in matches)
    # Caller never passed a memory ID into search.
    assert all(isinstance(m.score, float) for m in matches)


def test_unrelated_query_does_not_return_merely_because_memories_exist(
    memory_store: MemoryStore,
):
    memory_store.remember("fact", "Project Sandy uses a local SQLite database.")
    memory_store.remember("fact", "The user prefers concise technical explanations.")
    matches = memory_store.search_relevant(
        "What is the capital of Neptune's moon?",
        limit=5,
    )
    assert matches == []


def test_bounded_results(memory_store: MemoryStore):
    for i in range(12):
        memory_store.remember(
            "fact",
            f"Project Sandy milestone note number {i} about incremental building.",
            memory_id=f"mem-bound-{i:02d}",
        )
    matches = memory_store.search_relevant("Project Sandy building", limit=3)
    assert len(matches) <= 3
    assert len(matches) == 3


def test_deterministic_ordering(memory_store: MemoryStore):
    memory_store.remember("fact", "User builds Project Sandy locally.", memory_id="a")
    memory_store.remember("fact", "User builds Project Sandy carefully.", memory_id="b")
    first = [m.memory.memory_id for m in memory_store.search_relevant("builds Project Sandy")]
    second = [
        m.memory.memory_id for m in memory_store.search_relevant("builds Project Sandy")
    ]
    assert first == second


def test_empty_query_safe(memory_store: MemoryStore):
    memory_store.remember("fact", "Anything")
    assert memory_store.search_relevant("") == []
    assert memory_store.search_relevant("   ") == []
    assert memory_store.search_relevant("the a an") == []


def test_superseded_memories_excluded_from_relevance(memory_store: MemoryStore):
    memory_store.remember(
        "fact",
        "The user prefers Python.",
        memory_id="mem-lang",
    )
    memory_store.update(
        "mem-lang",
        "The user prefers TypeScript.",
        source="user_correction",
    )
    memory_store.remember(
        "fact",
        "The user prefers Python.",
        memory_id="mem-lang-old",
        status="superseded",
        superseded_by="mem-lang",
    )
    matches = memory_store.search_relevant("preferred language TypeScript Python", limit=5)
    ids = [m.memory.memory_id for m in matches]
    assert "mem-lang-old" not in ids
    assert "mem-lang" in ids


PROCESS_A = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
kernel.memory.remember(
    "fact",
    "The user is building Project Sandy as a persistent personal AI assistant.",
    memory_id="mem-persist-sandy",
)
kernel.memory.remember(
    "fact",
    "The user's favorite tea is jasmine green tea.",
    memory_id="mem-persist-tea",
)
kernel.shutdown()
print("PROCESS_A_OK")
"""

PROCESS_B = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
matches = kernel.memory.search_relevant("What am I building?", limit=5)
assert matches, "expected relevant memories after restart"
assert any(m.memory.memory_id == "mem-persist-sandy" for m in matches)
assert matches[0].memory.memory_id == "mem-persist-sandy"
snap = kernel.context.build_context_snapshot(memory_query="What AI assistant am I building?")
assert any(m.memory_id == "mem-persist-sandy" for m in snap.relevant_memories)
kernel.shutdown()
print("PROCESS_B_OK")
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


def test_relevance_survives_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    first = _run(PROCESS_A.format(data_dir=str(data_dir)), data_dir)
    assert first.returncode == 0, first.stderr
    assert "PROCESS_A_OK" in first.stdout
    second = _run(PROCESS_B.format(data_dir=str(data_dir)), data_dir)
    assert second.returncode == 0, second.stderr
    assert "PROCESS_B_OK" in second.stdout
