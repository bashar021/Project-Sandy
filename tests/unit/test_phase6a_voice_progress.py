from __future__ import annotations

from datetime import datetime, timezone

from src.sandy.cognition.context.audio import AudioArtifact, AudioLifecycle, AudioObservationService, AudioProviderRouter, SpeechInterpretation, TranscriptionObservation


class _Source:
    provider_id = "source"
    def lifecycle(self): return AudioLifecycle.AVAILABLE
    def capture(self):
        now = datetime.now(timezone.utc).isoformat()
        return AudioArtifact("artifact", "mic", "microphone", now, now, "wav", self.provider_id, {})


class _Speech:
    provider_id = "speech"
    def transcribe(self, artifact):
        now = datetime.now(timezone.utc).isoformat()
        return TranscriptionObservation("obs", artifact.artifact_id, "hello", SpeechInterpretation.TRANSCRIPT, None, "en", now, now, now, self.provider_id, None, True, {})


def test_audio_pipeline_reports_transcription_only_after_capture(kernel):
    router = AudioProviderRouter(); router.register_source(_Source()); router.register_speech(_Speech())
    kernel.context_observations.register_source(
        source_id="speech", source_kind="speech_provider", scope="user-primary", trust_profile="untrusted"
    )
    stages: list[str] = []
    AudioObservationService(router, kernel.context_domains).capture_and_transcribe(
        "source", "speech", scope="user-primary", on_stage=stages.append
    )
    assert stages == ["transcribing"]
