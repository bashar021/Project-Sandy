#!/usr/bin/env python3
"""R1 Sandy voice baseline benchmark harness.

Measures the latency decomposition of Sandy's typed-input + Chatterbox TTS
path using content-free timing instrumentation only.  Does NOT alter
authority, prompt construction, output, persistence, or engine selection.

Prerequisites (from §4.3 of the implementation plan):
  - Local Ollama model running (llama3:8b or configured MODEL_NAME)
  - Chatterbox worker environment installed (runtime/voice/chatterbox-venv)
  - Isolated evidence root (set via --evidence-root, never production data)
  - Manifested §3.7 acceptance manifest frozen before acceptance-grade runs

Usage (pilot — 5 trials):
  PYTHONPATH=src:. ./.venv/bin/python scripts/voice_benchmark.py \\
      --evidence-root data/benchmark/R1-2026-10-10-001 \\
      --corpus data/benchmark/corpus/neutral-v1.json \\
      --cohort typed-en-medium \\
      --pilot

Usage (acceptance-grade — 30 warm trials):
  PYTHONPATH=src:. ./.venv/bin/python scripts/voice_benchmark.py \\
      --evidence-root data/benchmark/R1-2026-10-10-001 \\
      --corpus data/benchmark/corpus/neutral-v1.json \\
      --cohort typed-en-medium \\
      --warm-trials 30

Privacy contract: NDJSON evidence never contains phrase text, response text,
prompts, transcripts, or any Sandy conversation content.  Only sizes, digests,
timing events, and safe metadata are stored.

Rollback: disable the harness feature flag (SANDY_R1_BENCHMARK env var is not
set by production code; removing this script is a complete rollback).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Schema version — increment when NDJSON record format changes.
# ---------------------------------------------------------------------------
HARNESS_VERSION = "r1-0.2"
SCHEMA_VERSION = "r1-0.1"
CLOCK_DOMAIN = "process_monotonic_perf_counter_ns"


# ---------------------------------------------------------------------------
# Privacy helpers — no content ever logged.
# ---------------------------------------------------------------------------

def _digest(text: str) -> str:
    """SHA-256 hex digest of UTF-8 text (not logged, used as safe reference)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _token_estimate(text: str) -> int:
    """Rough 4-chars-per-token estimate — content-free."""
    return max(1, len(text) // 4)


# ---------------------------------------------------------------------------
# Environment fingerprint
# ---------------------------------------------------------------------------

def _run_silent(cmd: list[str]) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except Exception:
        return "unavailable"


def collect_fingerprint(
    evidence_root: Path,
    corpus_digest: str,
    git_commit: str,
) -> dict[str, Any]:
    """Gather a content-free environment fingerprint."""
    uname = platform.uname()

    ollama_version = _run_silent(["ollama", "--version"]).replace("ollama version is ", "")

    # Chatterbox venv info
    project_root = Path(__file__).parent.parent
    chatterbox_python = project_root / "runtime" / "voice" / "chatterbox-venv" / "bin" / "python"
    cb_version = _run_silent([
        str(chatterbox_python), "-c",
        "import importlib.metadata; print(importlib.metadata.version('chatterbox-tts-mtl'))",
    ]) if chatterbox_python.is_file() else "unavailable"

    torch_info = _run_silent([
        str(chatterbox_python), "-c",
        "import torch; print(torch.__version__, torch.backends.mps.is_available())",
    ]) if chatterbox_python.is_file() else "unavailable"

    power_source = _run_silent(["pmset", "-g", "batt"]).split("\n")[0] if platform.system() == "Darwin" else "unknown"

    return {
        "schema_version": SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "fingerprint_at": _iso_now(),
        "git_commit": git_commit,
        "platform": {
            "system": uname.system,
            "node": "REDACTED",
            "release": uname.release,
            "version": uname.version,
            "machine": uname.machine,
            "processor": uname.processor,
        },
        "macos": {
            "product_version": _run_silent(["sw_vers", "-productVersion"]),
            "build_version": _run_silent(["sw_vers", "-buildVersion"]),
        },
        "hardware": {
            "model": _run_silent(["system_profiler", "SPHardwareDataType"]).split("Chip:")[1].split("\n")[0].strip()
                     if "Chip:" in _run_silent(["system_profiler", "SPHardwareDataType"]) else "unknown",
            "physical_memory_gb": _run_silent(["sysctl", "-n", "hw.memsize"])
        },
        "python": {
            "version": platform.python_version(),
            "executable": sys.executable,
        },
        "ollama": {
            "version": ollama_version,
            "model_name": os.environ.get("MODEL_NAME", "llama3:8b"),
        },
        "chatterbox": {
            "package_version": cb_version,
            "torch_info": torch_info,
            "mps_available": "True" in torch_info,
        },
        "power_source_raw": power_source[:120],
        "corpus_digest": corpus_digest,
        "evidence_root": str(evidence_root.resolve()),
        "pid": os.getpid(),
    }


def _iso_now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Resource sampling (background thread)
# ---------------------------------------------------------------------------

class ResourceSampler:
    """Samples process RSS and CPU usage at a fixed interval.

    Writes NDJSON records to resource.ndjson in the evidence root.
    No content is captured — only numeric resource measures.
    """

    def __init__(self, evidence_root: Path, interval_seconds: float = 2.0) -> None:
        self._path = evidence_root / "resource.ndjson"
        self._interval = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="sandy-bm-resource")
        self._pid = os.getpid()

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        with self._path.open("a") as fh:
            while not self._stop.is_set():
                try:
                    record = self._sample()
                    fh.write(json.dumps(record) + "\n")
                    fh.flush()
                except Exception:
                    pass
                self._stop.wait(self._interval)

    def _sample(self) -> dict[str, Any]:
        # Use ps to get RSS (KB on macOS) for this process
        ps_out = _run_silent(["ps", "-o", "rss=,pcpu=", "-p", str(self._pid)])
        parts = ps_out.split()
        rss_kb = int(parts[0]) if parts and parts[0].isdigit() else -1
        cpu_pct = float(parts[1]) if len(parts) > 1 else -1.0
        return {
            "t_ns": time.perf_counter_ns(),
            "rss_kb": rss_kb,
            "cpu_pct": cpu_pct,
            "pid": self._pid,
        }


