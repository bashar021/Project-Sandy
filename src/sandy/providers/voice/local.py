"""Bounded local macOS microphone and whisper.cpp speech providers.

This module owns no permission or device-selection authority.  It composes the
existing Phase 4 acquisition gateway, selected-device preference store, and
native macOS adapter into a short-lived push-to-talk source.
"""

from __future__ import annotations

import os
import json
import select
import subprocess
import tempfile
import threading
import time
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from uuid import uuid4

from src.sandy.cognition.context.acquisition import AcquisitionMode, AcquisitionRequest, SensorAcquisitionService
from src.sandy.cognition.context.audio import (
    AudioArtifact,
    AudioError,
    AudioLifecycle,
    SpeechInterpretation,
    SpeakerCandidate,
    TranscriptionObservation,
)
from src.sandy.cognition.context.device_manager import DeviceInventoryService, DevicePreferenceStore
from src.sandy.cognition.context.devices import AdapterResultStatus, DeviceDescriptor, DeviceSelectionPolicy, DeviceType
from src.sandy.providers.platforms.macos import MacOSPlatformAdapter
from src.sandy.providers.platforms.macos_helper import MacOSHelperError


class LocalVoiceError(AudioError):
    """A safe, user-facing local-voice failure."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VoiceDeviceService:
    """Selection facade over the existing authenticated device preferences."""

    def __init__(self, inventory: DeviceInventoryService, preferences: DevicePreferenceStore) -> None:
        self.inventory = inventory
        self.preferences = preferences

    def microphones(self) -> tuple[DeviceDescriptor, ...]:
        result = self.inventory.snapshot(DeviceType.MICROPHONE)
        if result.status != AdapterResultStatus.OK:
            raise LocalVoiceError("microphone discovery is unavailable")
        return result.devices

    def selected_device_id(self) -> str | None:
        preference = self.preferences.get(DeviceType.MICROPHONE)
        if preference is not None and preference.device_ids:
            return preference.device_ids[0]
        devices = self.microphones()
        defaults = [item for item in devices if item.preferred or bool(item.properties.get("is_default"))]
        if len(defaults) == 1:
            return defaults[0].device_id
        if len(devices) == 1:
            return devices[0].device_id
        return None

    def select(self, principal_id: str, device_id: str) -> DeviceDescriptor:
        device = next((item for item in self.microphones() if item.device_id == device_id), None)
        if device is None:
            raise LocalVoiceError("requested microphone is unavailable")
        self.preferences.set(principal_id, DeviceType.MICROPHONE, (device_id,))
        return device


class BoundedMacOSMicrophoneSource:
    """An exact-device source which can record only a five-second WAV artifact."""

    provider_id = "macos.local.microphone"

    def __init__(
        self,
        *,
        adapter: MacOSPlatformAdapter,
        acquisition: SensorAcquisitionService,
        devices: VoiceDeviceService,
        principal_id: str = "user-primary",
        scope: str = "user-primary",
        duration_seconds: int = 5,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 1 <= duration_seconds <= adapter.max_local_voice_capture_seconds:
            raise ValueError("local voice duration must be between 1 and 5 seconds")
        self.adapter = adapter
        self.acquisition = acquisition
        self.devices = devices
        self.principal_id = principal_id
        self.scope = scope
        self.duration_seconds = duration_seconds
        self._sleep = sleeper
        self._artifact_paths: dict[str, Path] = {}

    def lifecycle(self) -> AudioLifecycle:
        device_id = self.devices.selected_device_id()
        if device_id is None:
            return AudioLifecycle.UNAVAILABLE
        state = self.adapter.os_authorization("audio.capture", (device_id,))
        states = {
            "granted": AudioLifecycle.AVAILABLE,
            "denied": AudioLifecycle.PERMISSION_DENIED,
            "restricted": AudioLifecycle.PERMISSION_DENIED,
            "undetermined": AudioLifecycle.UNKNOWN,
        }
        return states.get(state.value, AudioLifecycle.UNAVAILABLE)

    def capture(self) -> AudioArtifact:
        device_id = self.devices.selected_device_id()
        if device_id is None:
            raise LocalVoiceError("choose a microphone before using push-to-talk")
        request = AcquisitionRequest(
            principal_id=self.principal_id,
            conversation_id="local-voice",
            capability="audio.capture",
            purpose="explicit local push-to-talk voice turn",
            device_type=DeviceType.MICROPHONE,
            selection=DeviceSelectionPolicy(DeviceType.MICROPHONE, preferred_device_id=device_id),
            mode=AcquisitionMode.AUDIO_SAMPLE,
            max_duration_seconds=self.duration_seconds,
            context_scope=self.scope,
            freshness_seconds=self.duration_seconds + 5,
        )
        started = self.acquisition.start(request)
        if started.status != AdapterResultStatus.OK or started.session is None:
            raise LocalVoiceError(started.reason)
        session = started.session
        started_at = _now()
        try:
            self.adapter.capture_microphone(session.session_id, duration_seconds=self.duration_seconds)
            deadline = time.monotonic() + self.duration_seconds + 3
            result = self.acquisition.status(session.session_id)
            while result.session is not None and result.session.state.value == "active" and time.monotonic() < deadline:
                self._sleep(0.05)
                result = self.acquisition.status(session.session_id)
            if result.status != AdapterResultStatus.OK or result.session is None or result.session.state.value != "stopped":
                raise LocalVoiceError(result.reason)
            native = self.adapter.completed_operation(session.session_id)
            artifact_raw = native.payload.get("artifact_path") if native is not None else None
            if not isinstance(artifact_raw, str):
                raise LocalVoiceError("microphone capture returned no validated audio artifact")
            path = Path(artifact_raw)
            if path.suffix.lower() != ".wav" or not path.is_file() or path.stat().st_size == 0:
                self._safe_unlink(path)
                raise LocalVoiceError("microphone capture returned an invalid audio artifact")
            artifact_id = f"audio-{uuid4().hex}"
            self._artifact_paths[artifact_id] = path
            ended_at = _now()
            return AudioArtifact(
                artifact_id=artifact_id,
                source_device=device_id,
                source_type="microphone",
                started_at=started_at,
                ended_at=ended_at,
                format="wav",
                provider=self.provider_id,
                provenance={"session_id": session.session_id, "capture_mode": "push_to_talk", "retention": "delete_after_transcription"},
            )
        except Exception:
            self.acquisition.cancel(session.session_id)
            raise

    def path_for(self, artifact: AudioArtifact) -> Path:
        path = self._artifact_paths.get(artifact.artifact_id)
        if path is None:
            raise LocalVoiceError("audio artifact is no longer available")
        return path

    def cleanup(self, artifact: AudioArtifact) -> None:
        path = self._artifact_paths.pop(artifact.artifact_id, None)
        if path is not None:
            self._safe_unlink(path)

    @staticmethod
    def _safe_unlink(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


class WhisperCppSpeechProvider:
    """Local whisper.cpp adapter; it never treats a transcript as authority."""

    provider_id = "whisper.cpp.local"

    def __init__(
        self,
        source: BoundedMacOSMicrophoneSource,
        *,
        executable: Path,
        model_path: Path,
        runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self.source = source
        self.executable = Path(executable)
        self.model_path = Path(model_path)
        self._run = runner

    def available(self) -> bool:
        return self.executable.is_file() and os.access(self.executable, os.X_OK) and self.model_path.is_file()

    def transcribe(self, artifact: AudioArtifact) -> TranscriptionObservation:
        if not self.available():
            raise LocalVoiceError("local whisper.cpp runtime or multilingual model is unavailable")
        path = self.source.path_for(artifact)
        try:
            completed = self._run(
                [
                    str(self.executable), "-m", str(self.model_path), "-f", str(path),
                    "-l", "auto", "-nt", "-np", "-nf", "-tp", "0", "-sns",
                ],
                check=False, capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LocalVoiceError("local speech transcription failed safely") from exc
        transcript = (completed.stdout or "").strip()
        now = _now()
        if completed.returncode != 0:
            raise LocalVoiceError("local speech transcription failed safely")
        if not transcript or self._is_non_speech(transcript):
            return TranscriptionObservation(
                observation_id=f"transcription-{uuid4().hex}", source_artifact_id=artifact.artifact_id,
                transcript=None, interpretation=SpeechInterpretation.UNKNOWN, confidence=None, language=None,
                started_at=artifact.started_at, ended_at=artifact.ended_at, transcribed_at=now,
                provider=self.provider_id, speaker_candidate=None, ambient_possible=True,
                provenance={"artifact_id": artifact.artifact_id, "engine": "whisper.cpp", "reason": "empty_or_unintelligible"},
            )
        return TranscriptionObservation(
            observation_id=f"transcription-{uuid4().hex}", source_artifact_id=artifact.artifact_id,
            transcript=transcript, interpretation=SpeechInterpretation.TRANSCRIPT, confidence=None, language=None,
            started_at=artifact.started_at, ended_at=artifact.ended_at, transcribed_at=now,
            provider=self.provider_id, speaker_candidate=SpeakerCandidate("local_push_to_talk", confidence=None), ambient_possible=True,
            provenance={"artifact_id": artifact.artifact_id, "engine": "whisper.cpp", "mode": "local"},
        )

    @staticmethod
    def _is_non_speech(transcript: str) -> bool:
        """Reject Whisper's ambient-sound labels as conversational input.

        Whisper can produce labels such as ``[thunder]`` or ``[Birds chirping]``
        for a noisy five-second capture.  Those are observations of sound, not
        a user utterance, and must not enter Sandy's conversation pipeline.
        """
        normalized = transcript.strip().casefold()
        if normalized in {"[blank_audio]", "[silence]", "[music]", "[noise]"}:
            return True
        return bool(re.fullmatch(r"\[[^\[\]]{1,120}\]", normalized))


class LocalChatterboxSpeaker:
    """Local-only Chatterbox Multilingual playback through its own runtime.

    Keeps a single long-lived worker subprocess alive so the ML model is loaded
    only once.  Each synthesis request sends JSON over stdin and reads the
    result from stdout without reloading the model.

    The package uses a dedicated Python environment because its native ML
    dependencies need not be installed in Sandy's main application runtime.
    No model output or speech text is sent to a network service.
    """

    provider_id = "chatterbox.multilingual.local"

    # How long to wait for the worker to load the model on first start.
    _WORKER_READY_TIMEOUT = 120.0
    # How long to wait for a single synthesis response.
    _SYNTHESIS_TIMEOUT = 120.0

    def __init__(self, *, project_root: Path) -> None:
        self.project_root = Path(project_root)
        self.python = self.project_root / "runtime" / "voice" / "chatterbox-venv" / "bin" / "python"
        self.script = self.project_root / "scripts" / "sandy_chatterbox_tts.py"
        self.cache_root = self.project_root / "runtime" / "voice" / "huggingface"
        self.ready_marker = self.cache_root / "chatterbox-multilingual-ready.json"
        self._worker: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return (
            self.python.is_file()
            and os.access(self.python, os.X_OK)
            and self.script.is_file()
            and self.ready_marker.is_file()
        )

    @staticmethod
    def _language(text: str) -> str:
        # Hindi written in Devanagari is unambiguous. Roman-script Hinglish is
        # intentionally treated as English rather than falsely claiming
        # Hindi-language synthesis.
        return "hi" if any("\u0900" <= char <= "\u097f" for char in text) else "en"

    def _env(self) -> dict[str, str]:
        return {
            **os.environ,
            "HF_HOME": str(self.cache_root),
            "HUGGINGFACE_HUB_CACHE": str(self.cache_root / "hub"),
        }

    def _ensure_worker(self) -> subprocess.Popen[str]:
        """Return the running worker, starting it if needed."""
        if self._worker is not None and self._worker.poll() is None:
            return self._worker
        # Start a new persistent worker process.
        try:
            proc = subprocess.Popen(
                [str(self.python), str(self.script)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                env=self._env(),
            )
        except OSError as exc:
            raise LocalVoiceError("local spoken response failed safely") from exc
        # Do not use a bare readline here: a wedged model load would otherwise
        # ignore the nominal timeout and freeze the CLI indefinitely.
        try:
            message = self._read_message(proc, time.monotonic() + self._WORKER_READY_TIMEOUT)
            if message is not None and message.get("status") == "ready":
                self._worker = proc
                return proc
        finally:
            if self._worker is not proc and proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        raise LocalVoiceError("local spoken response failed safely")

    @staticmethod
    def _read_message(worker: subprocess.Popen[str], deadline: float) -> dict[str, object] | None:
        """Read one JSON protocol message without a blocking-pipe hang.

        A third-party model dependency can still write a startup notice to
        stdout.  Ignore non-protocol lines until the deadline rather than
        mistaking that noise for a failed worker startup.
        """
        if worker.stdout is None:
            return None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            readable, _, _ = select.select([worker.stdout], [], [], remaining)
            if not readable:
                return None
            line = worker.stdout.readline()
            if not line:
                return None
            try:
                message = json.loads(line.strip())
            except json.JSONDecodeError:
                continue
            if isinstance(message, dict):
                return message

    def warm(self) -> None:
        """Load the local model once for the current supervised CLI session."""
        if not self.available():
            return
        with self._lock:
            self._ensure_worker()

    def synthesize(
        self,
        text: str,
        *,
        turn_id: str | None = None,
        sequence_number: int | None = None,
    ) -> Path:
        """Run TTS synthesis via the persistent worker and return the WAV path.

        The caller owns the returned file and must delete it when done.
        Raises LocalVoiceError on any failure.
        """
        text = text.strip()
        if not text:
            raise LocalVoiceError("nothing to synthesize")
        if len(text) > 4000:
            raise LocalVoiceError("spoken response exceeds the local voice size limit")
        if not self.available():
            raise LocalVoiceError("local Chatterbox Multilingual model is not initialized")

        descriptor, raw_path = tempfile.mkstemp(prefix="sandy-tts-", suffix=".wav", dir="/tmp")
        os.close(descriptor)
        output = Path(raw_path)
        output.unlink(missing_ok=True)

        with self._lock:
            try:
                worker = self._ensure_worker()
                request = json.dumps({
                    "text": text,
                    "language": self._language(text),
                    "output_path": str(output),
                    "turn_id": turn_id,
                    "sequence_number": sequence_number,
                })
                if worker.stdin is None or worker.stdout is None:
                    raise LocalVoiceError("local spoken response failed safely")
                worker.stdin.write(request + "\n")
                worker.stdin.flush()
                msg = self._read_message(worker, time.monotonic() + self._SYNTHESIS_TIMEOUT)
                if msg is None:
                    # Timeout means no response was observed, not confirmed
                    # worker termination.  Retire it so later turns cannot
                    # inherit an indeterminate JSON protocol state.
                    self._worker = None
                    if worker.poll() is None:
                        worker.terminate()
                    raise LocalVoiceError("local spoken response failed safely")
                if msg.get("status") == "ok":
                    if msg.get("turn_id") != turn_id or msg.get("sequence_number") != sequence_number:
                        self._safe_unlink(output)
                        raise LocalVoiceError("local spoken response failed safely")
                    if not output.is_file() or output.stat().st_size == 0:
                        self._safe_unlink(output)
                        raise LocalVoiceError("local spoken response failed safely")
                    return output
                self._safe_unlink(output)
                raise LocalVoiceError("local spoken response failed safely")
            except LocalVoiceError:
                self._safe_unlink(output)
                raise
            except Exception as exc:
                self._safe_unlink(output)
                raise LocalVoiceError("local spoken response failed safely") from exc

    def play_path(self, path: Path, *, cancel_event: threading.Event | None = None) -> bool:
        """Play a WAV file produced by synthesize() and delete it afterwards."""
        playback: subprocess.Popen[str] | None = None
        try:
            playback = subprocess.Popen(
                ["/usr/bin/afplay", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            deadline = time.monotonic() + 120
            while playback.poll() is None and time.monotonic() < deadline:
                if cancel_event is not None and cancel_event.is_set():
                    playback.terminate()
                    try:
                        playback.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        playback.kill()
                        playback.wait(timeout=2)
                    return False
                time.sleep(0.02)
            if playback.poll() is None:
                playback.terminate()
                raise LocalVoiceError("local spoken response failed safely")
            if playback.returncode != 0:
                raise LocalVoiceError("local audio playback failed safely")
            return True
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LocalVoiceError("local spoken response failed safely") from exc
        finally:
            self._safe_unlink(path)

    def speak(self, text: str) -> None:
        """Synthesize and immediately play text (blocking, sequential)."""
        if not text.strip():
            return
        path = self.synthesize(text)
        self.play_path(path)

    def shutdown(self) -> None:
        """Terminate the persistent worker if it is running."""
        with self._lock:
            if self._worker is not None:
                if self._worker.poll() is None:
                    self._worker.terminate()
                    try:
                        self._worker.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self._worker.kill()
                        self._worker.wait(timeout=2)
                self._worker = None

    @staticmethod
    def _safe_unlink(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
