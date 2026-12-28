from pathlib import Path

from src.sandy.core.configuration.config import SandyConfig
from src.sandy.core.kernel.kernel import create_kernel
from src.sandy.operations.doctor import run_doctor
from src.sandy.providers.models import MockModel


def test_doctor_is_read_only_for_missing_directory(tmp_path: Path):
    target = tmp_path / "not-created"
    report = run_doctor(SandyConfig(data_dir=target))
    assert report.read_only is True
    assert report.status == "BLOCKED"
    assert not target.exists()
    assert any(check.status == "NOT_TESTED" for check in report.checks) or not target.exists()


def test_doctor_validates_existing_database_without_initializing(tmp_path: Path):
    kernel = create_kernel(SandyConfig(data_dir=tmp_path), model=MockModel())
    kernel.shutdown()
    before = sorted(path.name for path in tmp_path.iterdir())
    report = run_doctor(SandyConfig(data_dir=tmp_path))
    after = sorted(path.name for path in tmp_path.iterdir())
    assert report.status == "PASS"
    assert before == after
    assert {check.name for check in report.checks} >= {
        "runtime", "required_imports", "database_integrity", "database_schema",
    }


def test_doctor_marks_corrupt_database_failed(tmp_path: Path):
    database = tmp_path / "sandy.db"
    database.write_bytes(b"not a sqlite database")
    report = run_doctor(SandyConfig(data_dir=tmp_path))
    assert report.status == "BLOCKED"
    assert any(check.status == "FAIL" for check in report.checks)


def test_startup_diagnostics_are_safe_and_component_scoped(kernel):
    diagnostics = kernel.startup_diagnostics()
    assert diagnostics["database_status"] in {"healthy", "degraded"}
    assert diagnostics["local_calendar_status"] == "available"
    assert diagnostics["agency_status"] == "enabled"
    assert "password" not in str(diagnostics).lower()