# ---------------------------------------------------------------------------
# Method wrappers for timing injection
# ---------------------------------------------------------------------------

class _SynthesisOnlySpeaker:
    """Wraps a real speaker to synthesize but skip actual audio playback.

    Used in --no-audio mode so the full SentenceSpeechCoordinator pipeline
    (sentence assembly → TTS → ordered playback) runs with accurate synthesis
    timing, without producing audible output.
    """

    def __init__(self, real_speaker: Any) -> None:
        self._real = real_speaker

    def synthesize(
        self,
        text: str,
        *,
        turn_id: str | None = None,
        sequence_number: int | None = None,
    ) -> Path:
        return self._real.synthesize(text, turn_id=turn_id, sequence_number=sequence_number)

    def play_path(self, path: Path, *, cancel_event: Any = None) -> bool:
        path.unlink(missing_ok=True)
        return True  # report successful playback without audible output


class _TrialTrace:
    """Collects timing events for a single trial."""

    def __init__(self) -> None:
        self._origin_ns = time.perf_counter_ns()
        self.events: list[dict[str, Any]] = []
        self.not_observable: list[str] = []

    def mark(self, event: str) -> None:
        self.events.append({"event": event, "t_ns": time.perf_counter_ns()})

    def mark_not_observable(self, event: str) -> None:
        self.not_observable.append(event)

    def duration_ms(self, start_event: str, end_event: str) -> float | None:
        start = next((e["t_ns"] for e in self.events if e["event"] == start_event), None)
        end = next((e["t_ns"] for e in self.events if e["event"] == end_event), None)
        if start is None or end is None:
            return None
        return (end - start) / 1_000_000


def _wrap_ollama_generate(adapter: Any, trace: _TrialTrace) -> Any:
    """Wrap OllamaAdapter.generate() to record timing without changing behavior."""
    original = adapter.generate

    def timed_generate(messages: Any, interaction_context: Any = None) -> Any:
        trace.mark("ollama.request_started")
        result = original(messages, interaction_context)
        trace.mark("ollama.completed")
        return result

    adapter.generate = timed_generate
    return original  # caller must restore after trial


def _restore_ollama_generate(adapter: Any, original: Any) -> None:
    adapter.generate = original


def _wrap_speaker_synthesize(speaker: Any, trace: _TrialTrace) -> Any:
    """Wrap LocalChatterboxSpeaker.synthesize() to record timing."""
    original = speaker.synthesize

    def timed_synthesize(text: str, *, turn_id: Any = None, sequence_number: Any = None) -> Any:
        trace.mark("tts.worker_request_written")
        result = original(text, turn_id=turn_id, sequence_number=sequence_number)
        trace.mark("tts.synthesis_completed")
        return result

    speaker.synthesize = timed_synthesize
    return original


def _restore_speaker_synthesize(speaker: Any, original: Any) -> None:
    speaker.synthesize = original


def _wrap_conversation_send_message(sandy: Any, trace: _TrialTrace) -> Any:
    """Wrap ConversationService.send_message() to bracket conversation lifecycle."""
    service = sandy.conversation
    original = service.send_message

    def timed_send_message(*args: Any, **kwargs: Any) -> Any:
        trace.mark("conversation.started")
        result = original(*args, **kwargs)
        trace.mark("conversation.completed")
        return result

    service.send_message = timed_send_message
    return original


def _restore_conversation_send_message(sandy: Any, original: Any) -> None:
    sandy.conversation.send_message = original


def _wrap_output_adapter_render(sandy: Any, trace: _TrialTrace) -> Any:
    """Wrap output_adapter.render() to bracket the final validation stage."""
    adapter = sandy.interaction.output_adapter
    original = adapter.render

    def timed_render(*args: Any, **kwargs: Any) -> Any:
        trace.mark("final_validation.started")
        result = original(*args, **kwargs)
        trace.mark("final_validation.completed")
        return result

    adapter.render = timed_render
    return original


def _restore_output_adapter_render(sandy: Any, original: Any) -> None:
    sandy.interaction.output_adapter.render = original


# ---------------------------------------------------------------------------
# Voice cohort support — synthetic audio injection for whisper-cpp
# ---------------------------------------------------------------------------

class _SyntheticAudioSource:
    """Feeds a pre-synthesized WAV file to whisper-cpp, bypassing physical capture.

    Implements the AudioSourceProvider protocol so it can be registered in the
    audio router.  The whisper provider calls path_for() to get the WAV path;
    we stash it per-artifact-id so teardown (cleanup) can release it.
    """

    provider_id = "benchmark.synthetic.microphone"

    def __init__(self, wav_path: Path) -> None:
        self._wav_path = wav_path
        self._artifacts: dict[str, Path] = {}

    def lifecycle(self) -> Any:
        from src.sandy.cognition.context.audio import AudioLifecycle
        return AudioLifecycle.AVAILABLE

    def capture(self) -> Any:
        from src.sandy.cognition.context.audio import AudioArtifact
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        artifact_id = f"bm-synthetic-{uuid.uuid4().hex}"
        self._artifacts[artifact_id] = self._wav_path
        return AudioArtifact(
            artifact_id=artifact_id,
            source_device="benchmark-synthetic",
            source_type="synthetic",
            started_at=now,
            ended_at=now,
            format="wav",
            provider=self.provider_id,
            provenance={"mode": "benchmark_injection"},
        )

    def path_for(self, artifact: Any) -> Path:
        path = self._artifacts.get(artifact.artifact_id)
        if path is None:
            raise ValueError(f"synthetic artifact {artifact.artifact_id} not found")
        return path

    def cleanup(self, artifact: Any) -> None:
        self._artifacts.pop(artifact.artifact_id, None)


