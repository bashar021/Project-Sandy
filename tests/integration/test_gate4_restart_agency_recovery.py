"""Gate 4 restart, ownership, readiness, and recovery evidence."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from src.sandy.cognition.context.calendar import CalendarError, CalendarEvent
from src.sandy.agency.phase6 import Phase6Error
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel


def test_mutation_barrier_blocks_agency_and_calendar_before_kernel_start(kernel) -> None:
    assert kernel.persistence.runtime_readiness == "RECOVERING"
    assert kernel.agency.runtime_readiness == "RECOVERING"

    with pytest.raises(Phase6Error, match="not ready"):
        kernel.agency.phase6.execute_plan(object())

    with pytest.raises(CalendarError, match="not ready"):
        kernel.calendar.create_event(
            CalendarEvent(
                event_id="gate4-barrier-event",
                calendar_id="personal",
                title="must be blocked",
                starts_at="2026-10-10T10:00:00+00:00",
            )
        )


def test_eight_competing_subprocess_startups_cannot_bypass_runtime_lock(kernel, data_dir: Path) -> None:
    command = [
        sys.executable,
        "-c",
        (
            "from src.sandy.core.configuration import SandyConfig; "
            "from src.sandy.core.kernel import create_kernel; "
            "from src.sandy.providers.models import MockModel; "
            f"create_kernel(SandyConfig(data_dir=r'{data_dir}'), model=MockModel())"
        ),
    ]
    env = {**os.environ, "PYTHONPATH": "src:."}
    processes = [subprocess.Popen(command, cwd=Path.cwd(), env=env) for _ in range(8)]
    results = [process.wait(timeout=20) for process in processes]
    assert results == [1] * 8


def test_recovery_decision_is_unique_and_repeatable(kernel) -> None:
    attempt_id = f"attempt-gate4-{uuid4().hex}"
    dispatch_id = f"dispatch-gate4-{uuid4().hex}"
    payload = {
        "attempt_id": attempt_id,
        "dispatch_id": dispatch_id,
        "plan_id": "plan-gate4",
        "plan_hash": "hash-gate4",
        "attempt_number": 1,
        "state": "dispatch_reserved",
        "started_at": "2026-10-09T00:00:00Z",
        "last_transition_at": "2026-10-09T00:00:00Z",
    }
    kernel.state.execute(
        "INSERT INTO phase6_dispatches VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (dispatch_id, "plan-gate4", "hash-gate4", f"idem-{attempt_id}", "dispatch_reserved", 1, json.dumps(payload), payload["started_at"]),
    )
    kernel.state.execute(
        "INSERT INTO phase6_execution_attempts VALUES (?, ?, ?, ?, ?, ?)",
        (attempt_id, dispatch_id, "plan-gate4", "dispatch_reserved", json.dumps(payload), payload["started_at"]),
    )

    first = kernel.agency.phase6.store.recover_after_restart()
    second = kernel.agency.phase6.store.recover_after_restart()
    decisions = kernel.state.fetch_all(
        "SELECT recovery_key FROM phase6_recovery_decisions WHERE attempt_id=?",
        (attempt_id,),
    )
    current = kernel.state.fetch_one(
        "SELECT state, payload FROM phase6_execution_attempts WHERE attempt_id=?",
        (attempt_id,),
    )

    assert len(first) == 1
    assert second == []
    assert len(decisions) == 1
    assert current is not None
    assert json.loads(current[1])["recovery_decision"] == "BLOCKED_PRE_DISPATCH"


def test_stale_runtime_generation_is_rejected_inside_transaction(kernel, config) -> None:
    kernel.start()
    old_fence = kernel.agency.phase6.store._runtime_fence
    assert old_fence is not None
    kernel.shutdown()

    fresh = create_kernel(config=config, model=MockModel())
    fresh.start()
    try:
        with pytest.raises(RuntimeError, match="stale runtime generation"):
            with fresh.state.transaction() as connection:
                old_fence(connection)
    finally:
        fresh.shutdown()


def test_stale_legacy_memory_write_is_rejected_after_runtime_handoff(kernel, config) -> None:
    kernel.start()
    kernel.shutdown()
    fresh = create_kernel(config=config, model=MockModel())
    fresh.start()
    try:
        with pytest.raises(RuntimeError, match="stale runtime generation"):
            kernel.memory.remember(
                memory_id="stale-worker-memory",
                memory_type="note",
                content="must not cross runtime generations",
            )
    finally:
        fresh.shutdown()
