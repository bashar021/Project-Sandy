from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.sandy.cognition.context.acquisition import AcquisitionResult
from src.sandy.cognition.context.devices import AdapterResultStatus, CaptureSession, CaptureSessionState, DeviceDescriptor, DeviceType
from src.sandy.providers.voice.local import LocalVoiceError, VoiceDeviceService, WhisperCppSpeechProvider


class _Inventory:
    def __init__(self, devices): self.devices = devices
    def snapshot(self, _):
        from src.sandy.cognition.context.devices import AdapterResult
        return AdapterResult(AdapterResultStatus.OK, "ok", tuple(self.devices))


class _Preferences:
    def __init__(self): self.value = None
    def get(self, _): return self.value
    def set(self, _principal, kind, ids):
        from src.sandy.cognition.context.device_manager import DevicePreference
        self.value = DevicePreference(kind, ids, 1)
        return self.value


def test_voice_device_service_uses_system_default_then_persists_exact_choice():
    first = DeviceDescriptor("mic-a", DeviceType.MICROPHONE, "mac", display_name="Built-in", preferred=True)
    second = DeviceDescriptor("mic-b", DeviceType.MICROPHONE, "mac", display_name="USB")
    service = VoiceDeviceService(_Inventory((first, second)), _Preferences())
    assert service.selected_device_id() == "mic-a"
    assert service.select("user-primary", "mic-b").device_id == "mic-b"
    assert service.selected_device_id() == "mic-b"


class _Source:
    def __init__(self, artifact: Path): self.artifact = artifact
    def path_for(self, _): return self.artifact


def test_whisper_provider_returns_unknown_for_empty_local_transcript(tmp_path: Path):
    artifact = tmp_path / "voice.wav"; artifact.write_bytes(b"RIFF")
    executable = tmp_path / "whisper"; executable.write_text("", encoding="utf-8"); executable.chmod(0o700)
    model = tmp_path / "model.bin"; model.write_bytes(b"model")
    class Done:
        returncode = 0; stdout = "   "
    provider = WhisperCppSpeechProvider(_Source(artifact), executable=executable, model_path=model, runner=lambda *args, **kwargs: Done())
    from src.sandy.cognition.context.audio import AudioArtifact, SpeechInterpretation
    now = datetime.now(timezone.utc).isoformat()
    result = provider.transcribe(AudioArtifact("a", "mic", "microphone", now, now, "wav", "source", {}))
    assert result.interpretation is SpeechInterpretation.UNKNOWN
    assert result.transcript is None


@pytest.mark.parametrize("ambient", ["[thunder]", "[Birds chirping]", "[bubble]"])
def test_whisper_provider_rejects_ambient_sound_labels(tmp_path: Path, ambient: str):
    artifact = tmp_path / "voice.wav"; artifact.write_bytes(b"RIFF")
    executable = tmp_path / "whisper"; executable.write_text("", encoding="utf-8"); executable.chmod(0o700)
    model = tmp_path / "model.bin"; model.write_bytes(b"model")

    class Done:
        returncode = 0; stdout = ambient

    calls = []
    provider = WhisperCppSpeechProvider(
        _Source(artifact), executable=executable, model_path=model,
        runner=lambda *args, **kwargs: (calls.append(args[0]) or Done()),
    )
    from src.sandy.cognition.context.audio import AudioArtifact, SpeechInterpretation
    now = datetime.now(timezone.utc).isoformat()
    result = provider.transcribe(AudioArtifact("a", "mic", "microphone", now, now, "wav", "source", {}))
    assert result.interpretation is SpeechInterpretation.UNKNOWN
    assert result.transcript is None
    assert calls and "-nf" in calls[0] and "-sns" in calls[0] and "-tp" in calls[0]


def test_whisper_provider_fails_closed_when_runtime_is_missing(tmp_path: Path):
    provider = WhisperCppSpeechProvider(_Source(tmp_path / "missing.wav"), executable=tmp_path / "missing", model_path=tmp_path / "model")
    now = datetime.now(timezone.utc).isoformat()
    from src.sandy.cognition.context.audio import AudioArtifact
    with pytest.raises(LocalVoiceError, match="runtime"):
        provider.transcribe(AudioArtifact("a", "mic", "microphone", now, now, "wav", "source", {}))
