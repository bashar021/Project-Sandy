from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from src.sandy.core.configuration.config import SandyConfig
from src.sandy.operations.doctor import run_doctor


def test_doctor_script_runs_without_pythonpath(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    environment = {
        **os.environ,
        "SANDY_DATA_DIR": str(data_dir),
        "MODEL_PROVIDER": "mock",
    }
    result = subprocess.run(
        [sys.executable, "scripts/sandy_doctor.py"],
        cwd=root,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )
    # A fresh directory is intentionally not initialized by read-only doctor.
    # The nonzero status proves the script imports correctly and preserves the
    # Gate 1 contract instead of silently creating production state.
    assert result.returncode == 2, result.stderr
    assert '"read_only": true' in result.stdout
    assert '"status": "NOT_TESTED"' in result.stdout


def test_doctor_reports_personal_release_profile_and_exclusions(tmp_path: Path) -> None:
    config = SandyConfig(
        data_dir=tmp_path,
        environment="personal-production",
        release_profile="personal-local-v1",
        native_sensor_capture_enabled=False,
        external_integrations_enabled=False,
        remote_device_control_enabled=False,
        background_voice_enabled=False,
    )
    report = run_doctor(config).to_dict()
    checks = {check["name"]: check for check in report["checks"]}
    assert checks["release_profile"]["status"] == "PASS"
    assert checks["release_exclusions"]["status"] == "PASS"


def test_personal_launcher_ignores_inherited_development_data_dir(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    personal = tmp_path / "personal-release"
    inherited_development = tmp_path / "old-test-data"
    result = subprocess.run(
        ["bash", "-c", "printf 'exit\\n' | ./scripts/launch_personal_sandy.sh"],
        cwd=root,
        env={
            **os.environ,
            "SANDY_DATA_DIR": str(inherited_development),
            "SANDY_PERSONAL_DATA_DIR": str(personal),
            "MODEL_PROVIDER": "mock",
            "MODEL_NAME": "",
        },
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert f"Data directory: {personal}" in result.stdout
    assert not inherited_development.exists()
    assert (personal / "sandy.db").is_file()
