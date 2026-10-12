#!/usr/bin/env python3
"""Local continuous PCM playback helper for Sandy's framed PCM protocol."""

from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib


MAGIC = b"SPCM"
VERSION = 1
HEADER = struct.Struct("!4sBB64sI64sIHHII")
MAX_RECORD = 96_000 + HEADER.size


def _read_exact(length: int) -> bytes | None:
    data = bytearray()
    stream = sys.stdin.buffer
    while len(data) < length:
        part = stream.read(length - len(data))
        if not part:
            return None
        data.extend(part)
    return bytes(data)


def _text(raw: bytes) -> str:
    return raw.rstrip(b"\0").decode("ascii", "strict")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--turn-id", required=True)
    parser.add_argument("--epoch", type=int, required=True)
    args = parser.parse_args()
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    try:
        import sounddevice as sd
    except Exception:
        print('{"status":"error","reason":"pcm_output_runtime_unavailable"}', flush=True)
        return 2
    try:
        stream = sd.RawOutputStream(samplerate=24_000, channels=1, dtype="float32")
        stream.start()
    except Exception:
        print('{"status":"error","reason":"pcm_output_device_unavailable"}', flush=True)
        return 2
    print('{"status":"ready"}', flush=True)
    expected = 1
    try:
        while True:
            raw_length = _read_exact(4)
            if raw_length is None:
                return 0
            size = struct.unpack("!I", raw_length)[0]
            if size < HEADER.size or size > MAX_RECORD:
                return 3
            raw = _read_exact(size)
            if raw is None:
                return 3
            magic, version, _flags, turn, epoch, _fragment, sequence, rate, channels, fmt, checksum = HEADER.unpack(raw[:HEADER.size])
            payload = raw[HEADER.size:]
            if (
                magic != MAGIC or version != VERSION or _text(turn) != args.turn_id
                or epoch != args.epoch or sequence != expected or rate != 24_000
                or channels != 1 or fmt != 1 or zlib.crc32(payload) & 0xFFFFFFFF != checksum
            ):
                return 3
            stream.write(payload)
            expected += 1
    finally:
        try:
            # At EOF all submitted frames have already been handed to the
            # device. Abort the stream during teardown so a driver that does
            # not acknowledge drain cannot hold the Sandy conversation open.
            stream.abort()
            stream.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