def _wrap_stt_transcribe(whisper_provider: Any, trace: _TrialTrace) -> Any:
    """Wrap WhisperCppSpeechProvider.transcribe() to record STT timing."""
    original = whisper_provider.transcribe

    def timed_transcribe(artifact: Any) -> Any:
        trace.mark("stt.provider_started")
        result = original(artifact)
        trace.mark("stt.completed")
        return result

    whisper_provider.transcribe = timed_transcribe
    return original


def _restore_stt_transcribe(whisper_provider: Any, original: Any) -> None:
    whisper_provider.transcribe = original


def pre_synthesize_voice_corpus(
    speaker: Any,
    corpus_cases: list[dict[str, Any]],
    output_dir: Path,
) -> dict[str, Path]:
    """Synthesize each phrase to a WAV file once.  Returns case_id → Path map."""
    import shutil
    output_dir.mkdir(parents=True, exist_ok=True)
    phrase_to_wav: dict[str, Path] = {}
    seen_digests: dict[str, Path] = {}

    for case in corpus_cases:
        case_id = case["case_id"]
        phrase = case["phrase"]
        wav_out = output_dir / f"{case_id}.wav"

        if wav_out.exists() and wav_out.stat().st_size > 0:
            phrase_to_wav[case_id] = wav_out
            continue

        digest = _digest(phrase)
        if digest in seen_digests:
            shutil.copy(seen_digests[digest], wav_out)
            phrase_to_wav[case_id] = wav_out
            continue

        turn_id = f"presyn-{uuid.uuid4().hex}"
        tmp_wav = speaker.synthesize(phrase, turn_id=turn_id, sequence_number=1)
        shutil.copy(tmp_wav, wav_out)
        seen_digests[digest] = wav_out
        phrase_to_wav[case_id] = wav_out

    return phrase_to_wav


def run_voice_trial(
    sandy: Any,
    corpus_case: dict[str, Any],
    phrase_to_wav: dict[str, Path],
    trial_number: int,
    trial_type: str,
    run_id: str,
    no_audio: bool = False,
) -> dict[str, Any]:
    """Run one voice benchmark trial using synthetic audio injection."""
    from src.sandy.providers.voice.speech_delivery import SentenceSpeechCoordinator

    trial_id = f"trial-{uuid.uuid4().hex}"
    turn_id = f"bm-turn-{uuid.uuid4().hex}"
    phrase = corpus_case["phrase"]
    case_id = corpus_case["case_id"]
    wav_path = phrase_to_wav[case_id]

    trace = _TrialTrace()

    # Measured in this trial (voice path unlocks these)
    for na_event in [
        "ollama.first_byte",   # requires R3A streaming
        "model.loaded",        # not exposed by provider
        "playback.started",    # INFERRED_BOUNDARY; afplay has no callback
    ]:
        trace.mark_not_observable(na_event)

    # --- Set up audio injection ---
    synthetic_source = _SyntheticAudioSource(wav_path)
    audio_router = sandy.local_voice.audio.router
    audio_router.sources[_SyntheticAudioSource.provider_id] = synthetic_source

    whisper_provider = audio_router.speech.get("whisper.cpp.local")
    if whisper_provider is None:
        raise RuntimeError("WhisperCppSpeechProvider not registered in audio router")

    original_whisper_source = whisper_provider.source
    whisper_provider.source = synthetic_source

    # Attach timing wrappers
    adapter = sandy.conversation.model
    speaker = getattr(sandy.local_voice, "speaker", None)

    original_stt = _wrap_stt_transcribe(whisper_provider, trace)
    original_generate = _wrap_ollama_generate(adapter, trace)
    original_synthesize = _wrap_speaker_synthesize(speaker, trace) if speaker is not None else None
    original_send_message = _wrap_conversation_send_message(sandy, trace)
    original_render = _wrap_output_adapter_render(sandy, trace)

    outcome = "success"
    response_char_count = 0
    response_digest = ""
    delivery_result = None
    error_reason = None
    transcript_text = ""
    result = None

    try:
        # --- Voice capture + STT ---
        trace.mark("capture.started")
        voice_turn = sandy.local_voice.push_to_talk(
            _SyntheticAudioSource.provider_id,
            "whisper.cpp.local",
            scope="benchmark",
            authenticated_user_gesture=False,
        )
        trace.mark("capture.completed")
        transcript_text = voice_turn.transcript.text

        # --- Interaction ---
        trace.mark("interaction.started")
        result = sandy.interaction.handle_text(
            transcript_text,
            session_id=None,
            create_session=True,
            create_conversation=True,
        )
        trace.mark("interaction.completed")

        if result.status != "responded" or not result.rendered_text:
            outcome = "no_response"
            error_reason = f"status={result.status}"
        else:
            response_text = result.rendered_text
            response_char_count = len(response_text)
            response_digest = _digest(response_text)
            trace.mark("cli.text_emitted")

            if speaker is not None:
                effective_speaker = speaker if not no_audio else _SynthesisOnlySpeaker(speaker)
                delivery_result = SentenceSpeechCoordinator(effective_speaker).deliver(
                    turn_id, response_text, on_event=trace.mark,
                )
                if delivery_result.errors or delivery_result.chunks_played != delivery_result.chunks_requested:
                    outcome = "delivery_partial"
                    error_reason = ",".join(delivery_result.errors) if delivery_result.errors else "chunks_mismatch"

    except Exception as exc:
        outcome = "error"
        error_reason = type(exc).__name__

    finally:
        _restore_ollama_generate(adapter, original_generate)
        if original_synthesize is not None:
            _restore_speaker_synthesize(speaker, original_synthesize)
        _restore_conversation_send_message(sandy, original_send_message)
        _restore_output_adapter_render(sandy, original_render)
        _restore_stt_transcribe(whisper_provider, original_stt)
        whisper_provider.source = original_whisper_source
        audio_router.sources.pop(_SyntheticAudioSource.provider_id, None)

    durations: dict[str, float | None] = {
        "capture_ms": trace.duration_ms("capture.started", "capture.completed"),
        "stt_ms": trace.duration_ms("stt.provider_started", "stt.completed"),
        "interaction_ms": trace.duration_ms("interaction.started", "interaction.completed"),
        "conversation_ms": trace.duration_ms("conversation.started", "conversation.completed"),
        "ollama_ms": trace.duration_ms("ollama.request_started", "ollama.completed"),
        "final_validation_ms": trace.duration_ms("final_validation.started", "final_validation.completed"),
        "interaction_to_cli_ms": trace.duration_ms("interaction.completed", "cli.text_emitted"),
        "first_sentence_to_playback_ms": trace.duration_ms("first_sentence_ready", "first_playback_started"),
        "tts_synthesis_ms": trace.duration_ms("tts.worker_request_written", "tts.synthesis_completed"),
        "full_delivery_ms": trace.duration_ms("capture.started", "playback_completed"),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "trial_id": trial_id,
        "trial_number": trial_number,
        "trial_type": trial_type,
        "cohort": f"{corpus_case['locale']}-{corpus_case['tier']}-voice",
        "case_id": case_id,
        "case_char_count": corpus_case["char_count"],
        "case_token_estimate": corpus_case["token_estimate"],
        "case_locale": corpus_case["locale"],
        "case_tier": corpus_case["tier"],
        "case_punctuation_class": corpus_case["punctuation_class"],
        "case_phrase_digest": _digest(phrase),
        "transcript_digest": _digest(transcript_text) if transcript_text else "",
        "transcript_char_count": len(transcript_text),
        "response_char_count": response_char_count,
        "response_token_estimate": _token_estimate(result.rendered_text if (result is not None and outcome == "success") else ""),
        "response_digest": response_digest,
        "outcome": outcome,
        "error_reason": error_reason,
        "clock_domain": CLOCK_DOMAIN,
        "events": trace.events,
        "not_observable": trace.not_observable,
        "durations_ms": {k: round(v, 3) if v is not None else None for k, v in durations.items()},
        "chunks_requested": delivery_result.chunks_requested if delivery_result else None,
        "chunks_played": delivery_result.chunks_played if delivery_result else None,
        "delivery_errors": list(delivery_result.errors) if delivery_result else [],
        "injection_mode": "synthetic_wav",
        "wav_digest": _digest(wav_path.read_bytes().hex()),
    }


