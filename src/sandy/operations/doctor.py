"""Read-only deployment/configuration validation for Gate 1.

The doctor never creates directories, databases, schemas, migrations, runtime
records, providers, capabilities, or external actions. Initialization belongs
to the explicitly authorized application startup path in an isolated test
directory.
"""

from __future__ import annotations

import importlib
import os
import sqlite3
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from src.sandy.core.configuration.config import SandyConfig

STATUS = {"PASS", "FAIL", "BLOCKED", "NOT_TESTED", "EXTERNALLY_DEFERRED"}


@dataclass(frozen=True)
class DoctorCheck:
    name: str
    status: str
    detail: str
    required: bool = True

    def __post_init__(self) -> None:
        if self.status not in STATUS:
            raise ValueError(f"invalid doctor status: {self.status}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DoctorReport:
    target_environment: str
    data_directory: str
    checks: tuple[DoctorCheck, ...]
    read_only: bool = True

    @property
    def status(self) -> str:
        required = [check for check in self.checks if check.required]
        if any(check.status in {"FAIL", "BLOCKED"} for check in required):
            return "BLOCKED"
        if any(check.status == "NOT_TESTED" for check in required):
            return "NOT_TESTED"
        return "PASS"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "target_environment": self.target_environment,
            "data_directory": self.data_directory,
            "read_only": self.read_only,
            "checks": [check.to_dict() for check in self.checks],
        }


def run_doctor(config: SandyConfig) -> DoctorReport:
    """Validate an existing target without changing filesystem or database state."""
    checks: list[DoctorCheck] = []
    data_dir = Path(config.data_dir).expanduser()
    checks.append(DoctorCheck(
        "runtime", "PASS", f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    ))
    if config.release_profile == "personal-local-v1":
        checks.append(DoctorCheck(
            "release_profile", "PASS", "personal-local-v1 limited local profile is active",
        ))
        exclusions_enabled = any((
            config.native_sensor_capture_enabled,
            config.external_integrations_enabled,
            config.remote_device_control_enabled,
            config.background_voice_enabled,
        ))
        checks.append(DoctorCheck(
            "release_exclusions", "FAIL" if exclusions_enabled else "PASS",
            "deferred native, remote, external, and background-voice capability classes are disabled"
            if not exclusions_enabled else "a deferred capability class is enabled in the limited release profile",
        ))
    else:
        checks.append(DoctorCheck(
            "release_profile", "NOT_TESTED", "no limited-release profile is active", required=False,
        ))
    checks.append(_import_check("required_imports", ("src.sandy.core.kernel", "src.sandy.infrastructure.persistence")))
    if not data_dir.exists():
        checks.append(DoctorCheck("data_directory", "BLOCKED", "configured data directory does not exist"))
    elif not data_dir.is_dir():
        checks.append(DoctorCheck("data_directory", "FAIL", "configured data path is not a directory"))
    else:
        checks.append(DoctorCheck("data_directory", "PASS", "directory exists"))
        checks.append(DoctorCheck(
            "data_directory_writable", "PASS" if os.access(data_dir, os.W_OK) else "BLOCKED",
            "directory is writable" if os.access(data_dir, os.W_OK) else "directory is not writable",
        ))
    if not str(config.model_provider).strip():
        checks.append(DoctorCheck("model_configuration", "BLOCKED", "model provider is empty"))
    else:
        checks.append(DoctorCheck(
            "model_configuration", "PASS", f"provider configured: {config.model_provider}",
        ))
    policy = config.permission_policy_file
    if policy is not None:
        checks.append(DoctorCheck(
            "permission_policy", "PASS" if policy.is_file() else "BLOCKED",
            "permission policy file exists" if policy.is_file() else "permission policy file is missing",
        ))
    else:
        checks.append(DoctorCheck("permission_policy", "PASS", "default policy is selected"))
    database = data_dir / "sandy.db"
    if not database.exists():
        checks.append(DoctorCheck("database", "NOT_TESTED", "database does not exist; initialization was not attempted"))
    else:
        checks.extend(_database_checks(database))
    checks.extend([
        DoctorCheck("screen_provider", "EXTERNALLY_DEFERRED", "live permission/provider acceptance is deferred", required=False),
        DoctorCheck("audio_provider", "EXTERNALLY_DEFERRED", "live microphone/provider acceptance is deferred", required=False),
        DoctorCheck("location_provider", "EXTERNALLY_DEFERRED", "live location/provider acceptance is deferred", required=False),
    ])
    return DoctorReport(config.environment, str(data_dir), tuple(checks))


def _import_check(name: str, modules: tuple[str, ...]) -> DoctorCheck:
    for module in modules:
        try:
            importlib.import_module(module)
        except Exception as exc:  # noqa: BLE001
            return DoctorCheck(name, "BLOCKED", f"{module} unavailable: {type(exc).__name__}")
    return DoctorCheck(name, "PASS", "required modules import successfully")


def _database_checks(path: Path) -> list[DoctorCheck]:
    checks: list[DoctorCheck] = []
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            checks.append(DoctorCheck(
                "database_integrity", "PASS" if integrity and integrity[0] == "ok" else "FAIL",
                "PRAGMA integrity_check passed" if integrity and integrity[0] == "ok" else "database integrity check failed",
            ))
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            required = {"system_state", "schema_migrations"}
            missing = sorted(required - tables)
            checks.append(DoctorCheck(
                "database_schema", "PASS" if not missing else "BLOCKED",
                "required tables are present" if not missing else f"missing required tables: {', '.join(missing)}",
            ))
        finally:
            connection.close()
    except sqlite3.Error as exc:
        checks.append(DoctorCheck("database_integrity", "FAIL", f"database could not be opened read-only: {exc}"))
    return checks
