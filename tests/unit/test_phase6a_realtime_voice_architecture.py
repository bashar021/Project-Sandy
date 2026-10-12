from __future__ import annotations

import pytest

from src.sandy.cognition.interaction.speech_authorization import (
    PreSpeechSafetyController,
    SpeechEligibility,
)
from src.sandy.cognition.orchestration.orchestrator import IntelligenceOrchestrator
from src.sandy.providers.models.messages import ModelMessage, ModelRole
from src.sandy.providers.models.responses import ModelResponse
from src.sandy.providers.models.streaming import ModelStreamEvent
from src.sandy.providers.voice.authorized_fragments import AcousticFragmentBuilder
from src.sandy.providers.voice.continuity import SpeechContinuityController, SpeechContinuityState
from src.sandy.providers.voice.kokoro_onnx import LocalKokoroSpeaker
from src.sandy.providers.voice.pcm import ContinuousPcmBuffer, PcmFrame, PcmProtocolError, decode_frame, encode_frame


def test_pssc_buffers_model_prefix_and_authorizes_only_final_validated_text() -> None:
    pssc = PreSpeechSafetyController("voice-turn-1")
    assert not pssc.authorize_model_prefix("unsafe early words").authorized
    rejected = pssc.authorize_final_response("answer", final_response_validated=False)
    assert not rejected.authorized
    decision = pssc.authorize_final_response("Safe final answer.", final_response_validated=True)
    assert decision.authorized and decision.unit is not None
    assert decision.unit.eligibility is SpeechEligibility.FINAL_VALIDATED
    pssc.revoke()
    assert not pssc.authorize_final_response("later", final_response_validated=True).authorized


def test_authorized_acoustic_fragments_preserve_identity_and_source_ranges() -> None:
    unit = PreSpeechSafetyController("voice-turn-2").authorize_final_response(
        "First complete sentence. Second complete sentence is deliberately longer.",
        final_response_validated=True,
    ).unit
    assert unit is not None
    fragments = AcousticFragmentBuilder(min_chars=12, max_chars=35).build(unit)
    assert len(fragments) >= 2
    assert [item.ordinal for item in fragments] == list(range(1, len(fragments) + 1))
    assert all(item.turn_id == unit.turn_id and item.unit_id == unit.unit_id for item in fragments)
    assert all(unit.text[item.source_start:item.source_end] == item.text for item in fragments)


def test_scc_sustained_slowdown_degrades_to_text_only_and_cancellation_wins() -> None:
    scc = SpeechContinuityController()
    scc.prime()
    scc.playback_started()
    assert scc.observe_queue(0.1, now=10.0).current is SpeechContinuityState.TEMPORARY_SLOWDOWN
    assert scc.observe_queue(0.1, now=12.0).current is SpeechContinuityState.DRAINING
    assert scc.active_phrase_finished().current is SpeechContinuityState.TEXT_ONLY
    cancelled = scc.cancel("user")
    assert cancelled.current is SpeechContinuityState.CANCELLED


def test_pcm_frame_round_trip_and_cancelled_epoch_barrier() -> None:
    frame = PcmFrame(
        turn_id="voice-turn-123", epoch=1, fragment_id="fragment-123", sequence=1,
        sample_rate=24_000, channels=1, sample_format=1, payload=b"\0" * 9600,
    )
    decoded = decode_frame(encode_frame(frame))
    assert decoded == frame
    buffer = ContinuousPcmBuffer("voice-turn-123", 1)
    buffer.enqueue(frame)
    assert buffer.queued_seconds == pytest.approx(0.1)
    buffer.cancel()
    with pytest.raises(PcmProtocolError, match="cancelled"):
        buffer.enqueue(frame)


def test_pcm_player_finish_has_bounded_drain_contract() -> None:
    import inspect
    from src.sandy.providers.voice.pcm_player import LocalContinuousPcmPlayer

    signature = inspect.signature(LocalContinuousPcmPlayer.finish)
    assert signature.parameters["timeout_seconds"].default == 10.0


def test_kokoro_onnx_is_the_only_configured_local_speaker(tmp_path) -> None:
    speaker = LocalKokoroSpeaker(project_root=tmp_path)
    assert speaker.provider_id == "kokoro.onnx.local"
    assert not speaker.available()


def test_kokoro_onnx_requires_local_runtime_and_assets(tmp_path) -> None:
    speaker = LocalKokoroSpeaker(project_root=tmp_path)
    with pytest.raises(Exception, match="Kokoro"):
        speaker.synthesize("hello")


def test_kokoro_stream_idle_timeout_is_bounded_and_configurable(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SANDY_KOKORO_STREAM_IDLE_TIMEOUT", "2.5")
    speaker = LocalKokoroSpeaker(project_root=tmp_path)
    assert speaker.stream_idle_timeout == 2.5

    monkeypatch.setenv("SANDY_KOKORO_STREAM_IDLE_TIMEOUT", "999")
    bounded = LocalKokoroSpeaker(project_root=tmp_path)
    assert bounded.stream_idle_timeout == 30.0


def test_kokoro_stream_response_restarts_worker_after_stall(tmp_path, monkeypatch) -> None:
    speaker = LocalKokoroSpeaker(project_root=tmp_path)
    calls = []

    class _Player:
        def __init__(self, **kwargs): pass
        def start(self): pass
        def finish(self): pass
        def cancel(self): pass
        def submit(self, frame): pass

    monkeypatch.setattr("src.sandy.providers.voice.kokoro_onnx.LocalContinuousPcmPlayer", _Player)
    monkeypatch.setattr(speaker, "stream_pcm", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("stall")))
    monkeypatch.setattr(speaker, "_restart_worker", lambda: calls.append("restart"))
    assert speaker.stream_response(("hello",), turn_id="turn-1") is False
    assert calls == ["restart"]


def test_kokoro_stream_response_has_project_root_for_pcm_player(tmp_path, monkeypatch) -> None:
    speaker = LocalKokoroSpeaker(project_root=tmp_path)
    calls = []

    class _Player:
        def __init__(self, **kwargs):
            calls.append(kwargs["project_root"])

        def start(self):
            pass

        def finish(self):
            pass

        def cancel(self):
            pass

        def submit(self, frame):
            pass

    monkeypatch.setattr("src.sandy.providers.voice.kokoro_onnx.LocalContinuousPcmPlayer", _Player)
    monkeypatch.setattr(speaker, "stream_pcm", lambda *args, **kwargs: iter(()))
    assert speaker.stream_response(("hello",), turn_id="turn-1") is True
    assert calls == [tmp_path]


class _StreamingModel:
    provider_name = "fake-stream"
    model_name = "fake-stream-model"

    def generate(self, messages, interaction_context=None):
        return ModelResponse(content="fallback", provider=self.provider_name, model=self.model_name)

    def generate_stream(self, messages, interaction_context=None):
        yield ModelStreamEvent("request-1", 1, "safe ", False)
        yield ModelStreamEvent("request-1", 2, "answer", False)
        yield ModelStreamEvent("request-1", 3, "", True, {"done_reason": "stop"})


def test_orchestrator_reconstructs_stream_before_any_final_pipeline(monkeypatch) -> None:
    monkeypatch.setenv("SANDY_OLLAMA_STREAMING", "1")
    result = IntelligenceOrchestrator(_StreamingModel())._generate_model(
        [ModelMessage(ModelRole.USER, "hello")], interaction_context=None,
    )
    assert result.content == "safe answer"
    assert result.metadata["streaming_transport"] is True
    assert result.finish_reason == "stop"
