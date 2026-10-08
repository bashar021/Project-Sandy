"""Run Sandy's read-only Gate 1 deployment doctor."""

from __future__ import annotations

import json

from src.sandy.core.configuration.config import get_config
from src.sandy.operations.doctor import run_doctor


def main() -> int:
    report = run_doctor(get_config())
    print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    return 0 if report.status == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
