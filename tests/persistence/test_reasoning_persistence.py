from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import (
    ReasoningEngine,
    ReasoningError,
    ReasoningRequest,
    ReasoningResult,
    ReasoningStore,
)
from src.sandy.infrastructure.persistence import SandyState
from src.sandy.cognition.context import WorldStore


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_save_retrieve_list_and_idempotent_init(
    reasoning_store: ReasoningStore,
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    reasoning_store.initialize()
    reasoning_store.initialize()

    project = world_store.create_entity("project", "Sandy", entity_id="entity-p")
    context_service.set_situation(active_project_id=project.entity_id)
    snapshot = context_service.build_context_snapshot()
    result = reasoning_engine.reason(
        ReasoningRequest(
            mode="answer",
            question="What is the current project?",
            context=snapshot,
            reasoning_id="reasoning-persist-1",
        )
    )

    loaded = reasoning_store.get("reasoning-persist-1")
    assert loaded is not None
    assert loaded.conclusion == result.conclusion
    assert loaded.to_dict() == result.to_dict()

    recent = reasoning_store.list_recent(limit=5, mode="answer")
    assert any(item.reasoning_id == "reasoning-persist-1" for item in recent)


def test_malformed_serialized_data_fails_safely(
    reasoning_store: ReasoningStore,
    state: SandyState,
):
    state.execute(
        """
        INSERT INTO reasoning_records (
            reasoning_id, mode, question, status, conclusion, confidence,
            assumptions, evidence, uncertainties, contradictions,
            missing_information, decision_factors, created_at, completed_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "reasoning-bad",
            "answer",
            "Q",
            "completed",
            "C",
            0.5,
            "NOT_JSON",
            "[]",
            "[]",
            "[]",
            "[]",
            "[]",
            "t0",
            "t1",
        ),
    )
    with pytest.raises(ReasoningError, match="Malformed"):
        reasoning_store.get("reasoning-bad")


PROCESS_ONE = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.cognition.reasoning import ReasoningRequest

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
project = kernel.context.create_entity("project", "Restart Project", entity_id="entity-rp")
kernel.context.set_situation(active_project_id=project.entity_id)
snapshot = kernel.context.build_context_snapshot()
result = kernel.reasoning.reason(
    ReasoningRequest(
        mode="answer",
        question="What is the current project?",
        context=snapshot,
        reasoning_id="reasoning-restart-1",
    )
)
print(result.status)
print("PROCESS_ONE_OK")
"""


PROCESS_TWO = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
loaded = kernel.reasoning_store.get("reasoning-restart-1")
assert loaded is not None
assert loaded.status == "completed"
assert "Restart Project" in loaded.conclusion
assert "chain_of_thought" not in loaded.to_dict()
print("RESTART_REASONING_OK")
"""


def test_reasoning_survives_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    first = subprocess.run(
        [sys.executable, "-c", PROCESS_ONE.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout

    second = subprocess.run(
        [sys.executable, "-c", PROCESS_TWO.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "RESTART_REASONING_OK" in second.stdout
