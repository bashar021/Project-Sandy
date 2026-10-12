"""Supervised local continuous PCM playback client."""

from __future__ import annotations

import json
import select
import subprocess
import time
from pathlib import Path

from .pcm import ContinuousPcmBuffer, PcmFrame, PcmProtocolError, encode_frame


class PcmPlaybackError(RuntimeError):
    pass


class LocalContinuousPcmPlayer:
    """Owns one bounded PCM playback process for a turn/epoch.

    It is the Kokoro streaming playback path. The helper is still bounded and
    supervised; unavailable audio output fails closed to text-only response.
    """

    def __init__(self, *, project_root: Path, turn_id: str, epoch: int) -> None:
        self.project_root = Path(project_root)
        self.turn_id = turn_id
        self.epoch = epoch
        self.python = self.project_root / "runtime" / "voice" / "kokoro-venv" / "bin" / "python"
        self.script = self.project_root / "scripts" / "sandy_pcm_player.py"
        self.buffer = ContinuousPcmBuffer(turn_id, epoch)
        self._process: subprocess.Popen[bytes] | None = None

    def available(self) -> bool:
        return self.python.is_file() and self.script.is_file()

    def start(self, *, timeout_seconds: float = 10.0) -> None:
        if self._process is not None and self._process.poll() is None:
            return
        if not self.available():
            raise PcmPlaybackError("local PCM playback runtime is unavailable")
        process = subprocess.Popen(
            [str(self.python), str(self.script), "--turn-id", self.turn_id, "--epoch", str(self.epoch)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        response = self._read_line(process, time.monotonic() + timeout_seconds)
        if response is None or response.get("status") != "ready":
            self._stop(process)
            raise PcmPlaybackError("local PCM player did not become ready")
        self._process = process

    def submit(self, frame: PcmFrame) -> None:
        self.start()
        self.buffer.enqueue(frame)
        process = self._process
        if process is None or process.stdin is None:
            raise PcmPlaybackError("local PCM player is unavailable")
        try:
            process.stdin.write(encode_frame(frame))
            process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            self.cancel()
            raise PcmPlaybackError("local PCM player failed safely") from exc
        # Frame ownership transfers to the helper only after a successful write.
        tuple(self.buffer.drain())

    def cancel(self) -> None:
        self.buffer.cancel()
        process, self._process = self._process, None
        if process is not None:
            self._stop(process)

    close = cancel

    def finish(self, *, timeout_seconds: float = 10.0) -> None:
        """Signal end-of-stream and wait for the player to drain."""
        process, self._process = self._process, None
        if process is None:
            return
        if process.stdin is not None:
            process.stdin.close()
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            self._stop(process)
            raise PcmPlaybackError("local PCM player did not drain safely") from exc

    @staticmethod
    def _read_line(process: subprocess.Popen[bytes], deadline: float) -> dict[str, object] | None:
        if process.stdout is None:
            return None
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
            return None
        raw = process.stdout.readline()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return parsed if isinstance(parsed, dict) else None

    @staticmethod
    def _stop(process: subprocess.Popen[bytes]) -> None:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
