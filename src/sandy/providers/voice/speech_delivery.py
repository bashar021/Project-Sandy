"""Bounded local sentence delivery for Sandy's Phase 6A voice replies.

This module does not create model output or change conversation routing.  It
accepts already-authorized response text, splits it deterministically, and
overlaps single-worker TTS synthesis with ordered local playback.
"""

from __future__ import annotations

import queue
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterable
from typing import Callable, Protocol


_TERMINATORS = frozenset({".", "?", "!", "।", "॥"})
_ABBREVIATIONS = frozenset({
    "mr.", "mrs.", "ms.", "dr.", "prof.", "sr.", "jr.", "vs.",
    "etc.", "e.g.", "i.e.", "a.m.", "p.m.",
})


class SpeechDeliveryError(RuntimeError):
    """A local delivery failure that must not suppress the text response."""


@dataclass(frozen=True)
class SpeechJob:
    turn_id: str
    sequence_number: int
    text: str
    language: str


@dataclass(frozen=True)
class SpeechDeliveryResult:
    turn_id: str
    chunks_requested: int
    chunks_played: int
    errors: tuple[str, ...]
    started_monotonic: float
    first_tts_started_monotonic: float | None
    first_audio_ready_monotonic: float | None
    first_audio_playback_started_monotonic: float | None
    completed_monotonic: float


class Speaker(Protocol):
    def synthesize(self, text: str, *, turn_id: str | None = None, sequence_number: int | None = None) -> Path: ...
    def play_path(self, path: Path, *, cancel_event: threading.Event | None = None) -> bool: ...


class SentenceAssembler:
    """Incrementally converts text fragments into natural, bounded speech jobs."""

    def __init__(self, *, minimum_chunk_chars: int = 16, maximum_chunk_chars: int = 280) -> None:
        if minimum_chunk_chars < 1 or maximum_chunk_chars < minimum_chunk_chars:
            raise ValueError("invalid sentence chunk limits")
        self.minimum_chunk_chars = minimum_chunk_chars
        self.maximum_chunk_chars = maximum_chunk_chars
        self._buffer = ""

    def feed(self, fragment: str) -> tuple[str, ...]:
        if not isinstance(fragment, str) or not fragment:
            return ()
        self._buffer += fragment
        return self._emit(final=False)

    def flush(self) -> tuple[str, ...]:
        return self._emit(final=True)

    def _emit(self, *, final: bool) -> tuple[str, ...]:
        emitted: list[str] = []
        while self._buffer:
            cut = self._next_sentence_end()
            if cut is None:
                cut = self._overflow_cut()
            if cut is None:
                break
            candidate = self._buffer[:cut].strip()
            if len(candidate) < self.minimum_chunk_chars and not final:
                break
            self._buffer = self._buffer[cut:].lstrip()
            if candidate:
                emitted.append(candidate)
        if final:
            remainder = self._buffer.strip()
            self._buffer = ""
            if remainder:
                while len(remainder) > self.maximum_chunk_chars:
                    cut = self._safe_word_cut(remainder, self.maximum_chunk_chars)
                    emitted.append(remainder[:cut].strip())
                    remainder = remainder[cut:].lstrip()
                if remainder:
                    emitted.append(remainder)
        return tuple(emitted)

    def _next_sentence_end(self) -> int | None:
        for index, char in enumerate(self._buffer):
            if char not in _TERMINATORS or not self._is_sentence_end(index):
                continue
            # Keep an immediately adjacent closing quote/bracket in the same
            # spoken chunk without changing the original text.
            end = index + 1
            while end < len(self._buffer) and self._buffer[end] in '"”’)]}':
                end += 1
            if end == len(self._buffer) or self._buffer[end].isspace():
                return end
        return None

    def _is_sentence_end(self, index: int) -> bool:
        char = self._buffer[index]
        if char != ".":
            return True
        before = self._buffer[: index + 1]
        lowered = before.casefold().rstrip()
        if any(lowered.endswith(item) for item in _ABBREVIATIONS):
            return False
        if index > 0 and index + 1 < len(self._buffer):
            if self._buffer[index - 1].isdigit() and self._buffer[index + 1].isdigit():
                return False
        # Initials such as "A. Smith" are not sentence endings.
        if re.search(r"(?:^|\s)[a-zA-Z]\.$", before):
            return False
        return True

    def _overflow_cut(self) -> int | None:
        if len(self._buffer) <= self.maximum_chunk_chars:
            return None
        return self._safe_word_cut(self._buffer, self.maximum_chunk_chars)

    @staticmethod
    def _safe_word_cut(value: str, maximum: int) -> int:
        space = value.rfind(" ", 1, maximum + 1)
        return space if space > 0 else maximum


