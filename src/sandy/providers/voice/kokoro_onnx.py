"""Local Kokoro-ONNX spoken-response adapter.

The ONNX runtime and model are isolated under ``runtime/voice``.  Sandy's
main environment never imports the model package; the worker communicates over
sanitized JSON lines and produces temporary WAV artifacts for the existing
bounded playback coordinator.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import tempfile
import threading
import time
import base64
from pathlib import Path

from src.sandy.cognition.context.audio import AudioError
from .pcm import PcmFlags, PcmFrame
from .pcm_player import LocalContinuousPcmPlayer


class KokoroVoiceError(RuntimeError):
    pass


class LocalKokoroSpeaker:
    provider_id = "kokoro.onnx.local"
    _READY_TIMEOUT = 60.0
    _SYNTHESIS_TIMEOUT = 120.0
    _DEFAULT_STREAM_IDLE_TIMEOUT = 8.0

    def __init__(self, *, project_root: Path) -> None:
        root = Path(project_root)
        self.project_root = root
        self.python = root / "runtime" / "voice" / "kokoro-venv" / "bin" / "python"
        self.script = root / "scripts" / "sandy_kokoro_onnx_tts.py"
        self.model = root / "runtime" / "voice" / "kokoro-models" / "onnx" / "model_quantized.onnx"
        self.voices = root / "runtime" / "voice" / "kokoro-models" / "voices-v1.0.bin"
        try:
            configured_idle = float(os.environ.get("SANDY_KOKORO_STREAM_IDLE_TIMEOUT", "8"))
        except ValueError:
            configured_idle = self._DEFAULT_STREAM_IDLE_TIMEOUT
        self.stream_idle_timeout = min(max(configured_idle, 1.0), 30.0)
        self._worker: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return all((self.python, self.script, self.model, self.voices)) and all(
            path.is_file() for path in (self.python, self.script, self.model, self.voices)
        ) and os.access(self.python, os.X_OK)

    def warm(self) -> None:
        if self.available():
            with self._lock:
                self._ensure_worker()

    def _ensure_worker(self) -> subprocess.Popen[str]:
        if self._worker is not None and self._worker.poll() is None:
            return self._worker
        if not self.available():
            raise KokoroVoiceError("local Kokoro runtime or model is unavailable")
        try:
            worker = subprocess.Popen(
                [str(self.python), str(self.script), str(self.model), str(self.voices)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1,
            )
        except OSError as exc:
            raise KokoroVoiceError("local Kokoro worker failed to start") from exc
        response = self._read(worker, time.monotonic() + self._READY_TIMEOUT)
        if not response or response.get("status") != "ready":
            self._stop(worker)
            raise KokoroVoiceError("local Kokoro worker did not become ready")
        self._worker = worker
        return worker

    def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path:
        text = text.strip()
        if not text or len(text) > 4000:
            raise AudioError("spoken response has invalid length")
        output = Path(tempfile.mktemp(prefix="sandy-tts-", suffix=".wav", dir="/tmp"))
        with self._lock:
            try:
                worker = self._ensure_worker()
                if worker.stdin is None:
                    raise KokoroVoiceError("local Kokoro worker input unavailable")
                worker.stdin.write(json.dumps({
                    "text": text, "output_path": str(output),
                    "turn_id": turn_id, "sequence_number": sequence_number,
                }) + "\n")
                worker.stdin.flush()
                response = self._read(worker, time.monotonic() + self._SYNTHESIS_TIMEOUT)
                if not response or response.get("status") != "ok":
                    raise KokoroVoiceError("local Kokoro synthesis failed safely")
                if response.get("turn_id") != turn_id or response.get("sequence_number") != sequence_number:
                    raise KokoroVoiceError("local Kokoro response identity mismatch")
                if not output.is_file() or output.stat().st_size == 0:
                    raise KokoroVoiceError("local Kokoro produced no audio artifact")
                return output
            except Exception:
                output.unlink(missing_ok=True)
                raise

    def stream_pcm(self, text: str, *, turn_id: str, epoch: int, fragment_id: str):
        """Yield validated PCM frames from Kokoro's local stream."""
        text = text.strip()
        if not text or len(text) > 4000:
            raise AudioError("spoken response has invalid length")
        with self._lock:
            worker = self._ensure_worker()
            if worker.stdin is None:
                raise KokoroVoiceError("local Kokoro worker input unavailable")
            worker.stdin.write(json.dumps({
                "operation": "stream", "text": text, "turn_id": turn_id,
                "epoch": epoch, "fragment_id": fragment_id,
            }) + "\n")
            worker.stdin.flush()
        expected = 1
        while True:
            response = self._read(worker, time.monotonic() + self.stream_idle_timeout)
            if not response:
                raise KokoroVoiceError("local Kokoro stream idle timeout")
            if response.get("status") == "eos":
                return
            if response.get("status") == "error":
                raise KokoroVoiceError("local Kokoro stream failed safely")
            if response.get("status") != "pcm":
                raise KokoroVoiceError("local Kokoro stream protocol failed")
            try:
                payload = base64.b64decode(str(response["payload_b64"]), validate=True)
                frame = PcmFrame(
                    turn_id=str(response["turn_id"]), epoch=int(response["epoch"]),
                    fragment_id=str(response["fragment_id"]), sequence=int(response["sequence"]),
                    sample_rate=int(response["sample_rate"]), channels=1,
                    sample_format=1, payload=payload, flags=PcmFlags.NONE,
                )
            except (KeyError, ValueError, TypeError) as exc:
                raise KokoroVoiceError("local Kokoro PCM frame invalid") from exc
            if (
                frame.turn_id != turn_id or frame.epoch != epoch
                or frame.fragment_id != fragment_id or frame.sequence != expected
            ):
                raise KokoroVoiceError("local Kokoro PCM identity mismatch")
            expected += 1
            yield frame

    def stream_response(self, fragments, *, turn_id: str, epoch: int = 1, on_event=None) -> bool:
        """Play authorized text fragments through one continuous PCM session."""
        player = LocalContinuousPcmPlayer(project_root=self.project_root, turn_id=turn_id, epoch=epoch)
        try:
            player.start()
            if on_event:
                on_event("first_pcm_player_started")
            for ordinal, fragment in enumerate(fragments, start=1):
                fragment_id = f"{turn_id}-fragment-{ordinal}"
                for frame in self.stream_pcm(fragment, turn_id=turn_id, epoch=epoch, fragment_id=fragment_id):
                    player.submit(frame)
                    if on_event:
                        on_event("pcm_frame_submitted")
            player.finish()
            if on_event:
                on_event("continuous_playback_finished")
            return True
        except Exception:
            player.cancel()
            # A stalled worker may still hold the model coroutine open. Do
            # not reuse it for the next voice turn; terminate it and let the
            # next request start a clean worker.
            self._restart_worker()
            return False

    def _restart_worker(self) -> None:
        with self._lock:
            worker, self._worker = self._worker, None
            if worker is not None:
                self._stop(worker)

    def play_path(self, path: Path, *, cancel_event: threading.Event | None = None) -> bool:
        playback: subprocess.Popen[str] | None = None
        try:
            playback = subprocess.Popen(["/usr/bin/afplay", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.monotonic() + 120
            while playback.poll() is None and time.monotonic() < deadline:
                if cancel_event is not None and cancel_event.is_set():
                    playback.terminate()
                    playback.wait(timeout=3)
                    return False
                time.sleep(0.02)
            if playback.poll() is None:
                playback.terminate()
                raise KokoroVoiceError("local Kokoro playback timed out")
            if playback.returncode != 0:
                raise KokoroVoiceError("local audio playback failed")
            return True
        finally:
            path.unlink(missing_ok=True)

    def shutdown(self) -> None:
        with self._lock:
            worker, self._worker = self._worker, None
            if worker is not None:
                self._stop(worker)

    @staticmethod
    def _read(worker: subprocess.Popen[str], deadline: float) -> dict[str, object] | None:
        if worker.stdout is None:
            return None
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if not select.select([worker.stdout], [], [], remaining)[0]:
                return None
            line = worker.stdout.readline()
            if not line:
                return None
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
        return None

    @staticmethod
    def _stop(worker: subprocess.Popen[str]) -> None:
        if worker.poll() is None:
            worker.terminate()
            try:
                worker.wait(timeout=3)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(timeout=3)
