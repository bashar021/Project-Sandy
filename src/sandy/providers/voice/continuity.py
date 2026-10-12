"""Deterministic speech-continuity state machine.

The controller is presentation state only.  It cannot authorize text, create
conversation records, or request a new model generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from time import monotonic


class SpeechContinuityState(StrEnum):
    IDLE = "idle"
    PRIMED = "primed"
    PLAYING = "playing"
    TEMPORARY_SLOWDOWN = "temporary_slowdown"
    DRAINING = "draining"
    TEXT_ONLY = "text_only"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SpeechContinuityError(ValueError):
    pass


@dataclass(frozen=True)
class SpeechContinuityConfig:
    low_watermark_seconds: float = 0.25
    high_watermark_seconds: float = 0.75
    slowdown_grace_seconds: float = 1.5


@dataclass(frozen=True)
class SpeechContinuityEvent:
    previous: SpeechContinuityState
    current: SpeechContinuityState
    reason: str


class SpeechContinuityController:
    """Owns bounded degradation decisions for one spoken turn."""

    def __init__(self, *, config: SpeechContinuityConfig | None = None) -> None:
        self.config = config or SpeechContinuityConfig()
        if not (0 < self.config.low_watermark_seconds <= self.config.high_watermark_seconds):
            raise SpeechContinuityError("invalid speech queue watermarks")
        self.state = SpeechContinuityState.IDLE
        self._slowdown_started: float | None = None

    def prime(self) -> SpeechContinuityEvent:
        return self._transition({SpeechContinuityState.IDLE}, SpeechContinuityState.PRIMED, "authorized_fragment")

    def playback_started(self) -> SpeechContinuityEvent:
        return self._transition({SpeechContinuityState.PRIMED, SpeechContinuityState.TEMPORARY_SLOWDOWN}, SpeechContinuityState.PLAYING, "pcm_or_audio_started")

    def observe_queue(self, queued_seconds: float, *, now: float | None = None) -> SpeechContinuityEvent | None:
        if self.state not in {SpeechContinuityState.PLAYING, SpeechContinuityState.TEMPORARY_SLOWDOWN}:
            return None
        current = monotonic() if now is None else now
        if queued_seconds >= self.config.high_watermark_seconds and self.state is SpeechContinuityState.TEMPORARY_SLOWDOWN:
            self._slowdown_started = None
            return self._transition({SpeechContinuityState.TEMPORARY_SLOWDOWN}, SpeechContinuityState.PLAYING, "queue_refilled")
        if queued_seconds >= self.config.low_watermark_seconds:
            return None
        if self.state is SpeechContinuityState.PLAYING:
            self._slowdown_started = current
            return self._transition({SpeechContinuityState.PLAYING}, SpeechContinuityState.TEMPORARY_SLOWDOWN, "queue_below_low_watermark")
        if self._slowdown_started is not None and current - self._slowdown_started >= self.config.slowdown_grace_seconds:
            return self._transition({SpeechContinuityState.TEMPORARY_SLOWDOWN}, SpeechContinuityState.DRAINING, "slowdown_grace_expired")
        return None

    def active_phrase_finished(self) -> SpeechContinuityEvent | None:
        if self.state is SpeechContinuityState.DRAINING:
            return self._transition({SpeechContinuityState.DRAINING}, SpeechContinuityState.TEXT_ONLY, "active_phrase_finished")
        return None

    def worker_or_device_failed(self, reason: str) -> SpeechContinuityEvent:
        return self._transition(
            {SpeechContinuityState.PRIMED, SpeechContinuityState.PLAYING, SpeechContinuityState.TEMPORARY_SLOWDOWN, SpeechContinuityState.DRAINING},
            SpeechContinuityState.TEXT_ONLY,
            f"worker_or_device_failed:{reason}",
        )

    def cancel(self, reason: str) -> SpeechContinuityEvent:
        if self.state in {SpeechContinuityState.CANCELLED, SpeechContinuityState.IDLE, SpeechContinuityState.TEXT_ONLY}:
            previous = self.state
            self.state = SpeechContinuityState.CANCELLED
            return SpeechContinuityEvent(previous, self.state, f"cancelled:{reason}")
        return self._transition(
            {SpeechContinuityState.PRIMED, SpeechContinuityState.PLAYING, SpeechContinuityState.TEMPORARY_SLOWDOWN, SpeechContinuityState.DRAINING},
            SpeechContinuityState.CANCELLED,
            f"cancelled:{reason}",
        )

    def complete(self) -> SpeechContinuityEvent:
        allowed = {SpeechContinuityState.PRIMED, SpeechContinuityState.PLAYING, SpeechContinuityState.TEXT_ONLY, SpeechContinuityState.CANCELLED}
        return self._transition(allowed, SpeechContinuityState.IDLE, "turn_complete")

    def _transition(self, allowed: set[SpeechContinuityState], target: SpeechContinuityState, reason: str) -> SpeechContinuityEvent:
        if self.state not in allowed:
            raise SpeechContinuityError(f"invalid SCC transition from {self.state} to {target}")
        previous = self.state
        self.state = target
        return SpeechContinuityEvent(previous, target, reason)