class SentenceSpeechCoordinator:
    """Bounded three-stage pipeline: assembly -> TTS -> ordered playback."""

    _QUEUE_CAPACITY = 2
    _STOP = object()

    def __init__(
        self,
        speaker: Speaker,
        *,
        assembler_factory: Callable[[], SentenceAssembler] = SentenceAssembler,
    ) -> None:
        self.speaker = speaker
        self.assembler_factory = assembler_factory
        self._cancelled_turns: set[str] = set()
        self._active_cancellations: dict[str, threading.Event] = {}
        self._cancel_lock = threading.Lock()

    def cancel(self, turn_id: str) -> None:
        with self._cancel_lock:
            self._cancelled_turns.add(turn_id)
            active = self._active_cancellations.get(turn_id)
            if active is not None:
                active.set()

    def deliver(
        self,
        turn_id: str,
        text: str,
        *,
        on_event: Callable[[str], None] | None = None,
    ) -> SpeechDeliveryResult:
        """Deliver ordered chunks while keeping text ownership outside this class.

        This method waits for this turn's audio to finish so a subsequent
        microphone turn cannot overlap old speech.  Internally, TTS generation
        and playback overlap through bounded queues.
        """
        return self.deliver_fragments(turn_id, (text,), on_event=on_event)

    def deliver_fragments(
        self,
        turn_id: str,
        fragments: Iterable[str],
        *,
        on_event: Callable[[str], None] | None = None,
    ) -> SpeechDeliveryResult:
        """Deliver a trusted incremental text stream in speech order.

        ``fragments`` may block while a future safe model-stream adapter yields
        tokens.  The feeder is deliberately independent of TTS and playback,
        so a complete sentence can be spoken before later fragments arrive.
        The CLI currently supplies one already-authorized completed response;
        this method does *not* make a buffered model provider stream.
        """
        started = time.perf_counter()
        assembler = self.assembler_factory()

        tts_jobs: queue.Queue[SpeechJob | object] = queue.Queue(maxsize=self._QUEUE_CAPACITY)
        audio_jobs: queue.Queue[tuple[SpeechJob, Path] | object] = queue.Queue(maxsize=self._QUEUE_CAPACITY)
        cancelled = threading.Event()
        with self._cancel_lock:
            self._active_cancellations[turn_id] = cancelled
        errors: list[str] = []
        timings: dict[str, float] = {}
        chunks_played = [0]
        chunks_requested = [0]

        def mark(event: str) -> None:
            if event in timings:
                return
            timings[event] = time.perf_counter()
            if on_event is not None:
                try:
                    on_event(event)
                except Exception:
                    # Diagnostics must never affect spoken-response delivery.
                    pass

        def is_cancelled() -> bool:
            with self._cancel_lock:
                was_cancelled = turn_id in self._cancelled_turns
            return cancelled.is_set() or was_cancelled

        def put(target: queue.Queue, item: object) -> bool:
            while not is_cancelled():
                try:
                    target.put(item, timeout=0.05)
                    return True
                except queue.Full:
                    continue
            return False

        def feeder() -> None:
            sequence = 0
            try:
                for fragment in fragments:
                    for chunk in assembler.feed(fragment):
                        sequence += 1
                        chunks_requested[0] += 1
                        mark("first_sentence_ready")
                        if not put(tts_jobs, SpeechJob(turn_id, sequence, chunk, self._language(chunk))):
                            return
                for chunk in assembler.flush():
                    sequence += 1
                    chunks_requested[0] += 1
                    mark("first_sentence_ready")
                    if not put(tts_jobs, SpeechJob(turn_id, sequence, chunk, self._language(chunk))):
                        return
            except Exception:
                errors.append("fragment_stream_failed")
                cancelled.set()
            finally:
                put(tts_jobs, self._STOP)

        def synthesizer() -> None:
            while not is_cancelled():
                try:
                    job = tts_jobs.get(timeout=0.05)
                except queue.Empty:
                    continue
                if job is self._STOP:
                    put(audio_jobs, self._STOP)
                    return
                assert isinstance(job, SpeechJob)
                mark("first_tts_started")
                try:
                    path = self.speaker.synthesize(job.text, turn_id=job.turn_id, sequence_number=job.sequence_number)
                except Exception:
                    errors.append(f"tts_failed:{job.sequence_number}")
                    cancelled.set()
                    put(audio_jobs, self._STOP)
                    return
                if is_cancelled():
                    path.unlink(missing_ok=True)
                    put(audio_jobs, self._STOP)
                    return
                mark("first_audio_ready")
                if not put(audio_jobs, (job, path)):
                    path.unlink(missing_ok=True)
                    return

        def player() -> None:
            expected = 1
            while True:
                try:
                    item = audio_jobs.get(timeout=0.05)
                except queue.Empty:
                    if is_cancelled():
                        return
                    continue
                if item is self._STOP:
                    return
                job, path = item
                if is_cancelled() or job.sequence_number != expected:
                    path.unlink(missing_ok=True)
                    cancelled.set()
                    return
                mark("first_playback_started")
                try:
                    completed = self.speaker.play_path(path, cancel_event=cancelled)
                except Exception:
                    errors.append(f"playback_failed:{job.sequence_number}")
                    cancelled.set()
                    return
                if not completed:
                    cancelled.set()
                    return
                chunks_played[0] += 1
                expected += 1

        threads = [
            threading.Thread(target=feeder, name=f"sandy-voice-feed-{turn_id}", daemon=True),
            threading.Thread(target=synthesizer, name=f"sandy-voice-tts-{turn_id}", daemon=True),
            threading.Thread(target=player, name=f"sandy-voice-play-{turn_id}", daemon=True),
        ]
        try:
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            # A cancelled turn can leave already-generated chunks behind the
            # playback cursor.  They must never leak into a later voice turn
            # or remain as temporary artifacts.
            while True:
                try:
                    leftover = audio_jobs.get_nowait()
                except queue.Empty:
                    break
                if isinstance(leftover, tuple):
                    _, path = leftover
                    path.unlink(missing_ok=True)
            mark("playback_completed")
            return SpeechDeliveryResult(
                turn_id, chunks_requested[0], chunks_played[0], tuple(errors), started,
                timings.get("first_tts_started"), timings.get("first_audio_ready"),
                timings.get("first_playback_started"), time.perf_counter(),
            )
        finally:
            with self._cancel_lock:
                self._active_cancellations.pop(turn_id, None)
                self._cancelled_turns.discard(turn_id)

    @staticmethod
    def _language(text: str) -> str:
        return "hi" if any("\u0900" <= char <= "\u097f" for char in text) else "en"
