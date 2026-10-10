"""Run Sandy's read-only Gate 1 deployment doctor."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Support the documented `python scripts/sandy_doctor.py` invocation without
# requiring callers to manage PYTHONPATH.  This only changes import discovery;
# doctor itself remains read-only.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.sandy.core.configuration.config import get_config
from src.sandy.operations.doctor import run_doctor


def main() -> int:
    report = run_doctor(get_config())
    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    return 0 if report.status == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