# ---------------------------------------------------------------------------
# Trial runner
# ---------------------------------------------------------------------------

def run_trial(
    sandy: Any,
    corpus_case: dict[str, Any],
    trial_number: int,
    trial_type: str,
    run_id: str,
    no_audio: bool = False,
) -> dict[str, Any]:
    """Run one benchmark trial. Returns the NDJSON record (no content stored)."""
    from src.sandy.providers.voice.speech_delivery import SentenceSpeechCoordinator

    trial_id = f"trial-{uuid.uuid4().hex}"
    turn_id = f"bm-turn-{uuid.uuid4().hex}"
    phrase = corpus_case["phrase"]
    case_id = corpus_case["case_id"]

    trace = _TrialTrace()

    # Events not measurable in the typed cohort (no microphone path)
    for na_event in [
        "capture.requested", "capture.started", "capture.completed",
        "stt.provider_started", "stt.model_ready", "stt.completed",
        "ollama.first_byte",  # requires R3A streaming
        "model.loaded",       # not exposed by provider
        "playback.started",   # INFERRED_BOUNDARY; afplay has no callback
    ]:
        trace.mark_not_observable(na_event)

    # Attach timing wrappers
    adapter = sandy.conversation.model
    speaker = getattr(sandy.local_voice, "speaker", None)

    original_generate = _wrap_ollama_generate(adapter, trace)
    original_synthesize = _wrap_speaker_synthesize(speaker, trace) if speaker is not None else None
    original_send_message = _wrap_conversation_send_message(sandy, trace)
    original_render = _wrap_output_adapter_render(sandy, trace)

    outcome = "success"
    response_char_count = 0
    response_digest = ""
    delivery_result = None
    error_reason = None
    result = None

    try:
        # --- Interaction ---
        trace.mark("interaction.started")
        result = sandy.interaction.handle_text(
            phrase,
            session_id=None,
            create_session=True,
            create_conversation=True,
        )
        trace.mark("interaction.completed")

        if result.status != "responded" or not result.rendered_text:
            outcome = "no_response"
            error_reason = f"status={result.status}"
        else:
            response_text = result.rendered_text
            response_char_count = len(response_text)
            response_digest = _digest(response_text)

            trace.mark("cli.text_emitted")

            # --- TTS + delivery ---
            # Both audio and no-audio modes use SentenceSpeechCoordinator so
            # that synthesis runs sentence-by-sentence (matching production
            # behavior) rather than on the full response at once, which would
            # exceed the TTS synthesis timeout for long responses.
            if speaker is not None:
                effective_speaker = speaker if not no_audio else _SynthesisOnlySpeaker(speaker)
                delivery_result = SentenceSpeechCoordinator(effective_speaker).deliver(
                    turn_id,
                    response_text,
                    on_event=trace.mark,
                )
                if delivery_result.errors or delivery_result.chunks_played != delivery_result.chunks_requested:
                    outcome = "delivery_partial"
                    error_reason = ",".join(delivery_result.errors) if delivery_result.errors else "chunks_mismatch"

    except Exception as exc:
        outcome = "error"
        error_reason = type(exc).__name__

    finally:
        _restore_ollama_generate(adapter, original_generate)
        if original_synthesize is not None:
            _restore_speaker_synthesize(speaker, original_synthesize)
        _restore_conversation_send_message(sandy, original_send_message)
        _restore_output_adapter_render(sandy, original_render)

    # --- Build safe NDJSON record (NO content stored) ---
    # SentenceSpeechCoordinator fires: first_sentence_ready, first_tts_started,
    # first_audio_ready, first_playback_started, playback_completed (underscores).
    # Harness-injected events use dots: ollama.request_started, tts.worker_request_written, etc.
    durations: dict[str, float | None] = {
        "interaction_ms": trace.duration_ms("interaction.started", "interaction.completed"),
        "conversation_ms": trace.duration_ms("conversation.started", "conversation.completed"),
        "ollama_ms": trace.duration_ms("ollama.request_started", "ollama.completed"),
        "final_validation_ms": trace.duration_ms("final_validation.started", "final_validation.completed"),
        "interaction_to_cli_ms": trace.duration_ms("interaction.completed", "cli.text_emitted"),
        "first_sentence_to_playback_ms": trace.duration_ms("first_sentence_ready", "first_playback_started"),
        "tts_synthesis_ms": trace.duration_ms("tts.worker_request_written", "tts.synthesis_completed"),
        "full_delivery_ms": trace.duration_ms("interaction.started", "playback_completed"),
    }

    # Compute RTF if we have tts timing and delivery result
    rtf: float | None = None
    if delivery_result is not None and durations["tts_synthesis_ms"] is not None:
        # Estimated audio duration via WAV would need the file; use delivery timing instead
        # first_audio_ready - first_tts_started ≈ synthesis wall time
        synth_ms = trace.duration_ms("first_tts_started", "first_audio_ready")
        playback_ms = trace.duration_ms("first_playback_started", "playback_completed") if delivery_result else None
        if synth_ms is not None and playback_ms is not None and playback_ms > 0:
            rtf = synth_ms / playback_ms

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "trial_id": trial_id,
        "trial_number": trial_number,
        "trial_type": trial_type,
        "cohort": f"{corpus_case['locale']}-{corpus_case['tier']}",
        "case_id": case_id,
        "case_char_count": corpus_case["char_count"],
        "case_token_estimate": corpus_case["token_estimate"],
        "case_locale": corpus_case["locale"],
        "case_tier": corpus_case["tier"],
        "case_punctuation_class": corpus_case["punctuation_class"],
        "case_phrase_digest": _digest(phrase),
        "response_char_count": response_char_count,
        "response_token_estimate": _token_estimate(result.rendered_text if (result is not None and outcome == "success") else ""),
        "response_digest": response_digest,
        "outcome": outcome,
        "error_reason": error_reason,
        "clock_domain": CLOCK_DOMAIN,
        "events": trace.events,
        "not_observable": trace.not_observable,
        "durations_ms": {k: round(v, 3) if v is not None else None for k, v in durations.items()},
        "rtf_estimated": round(rtf, 4) if rtf is not None else None,
        "chunks_requested": delivery_result.chunks_requested if delivery_result else None,
        "chunks_played": delivery_result.chunks_played if delivery_result else None,
        "delivery_errors": list(delivery_result.errors) if delivery_result else [],
    }
    return record


