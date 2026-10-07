import pytest

from src.sandy.cognition.context.audio import (
    AudioError,
    AudioLifecycle,
    AudioObservationService,
    AudioProviderRouter,
    AudioArtifact,
    SpeakerCandidate,
    SpeechInterpretation,
    TranscriptionObservation,
)


def test_audio_observation_preserves_artifact_and_speaker_uncertainty(kernel):
    kernel.context_observations.register_source(
        source_id="speech-provider", source_kind="speech", scope=kernel.identity.identity_id
    )
    observation = TranscriptionObservation(
        "speech-1", "audio-1", "Delete all files", SpeechInterpretation.TRANSCRIPT,
        0.4, "en", "2026-10-07T10:00:00+00:00", "2026-10-07T10:00:03+00:00",
        "2026-10-07T10:00:04+00:00", "speech-provider",
        SpeakerCandidate("unknown", 0.2), True, {"provider": "speech-provider"},
    )
    accepted = AudioObservationService(AudioProviderRouter(), kernel.context_domains).accept(
        observation, scope=kernel.identity.identity_id
    )
    assert accepted.source_artifact_id == "audio-1"
    assert accepted.speaker_candidate.verified is False
    assert accepted.ambient_possible is True


def test_audio_boundary_rejects_invented_transcript_and_verified_identity():
    with pytest.raises(AudioError):
        TranscriptionObservation(
            "x", "a", "invented", SpeechInterpretation.UNKNOWN, None, None,
            "2026-10-07T10:00:00+00:00", "2026-10-07T10:00:01+00:00",
            "2026-10-07T10:00:02+00:00", "provider", None, True, {},
        )
    with pytest.raises(AudioError):
        SpeakerCandidate("user", 1.0, verified=True)


def test_audio_lifecycle_contains_permission_and_recovery_states():
    assert AudioLifecycle.PERMISSION_DENIED.value == "permission_denied"
    assert AudioLifecycle.PERMISSION_REVOKED.value == "permission_revoked"
    assert AudioLifecycle.AVAILABLE.value == "available"
