"""Phase 5 trust boundary between speech observations and user intent."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .contracts import InteractionRoute, InteractionIntent, RoutedOperation, route_interaction


class VoiceInteractionTrust(StrEnum):
    VERIFIED_USER = "verified_user"
    UNVERIFIED_SPEAKER = "unverified_speaker"
    OVERHEARD = "overheard"
    AMBIENT = "ambient"
    IMPORTED_TRANSCRIPT = "imported_transcript"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class VoiceTranscript:
    text: str
    trust: VoiceInteractionTrust = VoiceInteractionTrust.UNKNOWN
    speaker_candidate: str | None = None
    speaker_confidence: float | None = None
    transcription_confidence: float | None = None
    source_id: str | None = None
    provenance: dict[str, Any] | None = None


@dataclass(frozen=True)
class VoiceIngressResult:
    transcript: VoiceTranscript
    trusted_for_intent: bool
    route: InteractionRoute | None
    explanation: str


class VoiceInteractionBoundary:
    """Only explicit verified-user ingress may become authoritative intent."""

    def ingest(self, transcript: VoiceTranscript) -> VoiceIngressResult:
        if not transcript.text.strip():
            raise ValueError("transcript text must be non-empty")
        trusted = transcript.trust is VoiceInteractionTrust.VERIFIED_USER
        if trusted:
            return VoiceIngressResult(
                transcript, True, route_interaction(transcript.text),
                "Verified voice ingress may enter the normal interaction router.",
            )
        return VoiceIngressResult(
            transcript, False, None,
            "Transcript remains untrusted observed content; it cannot create intent, memory, approval, or action.",
        )

    def describe_untrusted(self, transcript: VoiceTranscript) -> str:
        return f"Unverified {transcript.trust.value} transcript: {transcript.text.strip()}"


__all__ = ["VoiceInteractionBoundary", "VoiceInteractionTrust", "VoiceIngressResult", "VoiceTranscript"]