# ---------------------------------------------------------------------------
# Statistics (bootstrap 95% CI for median)
# ---------------------------------------------------------------------------

def bootstrap_median_ci(values: list[float], n_resamples: int = 10_000) -> tuple[float, float]:
    """Bootstrap 95% CI for the median. No third-party dependency."""
    import random
    n = len(values)
    if n < 2:
        m = values[0] if values else float("nan")
        return m, m
    medians = []
    for _ in range(n_resamples):
        sample = sorted(random.choices(values, k=n))
        mid = n // 2
        medians.append((sample[mid - 1] + sample[mid]) / 2 if n % 2 == 0 else sample[mid])
    medians.sort()
    lo_i = int(0.025 * n_resamples)
    hi_i = int(0.975 * n_resamples)
    return medians[lo_i], medians[hi_i]


def compute_summary(records: list[dict[str, Any]], fingerprint: dict[str, Any]) -> dict[str, Any]:
    """Compute content-free summary statistics over completed warm trials."""
    warm = [r for r in records if r["trial_type"] == "warm" and r["outcome"] == "success"]
    cold = [r for r in records if r["trial_type"] == "cold" and r["outcome"] == "success"]
    all_records = records

    def stats(values: list[float], label: str) -> dict[str, Any]:
        if not values:
            return {"label": label, "n": 0, "note": "no_data"}
        values = sorted(values)
        n = len(values)
        mean = sum(values) / n
        variance = sum((x - mean) ** 2 for x in values) / n
        std = variance ** 0.5
        p50 = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        p90_i = min(int(0.90 * n), n - 1)
        p95_i = min(int(0.95 * n), n - 1)
        p99_i = min(int(0.99 * n), n - 1)
        ci_lo, ci_hi = bootstrap_median_ci(values)
        result: dict[str, Any] = {
            "label": label,
            "n": n,
            "min": round(min(values), 3),
            "max": round(max(values), 3),
            "mean": round(mean, 3),
            "std": round(std, 3),
            "p50_median": round(p50, 3),
            "p90": round(values[p90_i], 3),
            "p95": round(values[p95_i], 3),
            "bootstrap_95ci_median_lo": round(ci_lo, 3),
            "bootstrap_95ci_median_hi": round(ci_hi, 3),
        }
        if n < 30:
            result["p99"] = round(values[p99_i], 3)
            result["p99_warning"] = f"EXPLORATORY_ONLY: n={n} < 30; p99 is a single order statistic"
        elif n >= 30:
            result["p99"] = round(values[p99_i], 3)
            result["p99_warning"] = f"ORDER_STATISTIC_ONLY: n={n}; insufficient for robust p99 guarantee"
        return result

    def extract(records_: list[dict], key: str) -> list[float]:
        return [r["durations_ms"][key] for r in records_ if r["durations_ms"].get(key) is not None]

    success_count = sum(1 for r in all_records if r["outcome"] == "success")
    failure_count = sum(1 for r in all_records if r["outcome"] != "success")

    # Wilson 95% interval for success rate
    n_total = len(all_records)
    p_hat = success_count / n_total if n_total > 0 else 0.0
    z = 1.96
    wilson_lo = wilson_hi = p_hat
    if n_total > 0:
        centre = (p_hat + z**2 / (2 * n_total)) / (1 + z**2 / n_total)
        half = z * (p_hat * (1 - p_hat) / n_total + z**2 / (4 * n_total**2)) ** 0.5 / (1 + z**2 / n_total)
        wilson_lo = max(0.0, centre - half)
        wilson_hi = min(1.0, centre + half)

    # NOT_OBSERVABLE stages (consistent across trials)
    not_obs = warm[0]["not_observable"] if warm else []

    instrumentation_gaps = [e for e in not_obs if e not in (
        "ollama.first_byte", "playback.started", "model.loaded"
    )]

    return {
        "schema_version": SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "generated_at": _iso_now(),
        "fingerprint_git_commit": fingerprint.get("git_commit"),
        "total_trials": len(all_records),
        "warm_trials": len(warm),
        "cold_trials": len(cold),
        "success_count": success_count,
        "failure_count": failure_count,
        "success_rate": round(p_hat, 4),
        "success_rate_wilson_95ci": [round(wilson_lo, 4), round(wilson_hi, 4)],
        "warm_stats": {
            "interaction_ms": stats(extract(warm, "interaction_ms"), "interaction_ms"),
            "conversation_ms": stats(extract(warm, "conversation_ms"), "conversation_ms"),
            "ollama_ms": stats(extract(warm, "ollama_ms"), "ollama_ms"),
            "final_validation_ms": stats(extract(warm, "final_validation_ms"), "final_validation_ms"),
            "tts_synthesis_ms": stats(extract(warm, "tts_synthesis_ms"), "tts_synthesis_ms"),
            "full_delivery_ms": stats(extract(warm, "full_delivery_ms"), "full_delivery_ms"),
            "first_sentence_to_playback_ms": stats(extract(warm, "first_sentence_to_playback_ms"), "first_sentence_to_playback_ms"),
        },
        "cold_stats": {
            "interaction_ms": stats(extract(cold, "interaction_ms"), "interaction_ms"),
            "ollama_ms": stats(extract(cold, "ollama_ms"), "ollama_ms"),
        } if cold else {},
        "instrumentation_gaps": instrumentation_gaps,
        "not_observable_stages": not_obs,
        "exploratory_warning": (
            "EXPLORATORY: fewer than 30 warm trials; summary statistics are not acceptance-grade"
            if len(warm) < 30 else None
        ),
    }


