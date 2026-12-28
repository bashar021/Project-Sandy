from __future__ import annotations

import threading
import time
from pathlib import Path

from src.sandy.providers.voice.speech_delivery import SentenceAssembler, SentenceSpeechCoordinator


def test_sentence_assembler_handles_fragmented_english_hindi_and_hinglish() -> None:
    assembler = SentenceAssembler(minimum_chunk_chars=1)
    assert assembler.feed("Hello, how are") == ()
    assert assembler.feed(" you? मैं ठीक") == ("Hello, how are you?",)
    assert assembler.feed(" हूँ। Kya scene hai") == ("मैं ठीक हूँ।",)
    assert assembler.feed("!") == ("Kya scene hai!",)
    assert assembler.flush() == ()


def test_sentence_assembler_preserves_decimal_and_abbreviation() -> None:
    assembler = SentenceAssembler(minimum_chunk_chars=1)
    assert assembler.feed("Dr. Rao paid 3.14 rupees. Next sentence.") == (
        "Dr. Rao paid 3.14 rupees.", "Next sentence.",
    )


def test_sentence_assembler_flushes_and_bounds_long_unpunctuated_text() -> None:
    assembler = SentenceAssembler(minimum_chunk_chars=1, maximum_chunk_chars=12)
    assert assembler.feed("one two three four five") == ("one two", "three four")
    assert assembler.flush() == ("five",)


class _FakeSpeaker:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.synthesized: list[tuple[str, int, str]] = []
        self.played: list[tuple[str, int]] = []
        self.first_playback = threading.Event()
        self.second_synthesized_before_first_playback_finishes = False

    def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path:
        assert turn_id is not None and sequence_number is not None
        if sequence_number == 2:
            assert self.first_playback.wait(timeout=1)
        self.synthesized.append((turn_id, sequence_number, text))
        if sequence_number == 2 and self.first_playback.is_set():
            self.second_synthesized_before_first_playback_finishes = True
        path = self.root / f"sandy-tts-{turn_id}-{sequence_number}.wav"
        path.write_bytes(b"RIFF")
        return path

    def play_path(self, path: Path, *, cancel_event: threading.Event | None = None) -> bool:
        sequence = int(path.stem.rsplit("-", 1)[1])
        self.played.append((path.stem, sequence))
        if sequence == 1:
            self.first_playback.set()
            time.sleep(0.08)
        path.unlink(missing_ok=True)
        return not (cancel_event and cancel_event.is_set())


def test_delivery_overlaps_later_synthesis_with_ordered_playback(tmp_path: Path) -> None:
    speaker = _FakeSpeaker(tmp_path)
    result = SentenceSpeechCoordinator(speaker).deliver("turn-1", "First complete sentence. Second complete sentence.")
    assert result.errors == ()
    assert result.chunks_requested == result.chunks_played == 2
    assert [sequence for _, sequence in speaker.played] == [1, 2]
    assert speaker.second_synthesized_before_first_playback_finishes is True
    assert list(tmp_path.glob("*.wav")) == []


def test_delivery_failure_keeps_cleanup_and_reports_error(tmp_path: Path) -> None:
    class FailingSpeaker(_FakeSpeaker):
        def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path:
            raise RuntimeError("unavailable")

    result = SentenceSpeechCoordinator(FailingSpeaker(tmp_path)).deliver("turn-2", "A complete response.")
    assert result.chunks_played == 0
    assert result.errors == ("tts_failed:1",)
    assert list(tmp_path.glob("*.wav")) == []


def test_delivery_recovers_on_the_next_turn_after_tts_failure(tmp_path: Path) -> None:
    class FailsOnceSpeaker(_FakeSpeaker):
        def __init__(self, root: Path) -> None:
            super().__init__(root)
            self.fail_once = True

        def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path:
            if self.fail_once:
                self.fail_once = False
                raise RuntimeError("transient worker failure")
            return super().synthesize(text, turn_id=turn_id, sequence_number=sequence_number)

    speaker = FailsOnceSpeaker(tmp_path)
    coordinator = SentenceSpeechCoordinator(speaker)
    failed = coordinator.deliver("turn-failed", "First response.")
    recovered = coordinator.deliver("turn-recovered", "Second response.")

    assert failed.errors == ("tts_failed:1",)
    assert recovered.errors == ()
    assert recovered.chunks_requested == recovered.chunks_played == 1
    assert list(tmp_path.glob("*.wav")) == []


def test_cancelling_turn_prevents_stale_audio_and_cleans_artifacts(tmp_path: Path) -> None:
    class CancellableSpeaker(_FakeSpeaker):
        def play_path(self, path: Path, *, cancel_event: threading.Event | None = None) -> bool:
            self.first_playback.set()
            while not (cancel_event and cancel_event.is_set()):
                time.sleep(0.01)
            path.unlink(missing_ok=True)
            return False

    speaker = CancellableSpeaker(tmp_path)
    coordinator = SentenceSpeechCoordinator(speaker)
    completed: list = []
    thread = threading.Thread(
        target=lambda: completed.append(coordinator.deliver("turn-cancel", "First sentence. Second sentence.")),
    )
    thread.start()
    assert speaker.first_playback.wait(timeout=1)
    coordinator.cancel("turn-cancel")
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert completed[0].chunks_played == 0
    assert list(tmp_path.glob("*.wav")) == []


def test_incremental_fragments_play_before_slow_model_completes(tmp_path: Path) -> None:
    """The delivery component can overlap a safe future token stream.

    The production model path is still deliberately buffered; this test proves
    the bounded assembler/TTS/playback pipeline itself does not require model
    completion before speaking the first complete sentence.
    """
    class TimedSpeaker(_FakeSpeaker):
        def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path:
            # Sentence one arrives at 0.5 seconds; a one-second local TTS
            # synthesis makes its WAV available at approximately 1.5 seconds.
            time.sleep(1.0)
            return super().synthesize(text, turn_id=turn_id, sequence_number=sequence_number)

    started = time.perf_counter()
    events: dict[str, float] = {}

    def mark(event: str) -> None:
        events.setdefault(event, time.perf_counter() - started)

    def slow_model_fragments():
        time.sleep(0.5)
        yield "First safe sentence. "
        time.sleep(4.5)
        yield "The completed model response arrives at five seconds."

    speaker = TimedSpeaker(tmp_path)
    result = SentenceSpeechCoordinator(speaker).deliver_fragments(
        "turn-stream", slow_model_fragments(), on_event=mark
    )

    assert result.chunks_requested == result.chunks_played == 2
    assert events["first_sentence_ready"] >= 0.45
    assert events["first_audio_ready"] >= 1.4
    assert events["first_playback_started"] < 5.0
    assert [sequence for _, sequence in speaker.played] == [1, 2]
