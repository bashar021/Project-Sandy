"""Real fresh-process Gate 4 crash-boundary evidence.

These tests deliberately terminate a child process with SIGKILL after a
durable operation has reached a synchronization marker. They do not treat
in-process exceptions or ordinary restart loops as process-crash evidence.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


WORKER = Path("scripts/gate4_crash_worker.py")


def _run_and_kill(root: Path, scenario: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "PYTHONPATH": "src:.", "SANDY_GATE4_TEST_HOOKS": "1"}
    process = subprocess.Popen(
        [sys.executable, str(WORKER), "run", str(root), scenario],
        cwd=Path.cwd(),
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.monotonic() + 30
    output = ""
    while time.monotonic() < deadline:
        line = process.stdout.readline() if process.stdout is not None else ""
        output += line
        if f"GATE4_BOUNDARY:{scenario}" in output:
            os.kill(process.pid, signal.SIGKILL)
            break
    result = process.wait(timeout=20)
    assert result < 0, f"child did not terminate by signal: rc={result}; output={output!r}"
    assert f"GATE4_BOUNDARY:{scenario}" in output
    return subprocess.CompletedProcess(process.args, result, output, "")


def _inspect(root: Path, scenario: str) -> dict[str, object]:
    environment = {**os.environ, "PYTHONPATH": "src:."}
    result = subprocess.run(
        [sys.executable, str(WORKER), "inspect", str(root), scenario],
        cwd=Path.cwd(),
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def test_real_subprocess_calendar_commit_then_response_crash(tmp_path: Path) -> None:
    root = tmp_path / "calendar-crash"
    _run_and_kill(root, "calendar-after-commit")
    evidence = _inspect(root, "calendar-after-commit")
    assert evidence == {
        "event_count": 1,
        "event_ids": ["gate4-subprocess-calendar-event"],
    }

    # A fresh process retry with the same durable identity must not duplicate.
    _run_and_kill(root, "calendar-after-commit")
    evidence = _inspect(root, "calendar-after-commit")
    assert evidence["event_count"] == 1


def test_real_subprocess_runtime_owner_crash_releases_lock(tmp_path: Path) -> None:
    root = tmp_path / "owner-crash"
    _run_and_kill(root, "runtime-after-create")
    # The next fresh owner must be able to start after the killed process.
    _run_and_kill(root, "runtime-after-create")


def test_real_subprocess_agency_reservation_before_invocation_crash(tmp_path: Path) -> None:
    root = tmp_path / "agency-reservation-crash"
    environment = {**os.environ, "PYTHONPATH": "src:.", "SANDY_GATE4_TEST_HOOKS": "1"}
    process = subprocess.Popen(
        [
            sys.executable,
            str(WORKER),
            "run",
            str(root),
            "agency-reservation-before-invocation",
        ],
        cwd=Path.cwd(),
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    output = ""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        line = process.stdout.readline() if process.stdout is not None else ""
        output += line
        if "GATE4_BOUNDARY:agency-reservation-before-invocation" in output:
            os.kill(process.pid, signal.SIGKILL)
            break
    result = process.wait(timeout=20)
    assert result < 0
    assert "GATE4_BOUNDARY:agency-reservation-before-invocation" in output

    inspection = subprocess.run(
        [
            sys.executable,
            str(WORKER),
            "inspect",
            str(root),
            "agency-reservation-before-invocation",
        ],
        cwd=Path.cwd(),
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    evidence = json.loads(inspection.stdout.strip().splitlines()[-1])
    assert evidence["attempts"] == 1
    assert evidence["decisions"] == ["BLOCKED_PRE_DISPATCH"]
    assert evidence["decision_rows"] == 1
    assert evidence["executor_entries"] == 0

    # A second fresh recovery pass must be idempotent and must not dispatch.
    repeated = subprocess.run(
        [
            sys.executable,
            str(WORKER),
            "inspect",
            str(root),
            "agency-reservation-before-invocation",
        ],
        cwd=Path.cwd(),
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(repeated.stdout.strip().splitlines()[-1]) == evidence


def _assert_agency_crash(
    tmp_path: Path,
    scenario: str,
    expected_entries: int,
    expected_decisions: list[str],
    expected_outcomes: int,
    expected_decision_rows: int | None = None,
) -> None:
    root = tmp_path / scenario
    environment = {**os.environ, "PYTHONPATH": "src:.", "SANDY_GATE4_TEST_HOOKS": "1"}
    process = subprocess.Popen(
        [sys.executable, str(WORKER), "run", str(root), scenario],
        cwd=Path.cwd(), env=environment, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    )
    output = ""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        line = process.stdout.readline() if process.stdout is not None else ""
        output += line
        if f"GATE4_BOUNDARY:{scenario}" in output:
            os.kill(process.pid, signal.SIGKILL)
            break
    result = process.wait(timeout=20)
    assert result < 0
    assert f"GATE4_BOUNDARY:{scenario}" in output
    inspection = subprocess.run(
        [sys.executable, str(WORKER), "inspect", str(root), scenario],
        cwd=Path.cwd(), env=environment, check=True, capture_output=True, text=True,
    )
    evidence = json.loads(inspection.stdout.strip().splitlines()[-1])
    assert evidence["attempts"] == 1
    assert evidence["decisions"] == expected_decisions
    assert evidence["decision_rows"] == (
        len(expected_decisions) if expected_decision_rows is None else expected_decision_rows
    )
    assert evidence["executor_entries"] == expected_entries
    assert evidence["outcomes"] == expected_outcomes


def _assert_agency_unknown_crash(tmp_path: Path, scenario: str, expected_entries: int) -> None:
    _assert_agency_crash(tmp_path, scenario, expected_entries, ["UNKNOWN_EXTERNAL_EFFECT"], 0)


def test_real_subprocess_agency_after_invocation_marker_crash(tmp_path: Path) -> None:
    _assert_agency_unknown_crash(tmp_path, "agency-after-invocation-marker", 0)


def test_real_subprocess_agency_during_fake_executor_crash(tmp_path: Path) -> None:
    _assert_agency_unknown_crash(tmp_path, "agency-during-executor", 1)


def test_real_subprocess_agency_after_simulated_effect_before_outcome_crash(tmp_path: Path) -> None:
    _assert_agency_unknown_crash(tmp_path, "agency-after-simulated-effect", 1)


def test_real_subprocess_agency_after_terminal_outcome_before_response_crash(tmp_path: Path) -> None:
    _assert_agency_crash(tmp_path, "agency-after-outcome-commit", 1, [], 1, 0)


def _assert_agency_pre_dispatch_artifact_crash(tmp_path: Path, scenario: str, *, approvals: int) -> None:
    root = tmp_path / scenario
    environment = {**os.environ, "PYTHONPATH": "src:.", "SANDY_GATE4_TEST_HOOKS": "1"}
    process = subprocess.Popen(
        [sys.executable, str(WORKER), "run", str(root), scenario],
        cwd=Path.cwd(), env=environment, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    )
    output = ""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        line = process.stdout.readline() if process.stdout is not None else ""
        output += line
        if f"GATE4_BOUNDARY:{scenario}" in output:
            os.kill(process.pid, signal.SIGKILL)
            break
    result = process.wait(timeout=20)
    assert result < 0
    assert f"GATE4_BOUNDARY:{scenario}" in output
    inspection = subprocess.run(
        [sys.executable, str(WORKER), "inspect", str(root), scenario],
        cwd=Path.cwd(), env=environment, check=True, capture_output=True, text=True,
    )
    evidence = json.loads(inspection.stdout.strip().splitlines()[-1])
    assert evidence["plans"] == 1
    assert evidence["approvals"] == approvals
    assert evidence["attempts"] == 0
    assert evidence["decisions"] == []
    assert evidence["decision_rows"] == 0
    assert evidence["executor_entries"] == 0
    assert evidence["outcomes"] == 0


def test_real_subprocess_agency_after_plan_commit_crash(tmp_path: Path) -> None:
    _assert_agency_pre_dispatch_artifact_crash(tmp_path, "agency-after-plan-commit", approvals=0)


def test_real_subprocess_agency_after_approval_before_reservation_crash(tmp_path: Path) -> None:
    _assert_agency_pre_dispatch_artifact_crash(tmp_path, "agency-after-approval-commit", approvals=1)


def _assert_json_crash(tmp_path: Path, scenario: str, predicate) -> dict[str, object]:
    root = tmp_path / scenario
    _run_and_kill(root, scenario)
    result = subprocess.run(
        [sys.executable, str(WORKER), "inspect", str(root), scenario],
        cwd=Path.cwd(), env={**os.environ, "PYTHONPATH": "src:.", "SANDY_GATE4_TEST_HOOKS": "1"},
        check=True, capture_output=True, text=True,
    )
    evidence = json.loads(result.stdout.strip().splitlines()[-1])
    predicate(evidence)
    return evidence


def _assert_fields(item: dict[str, object], **expected: object) -> None:
    for key, value in expected.items():
        assert item[key] == value, f"{key}: {item[key]!r} != {value!r}"


def _assert_runtime_status(item: dict[str, object]) -> None:
    assert item["runtime_status"] in {"active", "interrupted"}


def test_real_subprocess_legacy_agency_before_executor_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "legacy-before-executor",
        lambda item: _assert_fields(item, action_status="executing", outcomes=0, executor_entries=0),
    )
    assert evidence["executor_entries"] == 0


def test_real_subprocess_legacy_agency_during_executor_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "legacy-during-executor",
        lambda item: _assert_fields(item, action_status="executing", outcomes=0, executor_entries=1),
    )
    assert evidence["executor_entries"] == 1


def test_real_subprocess_legacy_agency_after_outcome_commit_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "legacy-after-outcome",
        lambda item: _assert_fields(item, action_status="succeeded", outcomes=1, executor_entries=1),
    )
    assert evidence["outcomes"] == 1


def test_real_subprocess_compensation_after_reservation_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "compensation-after-reservation",
        lambda item: _assert_fields(item, attempts=2, decisions=["BLOCKED_PRE_DISPATCH"], executor_entries=0, file_exists=True),
    )
    assert evidence["decisions"] == ["BLOCKED_PRE_DISPATCH"]


def test_real_subprocess_compensation_during_executor_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "compensation-during-executor",
        lambda item: _assert_fields(item, attempts=2, decisions=["UNKNOWN_EXTERNAL_EFFECT"], executor_entries=1, file_exists=True),
    )
    assert evidence["decisions"] == ["UNKNOWN_EXTERNAL_EFFECT"]


def test_real_subprocess_calendar_before_commit_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "calendar-before-commit",
        lambda item: _assert_fields(item, event_count=0, event_ids=[]),
    )
    assert evidence["event_count"] == 0


def test_real_subprocess_agency_calendar_after_commit_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "agency-calendar-after-commit",
        lambda item: _assert_fields(item, event_count=1, event_ids=["gate4-agency-calendar-event"], decisions=["UNKNOWN_EXTERNAL_EFFECT"]),
    )
    assert evidence["event_count"] == 1


def test_real_subprocess_backup_before_publication_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "backup-before-publication",
        lambda item: _assert_fields(item, backup_records=0, published=False),
    )
    assert evidence["backup_records"] == 0


def test_real_subprocess_backup_after_publication_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "backup-after-publication",
        lambda item: _assert_fields(item, backup_records=0, published=True),
    )
    assert evidence["published"] is True


def test_real_subprocess_alternate_verification_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "alternate-verification",
        lambda item: _assert_fields(item, live_db_exists=True, alternate_exists=True),
    )
    assert evidence["live_db_exists"] is True


def test_real_subprocess_startup_recovery_reconciliation_crash(tmp_path: Path) -> None:
    evidence = _assert_json_crash(
        tmp_path, "startup-recovery-reconciliation",
        lambda item: _assert_runtime_status(item),
    )
    assert evidence["runtime_status"] in {"active", "interrupted"}
