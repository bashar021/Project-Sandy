"""Validated local PCM frame transport primitives.

These primitives provide bounded framed PCM transport and cancellation barriers.
They do not claim that Chatterbox synthesizes incremental waveform: current
Chatterbox WAV conversion is post-generation chunking and remains a fallback.
"""

from __future__ import annotations

import struct
import zlib
from collections import deque
from dataclasses import dataclass
from enum import IntFlag
from typing import Iterable


MAGIC = b"SPCM"
VERSION = 1
HEADER = struct.Struct("!4sBB64sI64sIHHII")
MAX_PAYLOAD_BYTES = 96_000  # at most one second of 24 kHz mono float32 PCM


class PcmProtocolError(ValueError):
    pass


class PcmFlags(IntFlag):
    NONE = 0
    END_OF_FRAGMENT = 1
    END_OF_STREAM = 2


@dataclass(frozen=True)
class PcmFrame:
    turn_id: str
    epoch: int
    fragment_id: str
    sequence: int
    sample_rate: int
    channels: int
    sample_format: int  # 1 = float32 little endian
    payload: bytes
    flags: PcmFlags = PcmFlags.NONE

    @property
    def duration_seconds(self) -> float:
        bytes_per_sample = 4 if self.sample_format == 1 else 0
        if bytes_per_sample == 0 or self.sample_rate <= 0 or self.channels <= 0:
            return 0.0
        return len(self.payload) / (self.sample_rate * self.channels * bytes_per_sample)


def _id_bytes(value: str) -> bytes:
    raw = value.encode("ascii", "strict")
    if len(raw) > 64:
        raise PcmProtocolError("PCM identifier exceeds protocol limit")
    return raw.ljust(64, b"\0")


def _id_text(value: bytes) -> str:
    return value.rstrip(b"\0").decode("ascii", "strict")


def encode_frame(frame: PcmFrame) -> bytes:
    _validate_frame(frame)
    checksum = zlib.crc32(frame.payload) & 0xFFFFFFFF
    header = HEADER.pack(
        MAGIC, VERSION, int(frame.flags), _id_bytes(frame.turn_id), frame.epoch,
        _id_bytes(frame.fragment_id), frame.sequence, frame.sample_rate,
        frame.channels, frame.sample_format, checksum,
    )
    return struct.pack("!I", len(header) + len(frame.payload)) + header + frame.payload


def decode_frame(record: bytes) -> PcmFrame:
    if len(record) < 4:
        raise PcmProtocolError("truncated frame length")
    declared = struct.unpack("!I", record[:4])[0]
    if declared != len(record) - 4 or declared < HEADER.size:
        raise PcmProtocolError("invalid frame length")
    magic, version, flags, turn, epoch, fragment, sequence, rate, channels, fmt, checksum = HEADER.unpack(record[4:4 + HEADER.size])
    payload = record[4 + HEADER.size:]
    if magic != MAGIC or version != VERSION:
        raise PcmProtocolError("unsupported PCM protocol")
    if zlib.crc32(payload) & 0xFFFFFFFF != checksum:
        raise PcmProtocolError("PCM payload checksum mismatch")
    frame = PcmFrame(_id_text(turn), epoch, _id_text(fragment), sequence, rate, channels, fmt, payload, PcmFlags(flags))
    _validate_frame(frame)
    return frame


def _validate_frame(frame: PcmFrame) -> None:
    if not frame.turn_id or not frame.fragment_id or frame.epoch < 1 or frame.sequence < 1:
        raise PcmProtocolError("invalid PCM identity")
    if frame.sample_rate != 24_000 or frame.channels != 1 or frame.sample_format != 1:
        raise PcmProtocolError("unsupported PCM format")
    if not frame.payload or len(frame.payload) > MAX_PAYLOAD_BYTES or len(frame.payload) % 4:
        raise PcmProtocolError("invalid PCM payload")


class ContinuousPcmBuffer:
    """Bounded application queue that rejects stale/cancelled PCM frames."""

    def __init__(self, turn_id: str, epoch: int, *, max_buffer_seconds: float = 1.0) -> None:
        self.turn_id = turn_id
        self.epoch = epoch
        self.max_buffer_seconds = max_buffer_seconds
        self._frames: deque[PcmFrame] = deque()
        self._queued_seconds = 0.0
        self._cancelled = False
        self._last_sequence = 0

    @property
    def queued_seconds(self) -> float:
        return self._queued_seconds

    def cancel(self) -> None:
        self._cancelled = True
        self._frames.clear()
        self._queued_seconds = 0.0

    def enqueue(self, frame: PcmFrame) -> None:
        _validate_frame(frame)
        if self._cancelled:
            raise PcmProtocolError("cancelled turn cannot accept PCM")
        if frame.turn_id != self.turn_id or frame.epoch != self.epoch:
            raise PcmProtocolError("stale PCM turn or epoch")
        if frame.sequence != self._last_sequence + 1:
            raise PcmProtocolError("out-of-order PCM frame")
        if self._queued_seconds + frame.duration_seconds > self.max_buffer_seconds:
            raise PcmProtocolError("PCM backpressure limit exceeded")
        self._frames.append(frame)
        self._last_sequence = frame.sequence
        self._queued_seconds += frame.duration_seconds

    def drain(self) -> Iterable[PcmFrame]:
        while self._frames:
            frame = self._frames.popleft()
            self._queued_seconds -= frame.duration_seconds
            yield frame
