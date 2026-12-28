"""Provider-neutral audio and speech observation boundary for Phase 4."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Callable, Protocol
from uuid import uuid4

from .domains import ContextDomain, ContextDomainService, DomainObservation


class AudioError(ValueError):
    pass


class AudioLifecycle(StrEnum):
    AVAILABLE = "available"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    PERMISSION_DENIED = "permission_denied"
    PERMISSION_REVOKED = "permission_revoked"
    FAILED = "failed"


class SpeechInterpretation(StrEnum):
    TRANSCRIPT = "transcript"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class AudioArtifact:
    artifact_id: str
    source_device: str
    source_type: str
    started_at: str
    ended_at: str
    format: str
    provider: str
    provenance: dict[str, str]


@dataclass(frozen=True)
class SpeakerCandidate:
    candidate: str
    confidence: float | None = None
    verified: bool = False

    def __post_init__(self) -> None:
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            raise AudioError("speaker confidence must be between 0 and 1")
        if self.verified:
            raise AudioError("speaker identity verification is outside Phase 4")


@dataclass(frozen=True)
class TranscriptionObservation:
    observation_id: str
    source_artifact_id: str
    transcript: str | None
    interpretation: SpeechInterpretation
    confidence: float | None
    language: str | None
    started_at: str
    ended_at: str
    transcribed_at: str
    provider: str
    speaker_candidate: SpeakerCandidate | None
    ambient_possible: bool
    provenance: dict[str, str]

    def __post_init__(self) -> None:
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            raise AudioError("transcription confidence must be between 0 and 1")
        if self.interpretation == SpeechInterpretation.TRANSCRIPT and not self.transcript:
            raise AudioError("transcript interpretation requires transcript text")
        if self.interpretation != SpeechInterpretation.TRANSCRIPT and self.transcript is not None:
            raise AudioError("unknown or unsupported speech cannot contain invented transcript text")


class AudioSourceProvider(Protocol):
    provider_id: str

    def lifecycle(self) -> AudioLifecycle: ...
    def capture(self) -> AudioArtifact: ...


class SpeechProvider(Protocol):
    provider_id: str

    def transcribe(self, artifact: AudioArtifact) -> TranscriptionObservation: ...


class AudioProviderRouter:
    def __init__(self) -> None:
        self.sources: dict[str, AudioSourceProvider] = {}
        self.speech: dict[str, SpeechProvider] = {}

    def register_source(self, provider: AudioSourceProvider) -> None:
        self.sources[provider.provider_id] = provider

    def register_speech(self, provider: SpeechProvider) -> None:
        self.speech[provider.provider_id] = provider


class AudioObservationService:
    def __init__(self, router: AudioProviderRouter, domains: ContextDomainService) -> None:
        self.router = router
        self.domains = domains

    def accept(self, observation: TranscriptionObservation, *, scope: str) -> TranscriptionObservation:
        self.domains.record(
            source_id=observation.provider,
            event=DomainObservation(
                domain=ContextDomain.AUDIO,
                subject=f"audio:{observation.source_artifact_id}",
                predicate="transcription_observation",
                value={
                    "transcript": observation.transcript,
                    "interpretation": observation.interpretation.value,
                    "confidence": observation.confidence,
                    "speaker_candidate": observation.speaker_candidate.candidate if observation.speaker_candidate else None,
                    "speaker_verified": False,
                    "ambient_possible": observation.ambient_possible,
                    "source_artifact_id": observation.source_artifact_id,
                },
                observed_at=observation.started_at,
                scope=scope,
                confidence=observation.confidence or 0.0,
                provenance=observation.provenance,
            ),
        )
        return observation

    def capture_and_transcribe(
        self,
        source_id: str,
        speech_provider_id: str,
        *,
        scope: str,
        on_stage: Callable[[str], None] | None = None,
    ) -> TranscriptionObservation:
        source = self.router.sources.get(source_id)
        speech = self.router.speech.get(speech_provider_id)
        if source is None or speech is None:
            raise AudioError("audio source or speech provider is unavailable")
        lifecycle = source.lifecycle()
        if lifecycle != AudioLifecycle.AVAILABLE:
            raise AudioError(f"audio source unavailable: {lifecycle.value}")
        artifact = source.capture()
        try:
            if on_stage is not None:
                on_stage("transcribing")
            observation = speech.transcribe(artifact)
            return self.accept(observation, scope=scope)
        finally:
            # Bounded live-audio artifacts are transient by default.  Other
            # providers need not expose cleanup(), so keep the protocol
            # backwards compatible while honoring it where it exists.
            cleanup = getattr(source, "cleanup", None)
            if callable(cleanup):
                cleanup(artifact)
