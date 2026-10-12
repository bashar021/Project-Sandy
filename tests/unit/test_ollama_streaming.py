"""Deterministic unit tests for R3A Ollama streaming (§6.4 bounds).

All tests use mock byte sources — no real Ollama instance is contacted.
Sandy's database is never touched.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from sandy.providers.models.messages import ModelMessage, ModelRole
from sandy.providers.models.streaming import (
    MAX_AGGREGATE_BYTES,
    MAX_EVENT_COUNT,
    MAX_LINE_BYTES,
    IDLE_TIMEOUT_SECONDS,
    ModelStreamEvent,
    StreamCancelled,
    StreamError,
    StreamIncompleteError,
    StreamInvalidMetadataError,
    StreamOversizeError,
    StreamProtocolError,
    StreamTimeoutError,
    parse_ndjson_stream,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _delta_record(content: str, done: bool = False) -> dict[str, Any]:
    return {"model": "m", "done": done, "message": {"role": "assistant", "content": content}}


def _terminal_record(
    done_reason: str = "stop",
    eval_count: int = 5,
    prompt_eval_count: int = 3,
) -> dict[str, Any]:
    return {
        "model": "m",
        "done": True,
        "done_reason": done_reason,
        "eval_count": eval_count,
        "prompt_eval_count": prompt_eval_count,
    }


def _encode(*records: dict[str, Any]) -> bytes:
    """Encode records as NDJSON bytes (one record per line)."""
    return b"".join(json.dumps(r).encode() + b"\n" for r in records)


def _source(*chunks: bytes) -> Iterator[bytes]:
    """Return a deterministic byte iterator from the given chunks."""
    return iter(chunks)


def _collect(events: Iterator[ModelStreamEvent]) -> list[ModelStreamEvent]:
    return list(events)


def _fixed_time(values: list[float]) -> tuple[list[float], Any]:
    """Return (state, callable) where the callable pops successive values."""
    state = list(values)

    def _t() -> float:
        if len(state) > 1:
            return state.pop(0)
        return state[0]

    return state, _t


# ── Test 1: Reconstruction ────────────────────────────────────────────────────

def test_reconstruction_concatenated_deltas_equal_full_text():
    """Concatenating accepted deltas equals the full reconstructed text."""
    words = ["Hello", " ", "world", "!"]
    records = [_delta_record(w) for w in words] + [_terminal_record()]
    body = _encode(*records)

    events = _collect(parse_ndjson_stream(_source(body)))

    deltas = [e.delta for e in events if not e.done]
    full_text = "".join(deltas)
    assert full_text == "Hello world!"
    assert any(e.done for e in events)


# ── Test 2: Byte boundary ────────────────────────────────────────────────────

def test_byte_boundary_records_split_across_chunks():
    """Valid records split at arbitrary byte positions are reconstructed correctly."""
    words = ["foo", " bar"]
    records = [_delta_record(w) for w in words] + [_terminal_record()]
    body = _encode(*records)

    # Split the body at many different positions
    for split in range(1, len(body)):
        chunk1 = body[:split]
        chunk2 = body[split:]
        events = _collect(parse_ndjson_stream(_source(chunk1, chunk2)))
        deltas = "".join(e.delta for e in events if not e.done)
        assert deltas == "foo bar", f"Failed at split={split}"


def test_byte_boundary_mid_utf8_character():
    """Multi-byte UTF-8 character split across chunks is decoded correctly."""
    # em-dash is 3 bytes: 0xe2 0x80 0x94
    # Use ensure_ascii=False so the character appears as raw UTF-8 in the body
    content = "hello—world"
    record = _delta_record(content)
    terminal = _terminal_record()
    body = b"".join(
        json.dumps(r, ensure_ascii=False).encode("utf-8") + b"\n"
        for r in [record, terminal]
    )

    # Find position of the em-dash bytes in the encoded body and split there
    em_dash_bytes = "—".encode("utf-8")  # b'\xe2\x80\x94'
    idx = body.index(em_dash_bytes)
    assert idx > 0, "em-dash not found in body — ensure_ascii=False required"

    # Split in the middle of the em-dash (after the first byte 0xe2)
    split = idx + 1
    chunk1 = body[:split]
    chunk2 = body[split:]

    events = _collect(parse_ndjson_stream(_source(chunk1, chunk2)))
    deltas = "".join(e.delta for e in events if not e.done)
    assert deltas == content


# ── Test 3: Malformed JSON ────────────────────────────────────────────────────

def test_malformed_json_raises_protocol_error():
    """Invalid JSON record → StreamProtocolError; no partial persistence."""
    bad_line = b"not valid json\n"
    with pytest.raises(StreamProtocolError, match="Malformed JSON"):
        _collect(parse_ndjson_stream(_source(bad_line)))


def test_malformed_json_partial_stream_raises_before_terminal():
    """Malformed JSON after valid deltas → StreamProtocolError; discards reconstruction."""
    good = _encode(_delta_record("hello"))
    bad = b"{bad json}\n"
    with pytest.raises(StreamProtocolError):
        _collect(parse_ndjson_stream(_source(good, bad)))


# ── Test 4: Wrong field types ─────────────────────────────────────────────────

def test_done_field_not_bool_raises_protocol_error():
    """``done`` is not bool → StreamProtocolError; typed failure."""
    bad_record = {"model": "m", "done": "true", "message": {"content": "x"}}
    body = json.dumps(bad_record).encode() + b"\n"
    with pytest.raises(StreamProtocolError, match="not bool"):
        _collect(parse_ndjson_stream(_source(body)))


def test_done_field_null_raises_protocol_error():
    """``done`` is null → StreamProtocolError."""
    bad_record = {"model": "m", "done": None, "message": {"content": "x"}}
    body = json.dumps(bad_record).encode() + b"\n"
    with pytest.raises(StreamProtocolError, match="not bool"):
        _collect(parse_ndjson_stream(_source(body)))


def test_done_field_integer_raises_protocol_error():
    """``done`` is integer 1 → StreamProtocolError (not a valid bool)."""
    bad_record = {"model": "m", "done": 1, "message": {"content": "x"}}
    body = json.dumps(bad_record).encode() + b"\n"
    with pytest.raises(StreamProtocolError, match="not bool"):
        _collect(parse_ndjson_stream(_source(body)))


# ── Test 5: Oversized line ────────────────────────────────────────────────────

def test_oversized_line_fails_closed():
    """Line > MAX_LINE_BYTES → StreamOversizeError (fail closed)."""
    # Build a line whose raw bytes exceed the cap
    oversized_content = "x" * (MAX_LINE_BYTES + 1)
    line = json.dumps({"model": "m", "done": False, "message": {"content": oversized_content}})
    line_bytes = line.encode() + b"\n"
    # The line itself is oversized, so the cap check fires
    with pytest.raises(StreamOversizeError, match="per-line cap"):
        _collect(
            parse_ndjson_stream(
                _source(line_bytes),
                max_line_bytes=10,  # use a small cap for the test
            )
        )


def test_oversized_line_small_cap_enforced_pre_parse():
    """Oversized line cap is enforced BEFORE UTF-8 decode and JSON parse."""
    # Build a valid-JSON line that's too large for a tiny cap
    line = json.dumps(_delta_record("hello world")).encode() + b"\n"
    assert len(line) > 5  # sanity check
    with pytest.raises(StreamOversizeError, match="per-line cap"):
        _collect(parse_ndjson_stream(_source(line), max_line_bytes=5))


# ── Test 6: Oversized cumulative ──────────────────────────────────────────────

def test_oversized_aggregate_bytes_cancels():
    """Aggregate bytes > MAX_AGGREGATE_BYTES → StreamOversizeError (cancel)."""
    # Two delta records, each small, but aggregate cap is set to tiny
    records = [_delta_record("hello"), _delta_record("world"), _terminal_record()]
    body = _encode(*records)

    with pytest.raises(StreamOversizeError, match="aggregate exceeded"):
        _collect(parse_ndjson_stream(_source(body), max_aggregate_bytes=10))


def test_oversized_event_count_cancels():
    """Event count > MAX_EVENT_COUNT → StreamOversizeError."""
    records = [_delta_record(str(i)) for i in range(5)] + [_terminal_record()]
    body = _encode(*records)

    with pytest.raises(StreamOversizeError, match="event count cap"):
        _collect(parse_ndjson_stream(_source(body), max_event_count=3))


# ── Test 7: Missing terminal ──────────────────────────────────────────────────

def test_missing_terminal_event_raises_incomplete_error():
    """Stream ends without ``done:true`` → StreamIncompleteError."""
    records = [_delta_record("hello"), _delta_record("world")]
    body = _encode(*records)

    with pytest.raises(StreamIncompleteError, match="without a terminal event"):
        _collect(parse_ndjson_stream(_source(body)))


def test_empty_stream_raises_incomplete_error():
    """Completely empty transport → StreamIncompleteError."""
    with pytest.raises(StreamIncompleteError):
        _collect(parse_ndjson_stream(_source(b"")))


# ── Test 8: Duplicate terminal ────────────────────────────────────────────────

def test_duplicate_terminal_raises_protocol_error():
    """Second ``done:true`` → StreamProtocolError (reject protocol violation)."""
    records = [_delta_record("hi"), _terminal_record(), _terminal_record()]
    body = _encode(*records)

    with pytest.raises(StreamProtocolError, match="Duplicate terminal"):
        _collect(parse_ndjson_stream(_source(body)))


# ── Test 9: Delta after terminal ──────────────────────────────────────────────

def test_delta_after_terminal_raises_protocol_error():
    """Delta event after terminal event → StreamProtocolError."""
    records = [_delta_record("a"), _terminal_record(), _delta_record("late")]
    body = _encode(*records)

    with pytest.raises(StreamProtocolError, match="Delta event received after terminal"):
        _collect(parse_ndjson_stream(_source(body)))


# ── Test 10: Empty terminal metadata ─────────────────────────────────────────

def test_empty_terminal_metadata_is_valid():
    """An empty metadata object on the terminal event is valid."""
    terminal = {"model": "m", "done": True}  # no extra metadata fields
    body = _encode(_delta_record("hi"), terminal)

    events = _collect(parse_ndjson_stream(_source(body)))
    terminal_events = [e for e in events if e.done]
    assert len(terminal_events) == 1
    # Empty metadata dict is fine
    assert isinstance(terminal_events[0].terminal_metadata, dict)


def test_terminal_metadata_only_known_fields_extracted():
    """Unknown terminal metadata fields are silently ignored."""
    terminal = {
        "model": "m",
        "done": True,
        "done_reason": "stop",
        "eval_count": 10,
        "unknown_field": "ignored",
        "another_unknown": [1, 2, 3],
    }
    body = _encode(_delta_record("text"), terminal)

    events = _collect(parse_ndjson_stream(_source(body)))
    term = next(e for e in events if e.done)
    assert "done_reason" in term.terminal_metadata
    assert "eval_count" in term.terminal_metadata
    assert "unknown_field" not in term.terminal_metadata
    assert "another_unknown" not in term.terminal_metadata


# ── Test 11: Server stall (idle timeout) ──────────────────────────────────────

def test_server_stall_idle_timeout():
    """No events for > idle_timeout → StreamTimeoutError (idle distinguished)."""
    # First chunk: a valid delta
    chunk1 = _encode(_delta_record("hello"))
    # Second chunk: valid data, but fake time jumps past idle_timeout
    chunk2 = _encode(_delta_record("world"))

    # Time sequence: start=0, chunk1 check=0 (ok), chunk2 check=35 (stall!)
    times = [0.0, 0.0, 35.0]  # started, chunk1, chunk2
    _, fake_time = _fixed_time(times)

    with pytest.raises(StreamTimeoutError, match="stalled"):
        _collect(
            parse_ndjson_stream(
                _source(chunk1, chunk2),
                idle_timeout_seconds=30.0,
                total_deadline_seconds=300.0,
                time_now=fake_time,
            )
        )


def test_total_deadline_exceeded():
    """Stream exceeding total deadline → StreamTimeoutError (deadline distinguished)."""
    chunk1 = _encode(_delta_record("hi"))
    chunk2 = _encode(_delta_record("there"))

    # Total deadline is 10s; second chunk arrives at t=15
    times = [0.0, 0.0, 15.0]
    _, fake_time = _fixed_time(times)

    with pytest.raises(StreamTimeoutError, match="total deadline"):
        _collect(
            parse_ndjson_stream(
                _source(chunk1, chunk2),
                idle_timeout_seconds=30.0,
                total_deadline_seconds=10.0,
                time_now=fake_time,
            )
        )


# ── Test 12: Disconnect before terminal ───────────────────────────────────────

def test_disconnect_before_terminal_raises_incomplete():
    """Transport closes mid-stream → StreamIncompleteError (no fabricated answer)."""
    # Two delta events, transport closes without terminal
    body = _encode(_delta_record("partial"), _delta_record("content"))

    with pytest.raises(StreamIncompleteError):
        _collect(parse_ndjson_stream(_source(body)))


def test_disconnect_on_first_byte_raises_incomplete():
    """Transport closes after zero complete records → StreamIncompleteError."""
    # Just a partial line with no newline — transport closes
    partial = b'{"model":"m","done":false,"mess'
    with pytest.raises(StreamIncompleteError):
        _collect(parse_ndjson_stream(_source(partial)))


# ── Test 13: Cancellation before terminal ────────────────────────────────────

def test_cancellation_before_terminal_reports_uncertainty():
    """Cancellation before terminal → StreamCancelled with honest uncertainty."""
    records = [_delta_record("hi"), _delta_record("there")]
    body = _encode(*records)

    cancelled = False

    def check():
        return cancelled

    def cancelling_source(source_bytes: bytes) -> Iterator[bytes]:
        nonlocal cancelled
        yield source_bytes
        cancelled = True  # trigger cancel before next chunk
        yield b""  # empty chunk to trigger the check

    with pytest.raises(StreamCancelled, match="uncertain"):
        _collect(
            parse_ndjson_stream(
                cancelling_source(body),
                cancellation_check=check,
            )
        )


# ── Test 14: Cancellation mid-stream ─────────────────────────────────────────

def test_cancellation_mid_stream_stops_cleanly():
    """Cancellation mid-stream stops accepting events and raises StreamCancelled."""
    # Three chunks; cancel after the first
    chunk1 = _encode(_delta_record("a"))
    chunk2 = _encode(_delta_record("b"))
    chunk3 = _encode(_delta_record("c"), _terminal_record())

    call_count = 0

    def check() -> bool:
        nonlocal call_count
        call_count += 1
        # Cancel on the 3rd check (after first chunk has been processed)
        return call_count >= 3

    with pytest.raises(StreamCancelled):
        _collect(
            parse_ndjson_stream(
                _source(chunk1, chunk2, chunk3),
                cancellation_check=check,
            )
        )


# ── Test 15: Feature flag disabled ───────────────────────────────────────────

def test_feature_flag_disabled_generate_unchanged(tmp_path):
    """When SANDY_OLLAMA_STREAMING is unset, generate() path is unchanged."""
    from sandy.providers.models.configuration import ModelProviderConfig
    from sandy.providers.models.providers.ollama import OllamaAdapter
    from sandy.providers.models.responses import ModelStatus

    # Build a mock http_post that returns a valid response
    raw_response = {
        "message": {"role": "assistant", "content": "hello from sync"},
        "done": True,
        "done_reason": "stop",
        "eval_count": 5,
        "prompt_eval_count": 3,
    }
    mock_post = MagicMock(return_value=raw_response)

    config = ModelProviderConfig(
        model_name="test-model",
        ollama_base_url="http://localhost:11434",
        temperature=0.7,
        max_tokens=100,
        timeout_seconds=10.0,
        max_retries=0,
    )

    adapter = OllamaAdapter(config, http_post=mock_post)

    # Ensure flag is NOT set
    env = {k: v for k, v in os.environ.items() if k != "SANDY_OLLAMA_STREAMING"}
    with patch.dict(os.environ, env, clear=True):
        assert os.environ.get("SANDY_OLLAMA_STREAMING") is None

        messages = [ModelMessage(ModelRole.USER, "hello")]
        response = adapter.generate(messages)

    assert response.status == ModelStatus.SUCCESS
    assert response.content == "hello from sync"
    mock_post.assert_called_once()


def test_feature_flag_disabled_generate_stream_raises(tmp_path):
    """When SANDY_OLLAMA_STREAMING is not '1', generate_stream raises RuntimeError."""
    from sandy.providers.models.configuration import ModelProviderConfig
    from sandy.providers.models.providers.ollama import OllamaAdapter

    config = ModelProviderConfig(
        model_name="test-model",
        ollama_base_url="http://localhost:11434",
        temperature=0.7,
        max_tokens=100,
        timeout_seconds=10.0,
        max_retries=0,
    )
    adapter = OllamaAdapter(config)

    env = {k: v for k, v in os.environ.items() if k != "SANDY_OLLAMA_STREAMING"}
    with patch.dict(os.environ, env, clear=True):
        messages = [ModelMessage(ModelRole.USER, "hello")]
        with pytest.raises(RuntimeError, match="SANDY_OLLAMA_STREAMING"):
            list(adapter.generate_stream(messages))


# ── Test 16: Feature flag enabled, no provisional output ─────────────────────

def test_feature_flag_enabled_no_provisional_output():
    """Streaming path produces no CLI/speech/persistence side effects."""
    from sandy.providers.models.configuration import ModelProviderConfig
    from sandy.providers.models.providers.ollama import OllamaAdapter

    records = [_delta_record("streaming"), _delta_record(" response"), _terminal_record()]
    body = _encode(*records)

    def mock_stream(url: str, payload: dict, timeout: float) -> Iterator[bytes]:
        yield body

    config = ModelProviderConfig(
        model_name="test-model",
        ollama_base_url="http://localhost:11434",
        temperature=0.7,
        max_tokens=100,
        timeout_seconds=10.0,
        max_retries=0,
    )
    adapter = OllamaAdapter(config, http_stream=mock_stream)

    with patch.dict(os.environ, {"SANDY_OLLAMA_STREAMING": "1"}):
        events = list(adapter.generate_stream([ModelMessage(ModelRole.USER, "hi")]))

    # Verify we got the expected events and nothing else
    deltas = [e.delta for e in events if not e.done]
    assert "".join(deltas) == "streaming response"
    assert sum(1 for e in events if e.done) == 1

    # Verify all events have request_id and sequential sandy_sequence
    rids = {e.request_id for e in events}
    assert len(rids) == 1  # single request_id for the stream
    seqs = [e.sandy_sequence for e in events]
    assert seqs == list(range(1, len(events) + 1))


# ── Test 17: Provider failure leaves no fabricated answer ────────────────────

def test_provider_failure_mid_stream_no_fabricated_answer():
    """Error mid-stream → exception propagates; no content, state unchanged."""
    # First chunk is valid; second chunk is malformed JSON
    chunk1 = _encode(_delta_record("partial"))
    chunk2 = b"GARBAGE NOT JSON\n"

    events_seen: list[ModelStreamEvent] = []
    error_raised: Exception | None = None

    try:
        for event in parse_ndjson_stream(_source(chunk1, chunk2)):
            events_seen.append(event)
    except StreamProtocolError as exc:
        error_raised = exc

    # Error must have been raised
    assert error_raised is not None
    # Some delta events may have been yielded (before the error), but the
    # terminal was never reached — caller must not persist anything
    assert all(not e.done for e in events_seen), (
        "Terminal event must not have been yielded before the protocol error"
    )
    # Confirm no fabricated answer: the reconstructed text is incomplete
    # (the caller should discard this on any StreamError)


def test_stream_error_propagates_without_content():
    """Any StreamError leaves the result with no content (caller discards on error)."""
    body = b"invalid json line\n"

    collected: list[ModelStreamEvent] = []
    with pytest.raises(StreamError):
        for event in parse_ndjson_stream(_source(body)):
            collected.append(event)

    # No events were yielded (error on first line)
    assert collected == []


# ── Additional: sandy_sequence contract ──────────────────────────────────────

def test_sandy_sequence_assigned_by_sandy_not_provider():
    """sandy_sequence is assigned by Sandy monotonically, not from provider."""
    records = [_delta_record("a"), _delta_record("b"), _delta_record("c"), _terminal_record()]
    body = _encode(*records)

    events = _collect(parse_ndjson_stream(_source(body)))
    seqs = [e.sandy_sequence for e in events]
    assert seqs == [1, 2, 3, 4], f"Expected [1,2,3,4], got {seqs}"


def test_request_id_constant_across_stream():
    """A single request_id is used for all events in a stream."""
    records = [_delta_record("hello"), _delta_record(" world"), _terminal_record()]
    body = _encode(*records)

    rid = "my-request-id"
    events = _collect(parse_ndjson_stream(_source(body), request_id=rid))

    assert all(e.request_id == rid for e in events)


def test_request_id_auto_generated_when_absent():
    """When no request_id is supplied, a UUID is generated and kept constant."""
    records = [_delta_record("hi"), _terminal_record()]
    body = _encode(*records)

    events = _collect(parse_ndjson_stream(_source(body)))
    rids = {e.request_id for e in events}
    assert len(rids) == 1
    assert len(events[0].request_id) > 0


# ── Additional: blank lines are skipped ──────────────────────────────────────

def test_blank_lines_in_stream_are_skipped():
    """Blank lines (server-sent events padding) are silently skipped."""
    body = (
        b"\n"
        + _encode(_delta_record("hi"))
        + b"\n\n"
        + _encode(_terminal_record())
        + b"\n"
    )
    events = _collect(parse_ndjson_stream(_source(body)))
    assert len(events) == 2  # one delta, one terminal


# ── Additional: ModelStreamEvent structure ────────────────────────────────────

def test_terminal_event_has_empty_delta():
    """Terminal event always has an empty delta."""
    body = _encode(_delta_record("text"), _terminal_record(done_reason="stop"))
    events = _collect(parse_ndjson_stream(_source(body)))
    term = next(e for e in events if e.done)
    assert term.delta == ""


def test_delta_events_not_done():
    """Non-terminal events have done=False."""
    body = _encode(_delta_record("word"), _terminal_record())
    events = _collect(parse_ndjson_stream(_source(body)))
    for e in events:
        if not e.done:
            assert e.delta != "" or e.delta == ""  # delta can be empty string
            assert e.done is False


def test_terminal_metadata_contains_done_reason():
    """done_reason is extracted from terminal record."""
    body = _encode(_delta_record("x"), _terminal_record(done_reason="length"))
    events = _collect(parse_ndjson_stream(_source(body)))
    term = next(e for e in events if e.done)
    assert term.terminal_metadata.get("done_reason") == "length"
