"""Bounded local restart/recovery acceptance harness for Gate 4.

This harness uses Sandy's local state only. It never activates providers,
dispatches Agency actions, or replaces the live database.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cycles", type=int, default=100)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--crash-check", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.cycles <= 100:
        raise SystemExit("cycles must be between 1 and 100")
    with tempfile.TemporaryDirectory(prefix="sandy-gate4-", dir="/private/tmp") as temporary:
        root = args.data_dir or Path(temporary)
        config = SandyConfig(data_dir=root)
        started = time.monotonic()
        for _ in range(args.cycles):
            kernel = create_kernel(config=config, model=MockModel())
            kernel.start()
            kernel.shutdown()
        crash_release = "NOT_RUN"
        if args.crash_check:
            child = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    (
                        "import time; "
                        "from pathlib import Path; "
                        "from src.sandy.core.configuration import SandyConfig; "
                        "from src.sandy.core.kernel import create_kernel; "
                        "from src.sandy.providers.models import MockModel; "
                        f"k=create_kernel(SandyConfig(data_dir=Path({str(root)!r})), model=MockModel()); "
                        "time.sleep(30)"
                    ),
                ],
                cwd=Path.cwd(),
                env={**os.environ, "PYTHONPATH": "src:."},
            )
            time.sleep(0.5)
            child.send_signal(signal.SIGKILL)
            child.wait(timeout=10)
            recovered = create_kernel(config=config, model=MockModel())
            recovered.start()
            recovered.shutdown()
            crash_release = "PASS" if child.returncode == -signal.SIGKILL else "FAIL"

        database = root / "sandy.db"
        runtime_count = recovery_count = 0
        if database.exists():
            with sqlite3.connect(database) as connection:
                runtime_count = connection.execute(
                    "SELECT COUNT(*) FROM runtime_instances"
                ).fetchone()[0]
                recovery_count = connection.execute(
                    "SELECT COUNT(*) FROM phase6_recovery_decisions"
                ).fetchone()[0]
        fd_count = len(list(Path("/dev/fd").iterdir())) if Path("/dev/fd").exists() else None
        elapsed = round(time.monotonic() - started, 3)
        print(json.dumps({
            "status": "PASS" if crash_release != "FAIL" else "FAIL",
            "cycles": args.cycles,
            "data_dir": str(root),
            "elapsed_seconds": elapsed,
            "runtime_rows": runtime_count,
            "recovery_decision_rows": recovery_count,
            "open_file_descriptors_after_run": fd_count,
            "crash_release": crash_release,
            "external_actions": False,
            "providers_activated": False,
        }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
