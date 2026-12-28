"""Supervised local global-shortcut helper for the interactive macOS CLI."""

from __future__ import annotations

import subprocess
from pathlib import Path


class LocalShortcutError(RuntimeError):
    pass


class MacOSGlobalPushToTalk:
    """One fixed hotkey listener; it has no arbitrary command channel."""

    token = "SANDY_LOCAL_VOICE_TRIGGER"

    def __init__(self, executable: Path) -> None:
        self.executable = Path(executable)
        self.process: subprocess.Popen[str] | None = None

    def start(self) -> None:
        if not self.executable.is_file():
            raise LocalShortcutError("local push-to-talk helper is unavailable")
        self.process = subprocess.Popen(
            [str(self.executable)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )

    @property
    def stream(self):
        return self.process.stdout if self.process is not None else None

    def consume_line(self) -> bool:
        if self.stream is None:
            return False
        return self.stream.readline().strip() == self.token

    def stop(self) -> None:
        if self.process is None:
            return
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.process = None
