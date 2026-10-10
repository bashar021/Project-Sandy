from datetime import datetime, timezone

from src.sandy.cognition.context.audio import AudioArtifact, AudioLifecycle, AudioObservationService, AudioProviderRouter, SpeechInterpretation, TranscriptionObservation
from src.sandy.cognition.context.local_voice import LocalVoiceService
from src.sandy.cognition.interaction.voice_trust import VoiceInteractionTrust

class Source:
    provider_id = "local-mic"
    def lifecycle(self): return AudioLifecycle.AVAILABLE
    def capture(self):
        now = datetime.now(timezone.utc).isoformat()
        return AudioArtifact("artifact", "mic-1", "microphone", now, now, "caf", self.provider_id, {"session_id":"s"})
class Speech:
    provider_id = "speech"
    def transcribe(self, artifact):
        now = datetime.now(timezone.utc).isoformat()
        return TranscriptionObservation("obs", artifact.artifact_id, "hello Sandy", SpeechInterpretation.TRANSCRIPT, .9, "en", now, now, now, self.provider_id, None, False, {"artifact_id":artifact.artifact_id})
def test_push_to_talk_preserves_provenance_but_is_not_authoritative(kernel):
    router = AudioProviderRouter(); router.register_source(Source()); router.register_speech(Speech())
    turn = LocalVoiceService(AudioObservationService(router, kernel.context_domains)).push_to_talk("local-mic", "speech", scope="user-primary")
    assert turn.transcript.trust is VoiceInteractionTrust.UNKNOWN
    assert turn.transcript.provenance["mode"] == "push_to_talk"