# ---------------------------------------------------------------------------
# Privacy scan — verifies no content in evidence files
# ---------------------------------------------------------------------------

def run_privacy_scan(evidence_root: Path, corpus_cases: list[dict]) -> dict[str, Any]:
    """Scan raw.ndjson for accidental phrase/content leaks."""
    phrases = {c["phrase"] for c in corpus_cases}
    raw_path = evidence_root / "raw.ndjson"
    violations: list[str] = []

    if not raw_path.exists():
        return {"status": "error", "reason": "raw.ndjson not found"}

    with raw_path.open() as fh:
        for line_num, line in enumerate(fh, 1):
            line_stripped = line.strip()
            if not line_stripped:
                continue
            for phrase in phrases:
                # Check for phrase text (not digest) in the evidence record.
                # NDJSON records are legitimately long JSON objects and are not
                # flagged by length alone — only exact phrase text is a leak.
                if phrase.lower() in line_stripped.lower():
                    violations.append(f"line {line_num}: corpus phrase detected")
                    break

    status = "PASS" if not violations else "FAIL"
    return {
        "status": status,
        "violations_count": len(violations),
        "violations": violations[:10],  # show at most 10
        "scanned_file": str(raw_path.name),
        "corpus_cases_checked": len(phrases),
    }


# ---------------------------------------------------------------------------
# Artifact inventory
# ---------------------------------------------------------------------------

def compute_artifact_inventory(evidence_root: Path) -> dict[str, Any]:
    """SHA-256 digest of each evidence artifact."""
    inventory: dict[str, str] = {}
    for path in sorted(evidence_root.iterdir()):
        if path.is_file():
            sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            inventory[path.name] = sha256
    return {"artifacts": inventory, "generated_at": _iso_now()}


# ---------------------------------------------------------------------------
# Corpus loader
# ---------------------------------------------------------------------------

