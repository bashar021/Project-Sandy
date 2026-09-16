from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


PROCESS_ONE = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
conversation = kernel.conversation.create_conversation(
    conversation_id="restart-conversation"
)
result = kernel.conversation.send_message(
    conversation.conversation_id,
    "My name is Bashar.",
)
print(result.response)
print(conversation.conversation_id)
"""


PROCESS_TWO = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

history = kernel.conversation.get_history("restart-conversation")
assert len(history) == 2, history
assert history[0].role == "user"
assert history[0].content == "My name is Bashar."
assert history[1].role == "assistant"

result = kernel.conversation.send_message(
    "restart-conversation",
    "What is my name?",
)
history = kernel.conversation.get_history("restart-conversation")
assert len(history) == 4, [(m.role, m.content) for m in history]
assert [m.role for m in history] == ["user", "assistant", "user", "assistant"]
assert history[2].content == "What is my name?"
print("RESTART_OK")
print(result.response)
"""


def _run(code: str, data_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={
            **dict(**{k: v for k, v in __import__("os").environ.items()}),
            "PYTHONPATH": str(PROJECT_ROOT),
        },
    )


def test_conversation_survives_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    first = _run(PROCESS_ONE, data_dir)
    assert first.returncode == 0, first.stderr
    assert "Mock response: My name is Bashar." in first.stdout

    second = _run(PROCESS_TWO, data_dir)
    assert second.returncode == 0, second.stderr
    assert "RESTART_OK" in second.stdout
    assert "Mock response: What is my name?" in second.stdout
