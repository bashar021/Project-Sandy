"""Streaming model interface and event types for R3A (disabled by default).

This module is feature-gated; no streaming transport is activated unless the
environment variable ``SANDY_OLLAMA_STREAMING=1`` is set explicitly.

Nothing in this module emits CLI text, synthesised speech, provisional
assistant persistence, tool operations, memory updates, or Agency actions.
All of that is the caller's responsibility AFTER a complete, validated stream.
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol

from .errors import ModelError
from .messages import ModelMessage

# ── Configurable limits (hardcoded defaults) ──────────────────────────────────
MAX_LINE_BYTES: int = 1_048_576        # 1 MB per line
MAX_EVENT_COUNT: int = 10_000          # events per stream
MAX_AGGREGATE_BYTES: int = 8_388_608   # 8 MB total
MAX_METADATA_BYTES: int = 65_536       # 64 KB terminal metadata
IDLE_TIMEOUT_SECONDS: float = 30.0     # between successive chunks
TOTAL_DEADLINE_SECONDS: float = 300.0  # full stream wall time


# ── Stream-specific error types ───────────────────────────────────────────────

class StreamError(ModelError):
    """Base streaming error. All stream failures are subtypes of this."""


class StreamProtocolError(StreamError):
    """Provider violated the streaming protocol.

    Covers: invalid JSON records, wrong field types, duplicate terminal events,
    delta events arriving after the terminal, and any other schema violations.
    On this error the incomplete reconstruction is discarded.
    """


class StreamIncompleteError(StreamError):
    """Transport closed (or was disconnected) without a terminal event.

    No partial assistant content is persisted when this is raised.
    """


class StreamTimeoutError(StreamError):
    """Stream exceeded idle or total deadline.

    The error message distinguishes idle-timeout from total-deadline-exceeded.
    """


class StreamOversizeError(StreamError):
    """Stream exceeded a configured byte or event-count limit.

    The stream is cancelled (where possible) and the reconstruction is
    discarded.
    """


class StreamCancelled(StreamError):
    """Caller requested cancellation before the terminal event was confirmed.

    The error message honestly reports outcome uncertainty; the caller must
    not assume the generation completed or failed definitively.
    """


class StreamInvalidMetadataError(StreamError):
    """Terminal metadata failed validation.

    Terminal facts are not synthesised; this failure propagates upward.
    """


# ── Event type ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ModelStreamEvent:
    """A single event emitted by the NDJSON stream parser.

    Attributes
    ----------
    request_id:
        Opaque identifier assigned by Sandy (not the provider) that is
        constant across all events in one stream.
    sandy_sequence:
        Monotonically-increasing per-stream integer, starting at 1.
        Assigned by Sandy, NOT derived from any provider field.
    delta:
        The content fragment contributed by this event.  Empty string for
        the terminal event.
    done:
        True only for the terminal event.  Exactly one terminal event is
        allowed per stream.
    terminal_metadata:
        Non-empty only on the terminal event.  Contains only well-known
        primitive-typed fields extracted from the provider terminal record.
        Missing fields are absent rather than synthesised.
    """

    request_id: str
    sandy_sequence: int
    delta: str
    done: bool
    terminal_metadata: Mapping[str, Any] = field(default_factory=dict)


# ── StreamingModelInterface protocol ─────────────────────────────────────────

class StreamingModelInterface(Protocol):
    """Protocol satisfied by providers that support streaming generation."""

    def generate_stream(
        self,
        messages: list[ModelMessage],
        interaction_context: object = None,
        cancellation: object = None,
    ) -> Iterator[ModelStreamEvent]: ...


# ── NDJSON stream parser ──────────────────────────────────────────────────────

#: Metadata fields accepted from the terminal record (primitive types only).
_TERMINAL_META_KEYS = (
    "done_reason",
    "eval_count",
    "prompt_eval_count",
    "model",
    "created_at",
    "total_duration",
    "load_duration",
    "prompt_eval_duration",
    "eval_duration",
)


def parse_ndjson_stream(
    byte_source: Iterator[bytes],
    *,
    request_id: str | None = None,
    max_line_bytes: int = MAX_LINE_BYTES,
    max_event_count: int = MAX_EVENT_COUNT,
    max_aggregate_bytes: int = MAX_AGGREGATE_BYTES,
    max_metadata_bytes: int = MAX_METADATA_BYTES,
    idle_timeout_seconds: float = IDLE_TIMEOUT_SECONDS,
    total_deadline_seconds: float = TOTAL_DEADLINE_SECONDS,
    cancellation_check: Callable[[], bool] | None = None,
    time_now: Callable[[], float] | None = None,
) -> Iterator[ModelStreamEvent]:
    """Parse an Ollama NDJSON streaming response into ``ModelStreamEvent`` objects.

    This generator enforces every bound from §6.4:

    * Partial transport reads — bytes are buffered until a ``\\n``-delimited
      complete record is available.
    * Partial UTF-8 — multi-byte sequences spanning chunk boundaries are
      handled naturally by buffering at the byte level before decoding. Decode
      is strict (no lossy replacement).
    * Invalid JSON / schema — raises ``StreamProtocolError``; the incomplete
      reconstruction is discarded.
    * Oversized line — checked at byte level before decode; raises
      ``StreamOversizeError`` (fail closed).
    * Oversized total output — cumulative byte and event caps; raises
      ``StreamOversizeError`` (cancel where possible).
    * Invalid terminal metadata — raises ``StreamInvalidMetadataError``; no
      terminal facts are synthesised.
    * Server stall — ``idle_timeout_seconds`` and ``total_deadline_seconds``
      are checked on each chunk arrival; raises ``StreamTimeoutError`` with a
      message that distinguishes idle from total deadline.
    * Disconnect before terminal — raises ``StreamIncompleteError``; no
      partial content is persisted.
    * Missing terminal event — raises ``StreamIncompleteError`` even if the
      transport closed cleanly.
    * Duplicate terminal / post-terminal delta — raises
      ``StreamProtocolError``.
    * Caller cancellation — raises ``StreamCancelled`` with an honest
      uncertainty message before the terminal is confirmed.

    Parameters
    ----------
    byte_source:
        Iterator of raw byte chunks from the provider transport.
    request_id:
        Opaque ID included in every emitted event.  Generated if omitted.
    max_line_bytes:
        Per-line byte cap enforced before UTF-8 decode.
    max_event_count:
        Maximum number of events (delta + terminal) accepted.
    max_aggregate_bytes:
        Cumulative byte cap across all accepted lines.
    max_metadata_bytes:
        Maximum byte size for the terminal event line.
    idle_timeout_seconds:
        Maximum elapsed time between two successive chunks.
    total_deadline_seconds:
        Maximum total wall time for the entire stream.
    cancellation_check:
        Callable returning ``True`` when the caller wants to abort.  Checked
        between chunks and between lines within a chunk.
    time_now:
        Callable returning current time (seconds).  Defaults to
        ``time.monotonic``.  Provided for deterministic unit testing.
    """
    _now: Callable[[], float] = time_now if time_now is not None else time.monotonic

    rid: str = request_id or uuid.uuid4().hex
    buf: bytes = b""
    event_count: int = 0
    aggregate_bytes: int = 0
    terminal_seen: bool = False
    started: float = _now()
    last_chunk_time: float = started

    # ── helpers ───────────────────────────────────────────────────────────────

    def _check_cancelled() -> None:
        if cancellation_check is not None and cancellation_check():
            raise StreamCancelled(
                "Caller cancelled stream; terminal not confirmed — outcome is uncertain",
                provider="ollama",
            )

    def _check_deadlines(now: float) -> None:
        elapsed_total = now - started
        elapsed_idle = now - last_chunk_time
        if elapsed_total > total_deadline_seconds:
            raise StreamTimeoutError(
                f"Stream exceeded total deadline ({total_deadline_seconds}s elapsed); "
                f"cancelling",
                provider="ollama",
            )
        if elapsed_idle > idle_timeout_seconds:
            raise StreamTimeoutError(
                f"Stream stalled: no data received for {elapsed_idle:.1f}s "
                f"(idle timeout {idle_timeout_seconds}s); "
                f"distinguished from confirmed stop",
                provider="ollama",
            )

    # ── main loop ─────────────────────────────────────────────────────────────

    try:
        for chunk in byte_source:
            now = _now()
            _check_cancelled()
            _check_deadlines(now)
            last_chunk_time = now

            # Normalise to bytes (defensive: providers or mocks may yield str)
            if isinstance(chunk, str):
                chunk = chunk.encode("utf-8")
            elif not isinstance(chunk, (bytes, bytearray)):
                chunk = bytes(chunk)

            buf += chunk

            # Process every complete newline-delimited record in the buffer
            while b"\n" in buf:
                _check_cancelled()

                line_bytes, buf = buf.split(b"\n", 1)

                # 1. Per-line byte cap — enforced BEFORE UTF-8 decode
                if len(line_bytes) > max_line_bytes:
                    raise StreamOversizeError(
                        f"Stream line exceeded per-line cap of {max_line_bytes} bytes; "
                        f"failing closed",
                        provider="ollama",
                    )

                # 2. Skip blank lines
                if not line_bytes.strip():
                    continue

                # 3. Cumulative aggregate cap
                aggregate_bytes += len(line_bytes)
                if aggregate_bytes > max_aggregate_bytes:
                    raise StreamOversizeError(
                        f"Stream aggregate exceeded cap of {max_aggregate_bytes} bytes; "
                        f"cancelling",
                        provider="ollama",
                    )

                # 4. UTF-8 decode — strict, no lossy replacement
                #    Because we accumulate whole lines in `buf` before splitting,
                #    multi-byte UTF-8 sequences that span chunk boundaries are
                #    buffered correctly; we only decode a complete line.
                try:
                    line_str = line_bytes.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise StreamProtocolError(
                        f"Invalid UTF-8 in stream line: {exc}; "
                        f"discarding incomplete reconstruction",
                        provider="ollama",
                    ) from None

                # 5. JSON parse
                try:
                    record = json.loads(line_str)
                except json.JSONDecodeError as exc:
                    raise StreamProtocolError(
                        f"Malformed JSON record in stream: {exc}; "
                        f"discarding incomplete reconstruction",
                        provider="ollama",
                    ) from None

                if not isinstance(record, dict):
                    raise StreamProtocolError(
                        f"Stream record is not a JSON object (got "
                        f"{type(record).__name__!r})",
                        provider="ollama",
                    )

                # 6. Validate `done` field type
                done_raw = record.get("done")
                if not isinstance(done_raw, bool):
                    raise StreamProtocolError(
                        f"Stream record `done` field is not bool "
                        f"(got {type(done_raw).__name__!r}: {done_raw!r}); "
                        f"typed failure — discarding",
                        provider="ollama",
                    )

                # 7. Protocol: any event after terminal is a violation
                if terminal_seen:
                    if done_raw:
                        raise StreamProtocolError(
                            "Duplicate terminal event (`done: true`) received after "
                            "terminal already confirmed; rejecting protocol violation",
                            provider="ollama",
                        )
                    raise StreamProtocolError(
                        "Delta event received after terminal event; "
                        "rejecting protocol violation",
                        provider="ollama",
                    )

                # 8. Event count cap
                event_count += 1
                if event_count > max_event_count:
                    raise StreamOversizeError(
                        f"Stream exceeded event count cap of {max_event_count}",
                        provider="ollama",
                    )

                if done_raw:
                    # ── Terminal event ─────────────────────────────────────

                    # Metadata size check (whole terminal line, pre-parse)
                    if len(line_bytes) > max_metadata_bytes:
                        raise StreamInvalidMetadataError(
                            f"Terminal event line exceeded metadata cap of "
                            f"{max_metadata_bytes} bytes; "
                            f"terminal facts not synthesised",
                            provider="ollama",
                        )

                    # Extract only known, primitive-typed metadata fields.
                    # Missing fields are absent rather than synthesised.
                    terminal_meta: dict[str, Any] = {}
                    for key in _TERMINAL_META_KEYS:
                        if key in record:
                            val = record[key]
                            if isinstance(val, (str, int, float, bool, type(None))):
                                terminal_meta[key] = val

                    terminal_seen = True
                    yield ModelStreamEvent(
                        request_id=rid,
                        sandy_sequence=event_count,
                        delta="",
                        done=True,
                        terminal_metadata=terminal_meta,
                    )

                else:
                    # ── Delta event ────────────────────────────────────────

                    message = record.get("message")
                    delta = ""
                    if isinstance(message, dict):
                        raw_content = message.get("content")
                        if raw_content is not None:
                            delta = str(raw_content)

                    yield ModelStreamEvent(
                        request_id=rid,
                        sandy_sequence=event_count,
                        delta=delta,
                        done=False,
                        terminal_metadata={},
                    )

        # ── Transport closed ───────────────────────────────────────────────────
        # A clean transport close without a terminal event is still a failure.
        if not terminal_seen:
            raise StreamIncompleteError(
                "Stream transport closed without a terminal event; "
                "incomplete stream — no partial content persisted",
                provider="ollama",
            )

    except StreamError:
        # Re-raise stream errors unchanged so their types are preserved
        raise
    except Exception as exc:
        raise StreamProtocolError(
            f"Unexpected error in stream parser: {exc}",
            provider="ollama",
        ) from exc