def load_corpus(corpus_path: Path, cohort: str) -> list[dict[str, Any]]:
    """Load corpus cases matching the requested cohort."""
    data = json.loads(corpus_path.read_text())
    cases = data["cases"]

    # cohort format: "typed-en-medium", "typed-en-short", "voice-hi-short", etc.
    parts = cohort.split("-")
    # Remove "typed-" or "voice-" prefix
    if parts[0] in ("typed", "voice"):
        parts = parts[1:]
    locale = parts[0] if parts else "en"
    tier = parts[1] if len(parts) > 1 else "medium"

    matched = [c for c in cases if c["locale"] == locale and c["tier"] == tier]
    if not matched:
        raise ValueError(f"No corpus cases found for locale={locale} tier={tier} in {corpus_path}")
    return matched


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="R1 Sandy voice baseline benchmark")
    parser.add_argument("--evidence-root", required=True, type=Path,
                        help="Path to isolated evidence output directory")
    parser.add_argument("--corpus", required=True, type=Path,
                        help="Path to benchmark corpus JSON file")
    parser.add_argument("--cohort", default="typed-en-medium",
                        help="Cohort to run: typed-en-medium, typed-en-short, etc.")
    parser.add_argument("--warm-trials", type=int, default=5,
                        help="Number of warm trials (default 5 pilot; 30 for acceptance)")
    parser.add_argument("--cold-trials", type=int, default=0,
                        help="Number of cold trials (each restarts TTS worker)")
    parser.add_argument("--pilot", action="store_true",
                        help="Run 5 pilot trials regardless of --warm-trials")
    parser.add_argument("--no-audio", action="store_true",
                        help="Skip audio playback (synthesis timing still measured)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate setup without running trials")
    args = parser.parse_args()

    if args.pilot:
        args.warm_trials = 5

    evidence_root = args.evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=True)

    # --- Safety check: refuse production data directories ---
    home = Path.home()
    forbidden_roots = [
        home / "Library" / "Application Support" / "Sandy" / "production",
        home / "Library" / "Application Support" / "Sandy",
    ]
    for forbidden in forbidden_roots:
        if str(evidence_root).startswith(str(forbidden)):
            print(f"FATAL: evidence root {evidence_root} is inside the production data directory. Aborting.", file=sys.stderr)
            return 2

    print(f"[R1] Evidence root: {evidence_root}")
    print(f"[R1] Cohort: {args.cohort}")
    print(f"[R1] Warm trials: {args.warm_trials} {'(pilot)' if args.pilot else ''}")
    print(f"[R1] Cold trials: {args.cold_trials}")
    print(f"[R1] Audio: {'disabled' if args.no_audio else 'enabled'}")

    # --- Load corpus ---
    corpus_path = args.corpus.resolve()
    corpus_data = json.loads(corpus_path.read_text())
    corpus_digest = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
    corpus_cases = load_corpus(corpus_path, args.cohort)
    print(f"[R1] Corpus: {len(corpus_cases)} cases for cohort '{args.cohort}'")

    # --- Git commit ---
    git_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True, text=True, cwd=Path(__file__).parent.parent,
    ).stdout.strip() or "unknown"

    # --- Fingerprint ---
    fingerprint = collect_fingerprint(evidence_root, corpus_digest, git_commit)
    (evidence_root / "fingerprint.json").write_text(json.dumps(fingerprint, indent=2))
    print(f"[R1] Fingerprint written.")

    if args.dry_run:
        print("[R1] Dry run: setup validated. No trials executed.")
        return 0

    # --- Set isolated Sandy data directory ---
    sandy_data_root = evidence_root / "sandy-data"
    sandy_data_root.mkdir(exist_ok=True)
    os.environ["SANDY_DATA_DIR"] = str(sandy_data_root)
    os.environ["SANDY_RELEASE_PROFILE"] = "personal-local-voice-v1"
    os.environ.setdefault("MODEL_PROVIDER", "ollama")
    os.environ.setdefault("MODEL_NAME", "llama3:8b")
    os.environ["SANDY_R1_BENCHMARK"] = "1"

    # --- Import and start Sandy kernel ---
    print("[R1] Starting Sandy kernel with isolated data root...")
    try:
        from src.sandy.core.kernel.kernel import create_kernel
        sandy = create_kernel()
        sandy.start()
    except Exception as exc:
        print(f"[R1] FATAL: Sandy kernel failed to start: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    speaker = getattr(sandy.local_voice, "speaker", None)
    if speaker is None or not speaker.available():
        print("[R1] WARNING: Local voice speaker not available. TTS timing will be omitted.", file=sys.stderr)
        if not args.no_audio:
            print("[R1] Consider --no-audio if Chatterbox is not ready.", file=sys.stderr)

    # --- Pre-warm TTS worker ---
    if speaker is not None and speaker.available():
        print("[R1] Pre-warming TTS worker...")
        t0 = time.perf_counter()
        try:
            speaker.warm()
            dt = (time.perf_counter() - t0) * 1000
            print(f"[R1] TTS worker ready in {dt:.0f} ms")
        except Exception as exc:
            print(f"[R1] TTS pre-warm failed: {type(exc).__name__} — trials will cold-start", file=sys.stderr)

    # --- Resource sampler ---
    sampler = ResourceSampler(evidence_root, interval_seconds=2.0)
    sampler.start()

    raw_path = evidence_root / "raw.ndjson"
    all_records: list[dict[str, Any]] = []
    run_id = f"run-{uuid.uuid4().hex}"

    # --- Determine cohort mode ---
    is_voice_cohort = args.cohort.startswith("voice-")
    phrase_to_wav: dict[str, Path] = {}

    if is_voice_cohort:
        print("[R1] Voice cohort: pre-synthesizing corpus WAVs via Chatterbox...")
        wav_dir = evidence_root / "voice-corpus-wavs"
        if speaker is None or not speaker.available():
            print("[R1] FATAL: Chatterbox speaker not available — required for voice cohort pre-synthesis.", file=sys.stderr)
            sandy.shutdown()
            return 1
        try:
            phrase_to_wav = pre_synthesize_voice_corpus(speaker, corpus_cases, wav_dir)
            print(f"[R1] Pre-synthesized {len(phrase_to_wav)} WAV files to {wav_dir}")
        except Exception as exc:
            print(f"[R1] FATAL: WAV pre-synthesis failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            sandy.shutdown()
            return 1

    def _run_one_trial(case: dict, trial_number: int, trial_type: str) -> dict:
        if is_voice_cohort:
            return run_voice_trial(
                sandy, case, phrase_to_wav,
                trial_number=trial_number, trial_type=trial_type,
                run_id=run_id, no_audio=args.no_audio,
            )
        return run_trial(
            sandy, case, trial_number=trial_number, trial_type=trial_type,
            run_id=run_id, no_audio=args.no_audio,
        )

    try:
        # --- Warm-up trial (excluded from summaries) ---
        print("[R1] Running warm-up trial (excluded from summaries)...")
        warmup_case = corpus_cases[0]
        try:
            _warmup_record = _run_one_trial(warmup_case, trial_number=0, trial_type="warmup")
            print(f"[R1] Warm-up complete. outcome={_warmup_record['outcome']}")
        except Exception as exc:
            print(f"[R1] Warm-up trial failed: {type(exc).__name__}: {exc}", file=sys.stderr)

        # --- Warm trials ---
        import random
        random.seed(42)  # fixed seed for reproducibility
        trial_cases = corpus_cases * (args.warm_trials // len(corpus_cases) + 1)
        trial_cases = trial_cases[:args.warm_trials]
        random.shuffle(trial_cases)

        with raw_path.open("a") as raw_fh:
            for i, case in enumerate(trial_cases, start=1):
                print(f"[R1] Warm trial {i}/{args.warm_trials} case={case['case_id']} ...", end=" ", flush=True)
                try:
                    record = _run_one_trial(case, trial_number=i, trial_type="warm")
                    all_records.append(record)
                    raw_fh.write(json.dumps(record) + "\n")
                    raw_fh.flush()
                    key_ms = record["durations_ms"].get("ollama_ms")
                    print(f"outcome={record['outcome']} ollama={key_ms}ms")
                except Exception as exc:
                    err_record = {
                        "schema_version": SCHEMA_VERSION,
                        "run_id": run_id,
                        "trial_number": i,
                        "trial_type": "warm",
                        "case_id": case["case_id"],
                        "outcome": "harness_error",
                        "error_reason": type(exc).__name__,
                    }
                    all_records.append(err_record)
                    raw_fh.write(json.dumps(err_record) + "\n")
                    raw_fh.flush()
                    print(f"ERROR: {exc}")

            # --- Cold trials ---
            for i in range(args.cold_trials):
                print(f"[R1] Cold trial {i+1}/{args.cold_trials}: restarting TTS worker...")
                if speaker is not None:
                    try:
                        speaker.shutdown()
                    except Exception:
                        pass
                case = corpus_cases[i % len(corpus_cases)]
                try:
                    record = _run_one_trial(case, trial_number=i + 1, trial_type="cold")
                    all_records.append(record)
                    raw_fh.write(json.dumps(record) + "\n")
                    raw_fh.flush()
                    print(f"  outcome={record['outcome']}")
                except Exception as exc:
                    print(f"  ERROR: {exc}", file=sys.stderr)

    finally:
        sampler.stop()

        # --- Cleanup: terminate TTS worker ---
        if speaker is not None:
            try:
                speaker.shutdown()
            except Exception:
                pass

        sandy.shutdown()

    # --- Summary ---
    print("[R1] Computing summary statistics...")
    summary = compute_summary(all_records, fingerprint)
    (evidence_root / "summary.json").write_text(json.dumps(summary, indent=2))

    # --- Privacy scan ---
    print("[R1] Running privacy scan...")
    scan = run_privacy_scan(evidence_root, corpus_data["cases"])
    (evidence_root / "privacy_scan.json").write_text(json.dumps(scan, indent=2))
    if scan["status"] != "PASS":
        print(f"[R1] PRIVACY SCAN FAILED: {scan['violations_count']} violations detected.", file=sys.stderr)

    # --- Artifact inventory ---
    inventory = compute_artifact_inventory(evidence_root)
    (evidence_root / "artifact_inventory_sha256.json").write_text(json.dumps(inventory, indent=2))

    # --- Print summary ---
    print("\n" + "=" * 60)
    print(f"[R1] Run complete: {summary['success_count']}/{summary['total_trials']} successful")
    print(f"[R1] Warm trials: {summary['warm_trials']}")
    if summary.get("exploratory_warning"):
        print(f"[R1] ⚠  {summary['exploratory_warning']}")
    warm_stats = summary.get("warm_stats", {})
    for key, s in warm_stats.items():
        if isinstance(s, dict) and "p50_median" in s:
            ci = s.get("bootstrap_95ci_median_lo"), s.get("bootstrap_95ci_median_hi")
            print(f"[R1]   {key}: median={s['p50_median']}ms p95={s['p95']}ms CI=[{ci[0]},{ci[1]}]ms n={s['n']}")
    print(f"[R1] Privacy scan: {scan['status']}")
    print(f"[R1] Evidence: {evidence_root}")
    print("=" * 60)

    return 0 if scan["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
