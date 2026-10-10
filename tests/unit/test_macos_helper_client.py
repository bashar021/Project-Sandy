from __future__ import annotations

import sys
from pathlib import Path

from src.sandy.providers.platforms.macos_helper import MacOSHelperClient


def test_start_operation_writes_json_to_async_helper_stdin(tmp_path: Path) -> None:
    helper = tmp_path / "helper.py"
    helper.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "request = json.loads(sys.stdin.readline())\n"
        "print(json.dumps({'version': 1, 'request_id': request['request_id'], 'status': 'ok'}))\n",
        encoding="utf-8",
    )
    helper.chmod(0o700)
    operation = MacOSHelperClient(str(helper)).start_operation(
        capability="audio.capture",
        authorization_reference="session-1",
        device_ids=("microphone-1",),
        duration_seconds=1,
    )
    operation.process.wait(timeout=2)
    result = operation.poll()
    assert result is not None
    assert result.status == "ok"
