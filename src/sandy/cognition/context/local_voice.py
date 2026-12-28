"""Phase 6A local push-to-talk orchestration over existing audio contracts."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from src.sandy.cognition.context.audio import AudioError, AudioObservationService, SpeechInterpretation, TranscriptionObservation
from src.sandy.cognition.interaction.voice_trust import VoiceInteractionTrust, VoiceTranscript


@dataclass(frozen=True)
class LocalVoiceTurn:
    observation: TranscriptionObservation
    transcript: VoiceTranscript


class LocalVoiceService:
    """Push-to-talk only; capture/transcription providers remain pluggable."""
    def __init__(self, audio: AudioObservationService) -> None:
        self.audio = audio

    def push_to_talk(
        self,
        source_id: str,
        speech_provider_id: str,
        *,
        scope: str,
        authenticated_user_gesture: bool = False,
        on_stage: Callable[[str], None] | None = None,
    ) -> LocalVoiceTurn:
        # Provider identity is registered as an untrusted observation source;
        # it never conveys user or execution authority.
        self.audio.domains.observations.register_source(
            source_id=speech_provider_id,
            source_kind="speech_provider",
            scope=scope,
            trust_profile="untrusted",
            metadata={"mode": "push_to_talk"},
        )
        observation = self.audio.capture_and_transcribe(
            source_id,
            speech_provider_id,
            scope=scope,
            on_stage=on_stage,
        )
        if observation.interpretation is not SpeechInterpretation.TRANSCRIPT or not observation.transcript:
            raise AudioError("speech provider returned no usable transcript")
        # A physical, locally registered push-to-talk gesture is the ingress
        # authentication factor; audio content alone never supplies it.  All
        # other callers remain untrusted observed content.
        transcript = VoiceTranscript(
            text=observation.transcript,
            trust=(
                VoiceInteractionTrust.VERIFIED_USER
                if authenticated_user_gesture
                else VoiceInteractionTrust.UNKNOWN
            ),
            speaker_candidate=observation.speaker_candidate.candidate if observation.speaker_candidate else None,
            speaker_confidence=observation.speaker_candidate.confidence if observation.speaker_candidate else None,
            transcription_confidence=observation.confidence,
            source_id=observation.source_artifact_id,
            provenance={
                **observation.provenance,
                "mode": "push_to_talk",
                "authenticated_user_gesture": authenticated_user_gesture,
            },
        )
        return LocalVoiceTurn(observation, transcript)
