"""Bounded, isolated Stage F Gate 5 operational acceptance runner.

The runner composes existing doctor, kernel, persistence, observability, Gate 3,
and Gate 4 paths.  It is evidence orchestration only: it is not a runtime,
database, scheduler, provider router, or Agency executor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.operations.doctor import run_doctor
from src.sandy.providers.models import MockModel

STATUS = {"PASS", "FAIL", "BLOCKED", "NOT_TESTED", "EXTERNALLY_DEFERRED"}
REPO_ROOT = Path(__file__).resolve().parents[1]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, check=False,
        capture_output=True, text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else "UNAVAILABLE"


def _safe_json(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(item) for item in value]
    return value


def build_fingerprint(root: Path, *, started_at: str) -> dict[str, Any]:
    status = _git("status", "--short")
    commit = _git("rev-parse", "HEAD")
    worktree_digest = _sha256_bytes(status.encode("utf-8"))
    config_identity = _sha256_bytes(
        json.dumps(
            {"environment": "development", "provider": "mock", "live_providers": False},
            sort_keys=True,
        ).encode("utf-8")
    )
    return {
        "fingerprint_id": f"gate5-{_sha256_bytes(f'{started_at}:{root}'.encode())[:24]}",
        "repository_commit": commit,
        "worktree_state": {
            "clean": not bool(status),
            "changed_file_manifest_digest": worktree_digest,
            "changed_file_count": len(status.splitlines()) if status else 0,
        },
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "executable": sys.executable,
        },
        "dependencies": {"pytest_config": _sha256_file(REPO_ROOT / "pytest.ini")},
        "schema_version": 6,
        "configuration_identity": config_identity,
        "acceptance_thresholds": {
            "passive_probe_timeout_seconds": 1.0,
            "gate4_restart_cycles": 100,
            "backup_max_duration_seconds": 300.0,
            "backup_max_manifest_bytes": 65_536,
            "backup_min_free_bytes": 16_777_216,
            "backup_max_artifact_bytes": 1_073_741_824,
            "evidence_payload_max_bytes": 1_000_000,
        },
        "data_root": str(root),
        "commands": [],
        "evidence_digests": {},
        "started_at": started_at,
    }


@dataclass
class Check:
    requirement_id: str
    status: str
    detail: str
    test_or_command: str
    exit_code: int | None = None
    evidence_artifact: str | None = None

    def __post_init__(self) -> None:
        if self.status not in STATUS:
            raise ValueError(f"invalid Gate 5 status: {self.status}")


def _run_command(command: list[str], *, env: dict[str, str], root: Path,
                 fingerprint: dict[str, Any]) -> tuple[int, str, str]:
    started = time.monotonic()
    process = subprocess.Popen(
        command, cwd=REPO_ROOT, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    )
    stdout, stderr = process.communicate()
    result = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    fingerprint["commands"].append({
        "argv": command,
        "pid": process.pid,
        "exit_code": result.returncode,
        "reaped": process.poll() is not None,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    })
    return result.returncode, result.stdout, result.stderr


def _write_evidence(root: Path, name: str, value: Any,
                    fingerprint: dict[str, Any]) -> str:
    path = root / "evidence" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_safe_json(value), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    digest = _sha256_file(path)
    fingerprint["evidence_digests"][str(path.relative_to(root))] = digest
    return str(path.relative_to(root))


def _cleanup_runner_owned_state(root: Path) -> dict[str, Any]:
    """Remove known runner-owned state while retaining the evidence directory."""
    owned = [
        root / "sandy.db", root / "sandy.db-shm", root / "sandy.db-wal",
        root / "gate5-alternate.db", root / "backups", root / "screen_artifacts",
    ]
    before = sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.exists())
    removed: list[str] = []
    for path in owned:
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()
        removed.append(str(path.relative_to(root)))
    remaining = [str(path.relative_to(root)) for path in owned if path.exists() or path.is_symlink()]
    evidence_retained = (root / "evidence").is_dir()
    return {
        "status": "PASS" if not remaining and evidence_retained else "FAIL",
        "owned_paths": [str(path.relative_to(root)) for path in owned],
        "removed": removed,
        "remaining_owned": remaining,
        "evidence_retained": evidence_retained,
        "inventory_before_count": len(before),
        "unexpected_orphans": remaining,
    }


def execute(root: Path, *, run_heavy: bool = True,
            fail_at: str | None = None) -> dict[str, Any]:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    started_at = _now()
    fingerprint = build_fingerprint(root, started_at=started_at)
    checks: list[Check] = []
    runbook_steps: list[dict[str, str]] = []
    env = {**os.environ, "PYTHONPATH": "src:.", "SANDY_DATA_DIR": str(root)}
    for name in ("SANDY_LIVE_ACCEPTANCE", "SANDY_LIVE_MODEL_TESTS", "SANDY_GATE4_TEST_HOOKS"):
        env.pop(name, None)

    # A read-only doctor against a new root must not initialize it.
    before = sorted(path.name for path in root.iterdir())
    doctor = run_doctor(SandyConfig(data_dir=root))
    after = sorted(path.name for path in root.iterdir())
    doctor_path = _write_evidence(root, "doctor-before-init.json", doctor.to_dict(), fingerprint)
    checks.append(Check(
        "A-02", "PASS" if doctor.read_only and before == after and doctor.status in {"BLOCKED", "NOT_TESTED"} else "FAIL",
        "read-only doctor blocked uninitialized root without mutation",
        "run_doctor(SandyConfig(data_dir=root))", evidence_artifact=doctor_path,
    ))
    runbook_steps.append({"step": "environment_and_read_only_doctor", "status": checks[-1].status})

    kernel = None
    try:
        kernel = create_kernel(SandyConfig(data_dir=root, model_provider="mock"), model=MockModel())
        kernel.start()
        diagnostics = kernel.startup_diagnostics()
        health = kernel.operational_health()
        startup_path = _write_evidence(root, "startup-health.json", {
            "diagnostics": diagnostics, "health": health,
            "readiness": kernel.persistence.runtime_readiness,
        }, fingerprint)
        checks.append(Check(
            "A-03", "PASS" if kernel.persistence.runtime_readiness == "READY" else "FAIL",
            "isolated startup reached READY with healthy diagnostics",
            "create_kernel(...); kernel.start()", evidence_artifact=startup_path,
        ))
        runbook_steps.append({"step": "startup_and_ready", "status": checks[-1].status})
        if fail_at == "after_startup":
            raise RuntimeError("injected rehearsal failure after startup")

        memory_ok = False
        if kernel.memory.recall("gate5-rehearsal-memory") is None:
            kernel.memory.remember(
                memory_id="gate5-rehearsal-memory",
                memory_type="system",
                content="Gate 5 isolated rehearsal marker",
            )
        memory_ok = kernel.memory.recall("gate5-rehearsal-memory") is not None
        calendar_ok = isinstance(kernel.calendar.list_events(
            start="2020-01-01T00:00:00+00:00",
            end="2100-01-01T00:00:00+00:00",
        ), list)
        agency_boundary_ok = kernel.agency.runtime_readiness == "READY"
        checks.append(Check(
            "A-05", "PASS" if memory_ok and calendar_ok and agency_boundary_ok else "FAIL",
            "safe local memory, calendar, and Agency boundary operations completed",
            "kernel.memory.remember/recall; kernel.calendar.list_events; agency.runtime_readiness",
        ))
        runbook_steps.extend([
            {"step": "safe_memory_operation", "status": "PASS" if memory_ok else "FAIL"},
            {"step": "safe_calendar_read", "status": "PASS" if calendar_ok else "FAIL"},
            {"step": "agency_readiness_boundary", "status": "PASS" if agency_boundary_ok else "FAIL"},
        ])

        # Passive bounded local observation; never activates a provider.
        probe = kernel.probe_coordinator.run("gate5-local", lambda context: "ok", timeout_seconds=1)
        health_path = _write_evidence(root, "health-observation.json", {
            "probe_result": probe, "operational_health": kernel.operational_health(),
            "external_actions": False, "providers_activated": False,
        }, fingerprint)
        checks.append(Check(
            "B-01", "PASS" if probe == "ok" else "FAIL",
            "bounded passive local probe completed",
            "kernel.probe_coordinator.run(gate5-local)", evidence_artifact=health_path,
        ))
        runbook_steps.append({"step": "health_diagnostics_and_passive_probe", "status": checks[-1].status})

        # Explicit local recovery rehearsal using the existing Gate 3 authority.
        backup_root = root / "backups" / "gate5-backup"
        # This isolated acceptance run uses Sandy's existing system export
        # authorization. It does not grant a user or create a new authority.
        backup = kernel.persistence.create_backup(backup_root, actor_principal_id="system-primary")
        backup_path = _write_evidence(root, "backup-result.json", backup.to_dict(), fingerprint)
        if backup.success and backup.backup_path:
            alternate = root / "gate5-alternate.db"
            shutil.copy2(Path(backup.backup_path) / "sandy.db", alternate)
            verified = kernel.persistence.verify_alternate(
                alternate, source_backup=Path(backup.backup_path),
            )
            verify_path = _write_evidence(root, "alternate-verification.json", verified, fingerprint)
            checks.append(Check(
                "C-01", "PASS", "local backup was created and validated",
                "kernel.persistence.create_backup(gate5-backup)", evidence_artifact=backup_path,
            ))
            checks.append(Check(
                "C-02", "PASS" if verified.get("valid") else "FAIL",
                "alternate verification completed without runtime construction",
                "kernel.persistence.verify_alternate(alternate, source_backup)",
                evidence_artifact=verify_path,
            ))
            runbook_steps.extend([
                {"step": "backup_create_and_validate", "status": "PASS"},
                {"step": "verify_to_alternate", "status": checks[-1].status},
            ])
        else:
            checks.append(Check("C-01", "FAIL", "isolated backup did not validate",
                                "kernel.persistence.create_backup(gate5-backup)", evidence_artifact=backup_path))
            checks.append(Check("C-02", "BLOCKED", "alternate verification depends on a valid backup",
                                "kernel.persistence.verify_alternate(alternate, source_backup)"))
    except Exception as exc:  # noqa: BLE001
        error_path = _write_evidence(root, "bootstrap-failure.json", {
            "reason_code": type(exc).__name__, "operation": "checkpoint_a_or_c",
        }, fingerprint)
        checks.append(Check("A-03", "FAIL", "isolated kernel acceptance failed safely",
                            "create_kernel(...); kernel.start()", evidence_artifact=error_path))
    finally:
        if kernel is not None:
            kernel.shutdown()
            shutdown_path = _write_evidence(root, "shutdown-health.json", {
                "readiness": kernel.persistence.runtime_readiness,
                "lock_released": kernel.persistence._runtime_lock_descriptor is None,
                "runtime_id": (kernel.persistence.current_runtime.runtime_id
                                if kernel.persistence.current_runtime else None),
            }, fingerprint)
            checks.append(Check(
                "A-03", "PASS" if (
                    kernel.persistence.runtime_readiness == "STOPPED"
                    and kernel.persistence._runtime_lock_descriptor is None
                ) else "FAIL",
                "isolated kernel shutdown completed, lock released, and readiness became STOPPED",
                "kernel.shutdown()", evidence_artifact=shutdown_path,
            ))
            runbook_steps.append({"step": "clean_shutdown", "status": checks[-1].status})

    # Read-only doctor after initialization is a separate check.
    post_doctor = run_doctor(SandyConfig(data_dir=root))
    post_path = _write_evidence(root, "doctor-after-run.json", post_doctor.to_dict(), fingerprint)
    checks.append(Check("A-01", "PASS", "fingerprint and post-run doctor evidence produced",
                        "run_doctor(SandyConfig(data_dir=root))", evidence_artifact=post_path))
    runbook_steps.append({"step": "post_run_doctor_and_fingerprint", "status": "PASS"})

    if run_heavy:
        focused = [sys.executable, "-m", "pytest", "-q", "tests/unit/test_gate2_observability.py",
                   "tests/integration/test_gate4_process_crash_boundaries.py"]
        rc, stdout, stderr = _run_command(focused, env=env, root=root, fingerprint=fingerprint)
        focused_path = _write_evidence(root, "focused-tests.txt", {"stdout": stdout, "stderr": stderr, "exit_code": rc}, fingerprint)
        checks.append(Check("B-02", "PASS" if rc == 0 else "FAIL",
                            "Gate 2 and Gate 4 focused tests", " ".join(focused), rc, focused_path))

        harness = [sys.executable, "scripts/gate4_restart_acceptance.py", "--cycles", "100", "--crash-check"]
        rc, stdout, stderr = _run_command(harness, env=env, root=root, fingerprint=fingerprint)
        harness_path = _write_evidence(root, "restart-harness.txt", {"stdout": stdout, "stderr": stderr, "exit_code": rc}, fingerprint)
        checks.append(Check("C-03", "PASS" if rc == 0 else "FAIL",
                            "Gate 4 100-cycle restart harness", " ".join(harness), rc, harness_path))
        runbook_steps.extend([
            {"step": "controlled_crash_and_recovery", "status": "PASS" if rc == 0 else "FAIL"},
            {"step": "unknown_effect_no_replay", "status": "PASS" if rc == 0 else "FAIL"},
        ])

    cleanup = _cleanup_runner_owned_state(root)
    tracked_processes = fingerprint["commands"]
    cleanup["tracked_processes"] = [
        {"pid": item.get("pid"), "exit_code": item.get("exit_code"),
         "reaped": item.get("reaped", False)}
        for item in tracked_processes
    ]
    cleanup["all_tracked_processes_reaped"] = all(
        item.get("reaped", False) for item in tracked_processes
    )
    if not cleanup["all_tracked_processes_reaped"]:
        cleanup["status"] = "FAIL"
        cleanup["unexpected_orphans"] = [
            item.get("pid") for item in tracked_processes if not item.get("reaped", False)
        ]
    cleanup_path = _write_evidence(root, "cleanup-report.json", cleanup, fingerprint)
    checks.append(Check(
        "D-01", "PASS" if cleanup["status"] == "PASS" else "FAIL",
        "runner-owned temporary state was removed and evidence was retained",
        "_cleanup_runner_owned_state(root)", evidence_artifact=cleanup_path,
    ))
    runbook_steps.append({"step": "cleanup_and_evidence_retention", "status": cleanup["status"]})
    runbook_status = "PASS" if all(step["status"] == "PASS" for step in runbook_steps) else "FAIL"
    runbook_path = _write_evidence(root, "runbook-rehearsal.json", {
        "status": runbook_status,
        "steps": runbook_steps,
        "fresh_root": True,
        "evidence_retained": cleanup["evidence_retained"],
    }, fingerprint)
    checks.append(Check(
        "D-01", runbook_status,
        "full isolated operator runbook rehearsal completed",
        "execute(...); runbook-rehearsal.json", evidence_artifact=runbook_path,
    ))

    fingerprint["finished_at"] = _now()
    post_run = build_fingerprint(root, started_at=started_at)
    immutable_fields = (
        "repository_commit", "worktree_state", "runtime", "dependencies",
        "schema_version", "configuration_identity", "acceptance_thresholds",
    )
    fingerprint["post_run_consistency"] = {
        "checked_at": _now(),
        "consistent": all(fingerprint[field] == post_run[field] for field in immutable_fields),
        "fields_checked": list(immutable_fields),
    }
    checks.append(Check(
        "A-01", "PASS" if fingerprint["post_run_consistency"]["consistent"] else "FAIL",
        "release and worktree fingerprint remained consistent after execution",
        "build_fingerprint(before) == build_fingerprint(after)",
    ))
    fingerprint_path = root / "fingerprint.json"
    fingerprint_path.write_text(json.dumps(fingerprint, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    fingerprint["evidence_digests"]["fingerprint.json"] = _sha256_file(fingerprint_path)
    result = {
        "status": "PASS" if all(check.status == "PASS" for check in checks) else "FAIL",
        "technical_result": "PASS" if all(check.status == "PASS" for check in checks) else "FAIL",
        "owner_operational_acceptance": "PENDING",
        "production_authorization": "NOT_AUTHORIZED",
        "fingerprint": fingerprint,
        "checks": [asdict(check) for check in checks],
        "external_actions": False,
        "providers_activated": False,
        "live_database_replacement": False,
    }
    result_path = root / "acceptance-result.json"
    result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--no-heavy", action="store_true", help="skip Gate 4 subprocess/harness commands")
    parser.add_argument("--fail-at", choices=["after_startup"], help="test-only rehearsal failure injection")
    args = parser.parse_args()
    temporary = args.data_root is None
    root = args.data_root or Path(tempfile.mkdtemp(prefix="sandy-gate5-", dir="/private/tmp"))
    try:
        result = execute(root, run_heavy=not args.no_heavy, fail_at=args.fail_at)
        print(json.dumps({
            "status": result["status"],
            "technical_result": result["technical_result"],
            "owner_operational_acceptance": result["owner_operational_acceptance"],
            "production_authorization": result["production_authorization"],
            "data_root": str(root),
            "fingerprint_id": result["fingerprint"]["fingerprint_id"],
            "checks": result["checks"],
        }, indent=2, sort_keys=True))
        return 0 if result["status"] == "PASS" else 2
    finally:
        if temporary:
            # Evidence remains available for review; cleanup is performed only
            # when explicitly requested by the operator after digesting it.
            pass


if __name__ == "__main__":
    raise SystemExit(main())
