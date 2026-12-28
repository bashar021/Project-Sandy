"""Deterministic tests for the bounded Gate 5 acceptance runner."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.gate5_operational_acceptance import _run_command, build_fingerprint


def test_gate5_runner_fingerprint_is_sanitized_and_stable_shape(tmp_path: Path) -> None:
    fingerprint = build_fingerprint(tmp_path, started_at="2026-10-09T00:00:00+00:00")
    serialized = json.dumps(fingerprint, sort_keys=True)
    assert fingerprint["schema_version"] == 6
    assert fingerprint["configuration_identity"]
    assert "password" not in serialized.lower()
    assert "api_key" not in serialized.lower()
    assert fingerprint["worktree_state"]["changed_file_count"] >= 0


def test_gate5_runner_composes_isolated_local_acceptance(tmp_path: Path) -> None:
    root = tmp_path / "isolated"
    process = subprocess.run(
        [sys.executable, "scripts/gate5_operational_acceptance.py",
         "--data-root", str(root), "--no-heavy"],
        cwd=Path.cwd(), env={**os.environ, "PYTHONPATH": "src:."},
        capture_output=True, text=True, check=False,
    )
    assert process.returncode == 0, process.stdout + process.stderr
    result = json.loads((root / "acceptance-result.json").read_text())
    assert result["technical_result"] == "PASS"
    assert result["owner_operational_acceptance"] == "PENDING"
    assert result["production_authorization"] == "NOT_AUTHORIZED"
    assert result["external_actions"] is False
    assert result["providers_activated"] is False
    assert all(check["status"] == "PASS" for check in result["checks"])
    assert any(check["requirement_id"] == "D-01" and check["status"] == "PASS"
               for check in result["checks"])
    cleanup = json.loads((tmp_path / "isolated" / "evidence" / "cleanup-report.json").read_text())
    assert cleanup["status"] == "PASS"
    assert cleanup["evidence_retained"] is True
    assert (tmp_path / "isolated" / "fingerprint.json").is_file()
    assert (tmp_path / "isolated" / "acceptance-result.json").is_file()


def test_gate5_rehearsal_failure_cleans_owned_state_and_retains_evidence(tmp_path: Path) -> None:
    root = tmp_path / "failed"
    process = subprocess.run(
        [sys.executable, "scripts/gate5_operational_acceptance.py",
         "--data-root", str(root), "--no-heavy", "--fail-at", "after_startup"],
        cwd=Path.cwd(), env={**os.environ, "PYTHONPATH": "src:."},
        capture_output=True, text=True, check=False,
    )
    assert process.returncode == 2
    result = json.loads((root / "acceptance-result.json").read_text())
    assert result["technical_result"] == "FAIL"
    cleanup = json.loads((root / "evidence" / "cleanup-report.json").read_text())
    assert cleanup["status"] == "PASS"
    assert cleanup["remaining_owned"] == []
    assert (root / "evidence").is_dir()


def test_gate5_tracked_subprocess_is_reaped(tmp_path: Path) -> None:
    fingerprint = build_fingerprint(tmp_path, started_at="2026-10-09T00:00:00+00:00")
    rc, stdout, stderr = _run_command(
        [sys.executable, "-c", "print('gate5-child')"],
        env={**os.environ, "PYTHONPATH": "src:."},
        root=tmp_path,
        fingerprint=fingerprint,
    )
    assert (rc, stdout.strip(), stderr) == (0, "gate5-child", "")
    assert fingerprint["commands"][-1]["reaped"] is True
