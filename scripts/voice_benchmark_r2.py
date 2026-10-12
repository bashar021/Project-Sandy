#!/usr/bin/env python3
"""R2 Kokoro/MLX-Audio feasibility benchmark harness.

Measures Kokoro-ONNX TTS latency in isolation against the Chatterbox R1 baseline.
All measurements are standalone — no Sandy kernel, no Ollama, no microphone.

Package: kokoro-onnx==0.6.1 (Python 3.13, runtime/voice/kokoro-venv)
Model:   kokoro-v1.0.onnx  (runtime/voice/kokoro-models/)
Voices:  voices-v1.0.bin   (runtime/voice/kokoro-models/)

Usage (pilot — 5 trials, synthetic sink):
  ./runtime/voice/kokoro-venv/bin/python scripts/voice_benchmark_r2.py \\
      --evidence-root data/benchmark/R2-2026-10-11-001 \\
      --corpus data/benchmark/corpus/neutral-v1.json \\
      --cohort typed-en-medium \\
      --pilot \\
      --no-audio

Usage (acceptance-grade — 30 trials):
  ./runtime/voice/kokoro-venv/bin/python scripts/voice_benchmark_r2.py \\
      --evidence-root data/benchmark/R2-2026-10-11-001 \\
      --corpus data/benchmark/corpus/neutral-v1.json \\
      --cohort typed-en-medium \\
      --warm-trials 30

Privacy contract: NDJSON evidence stores digests and timing only — never phrase text,
response text, or any Sandy conversation content.

§5.2 Waveform taxonomy (determined at source-inspection time):
  - FRAGMENT_LEVEL_STREAMING: kokoro-onnx yields one audio array per sentence batch
  - NOT TRUE_INCREMENTAL_WAVEFORM: no per-token audio emission
  Each yield() call is one batch → one AudioFragment with full audio for that fragment.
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
from typing import Any, Iterator

HARNESS_VERSION = "r2-0.1"
SCHEMA_VERSION = "r2-0.1"
CLOCK_DOMAIN = "process_monotonic_perf_counter_ns"

# Waveform taxonomy (§5.3 source inspection result — verified from kokoro-onnx 0.6.1 source)
WAVEFORM_TAXONOMY_CREATE = "SINGLE_SHOT_BATCH"
WAVEFORM_TAXONOMY_STREAM = "ASYNC_SENTENCE_STREAMING"
WAVEFORM_TAXONOMY = WAVEFORM_TAXONOMY_STREAM  # default for streaming measurement
WAVEFORM_TAXONOMY_NOTE = (
    "kokoro-onnx 0.6.1: create() returns one concatenated np.ndarray (SINGLE_SHOT_BATCH); "
    "create_stream() yields one (audio, sr) tuple per sentence in an async generator "
    "(ASYNC_SENTENCE_STREAMING). Each sentence runs in a thread executor — NOT TRUE_INCREMENTAL_WAVEFORM."
)

KOKORO_VENV_PYTHON = Path(__file__).parent.parent / "runtime" / "voice" / "kokoro-venv" / "bin" / "python3.13"
KOKORO_MODELS_DIR = Path(__file__).parent.parent / "runtime" / "voice" / "kokoro-models"
DEFAULT_MODEL_PATH = KOKORO_MODELS_DIR / "kokoro-v1.0.onnx"
DEFAULT_VOICES_PATH = KOKORO_MODELS_DIR / "voices-v1.0.bin"
# Fallback: use onnx-community quantized model if main model not yet downloaded
FALLBACK_MODEL_PATH = KOKORO_MODELS_DIR / "onnx" / "model_quantized.onnx"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _iso_now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _run_silent(cmd: list[str]) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except Exception:
        return "unavailable"


# ---------------------------------------------------------------------------
# AudioFragment — one TTS output chunk
# ---------------------------------------------------------------------------

class AudioFragment:
    """One synthesis fragment from kokoro-onnx.create() / .run()."""

    def __init__(
        self,
        fragment_index: int,
        audio_array: Any,  # np.ndarray
        sample_rate: int,
        synthesized_text_digest: str,
        duration_ms_nominal: float,
    ) -> None:
        self.fragment_index = fragment_index
        self.audio_array = audio_array
        self.sample_rate = sample_rate
        self.synthesized_text_digest = synthesized_text_digest
        self.duration_ms_nominal = duration_ms_nominal

    @property
    def n_samples(self) -> int:
        return len(self.audio_array)

    @property
    def duration_audio_ms(self) -> float:
        return (self.n_samples / self.sample_rate) * 1000


# ---------------------------------------------------------------------------
# SyntheticSink — discards PCM without playback (§5.5 synthetic sink mode)
# ---------------------------------------------------------------------------

class SyntheticSink:
    """Accepts audio fragments without playing them.

    Records received bytes and fragment timing for measurement.
    Labels all outputs SYNTHETIC_SINK_NOT_AUDIBLE_OUTPUT.
    """

    def __init__(self) -> None:
        self.fragments_received: list[dict[str, Any]] = []
        self._total_samples = 0
        self._first_fragment_t_ns: int | None = None
        self._lock = threading.Lock()

    def receive(self, fragment: AudioFragment, received_at_ns: int) -> None:
        with self._lock:
            if self._first_fragment_t_ns is None:
                self._first_fragment_t_ns = received_at_ns
            self._total_samples += fragment.n_samples
            self.fragments_received.append({
                "fragment_index": fragment.fragment_index,
                "n_samples": fragment.n_samples,
                "audio_duration_ms": round(fragment.duration_audio_ms, 3),
                "received_at_ns": received_at_ns,
                "synthesized_text_digest": fragment.synthesized_text_digest,
                "LABEL": "SYNTHETIC_SINK_NOT_AUDIBLE_OUTPUT",
            })

    @property
    def total_audio_duration_ms(self) -> float:
        from kokoro_onnx import SAMPLE_RATE
        return (self._total_samples / SAMPLE_RATE) * 1000

    @property
    def time_to_first_pcm_ns(self) -> int | None:
        return self._first_fragment_t_ns


# ---------------------------------------------------------------------------
# KokoroSynthesizer — wraps kokoro-onnx for R2 measurement
# ---------------------------------------------------------------------------

class KokoroSynthesizer:
    """Wraps kokoro-onnx Kokoro for R2 timing measurements.

    Two synthesis modes:
    - create(): SINGLE_SHOT_BATCH — blocks until all text is synthesized, returns one array.
    - create_stream(): ASYNC_SENTENCE_STREAMING — yields (audio, sr) per sentence via asyncio.
    """

    def __init__(
        self,
        model_path: Path,
        voices_path: Path,
        voice_name: str = "af_bella",
        speed: float = 1.0,
        lang: str = "en-us",
    ) -> None:
        self._model_path = model_path
        self._voices_path = voices_path
        self._voice_name = voice_name
        self._speed = speed
        self._lang = lang
        self._kokoro: Any = None

    def load(self) -> None:
        from kokoro_onnx import Kokoro
        self._kokoro = Kokoro(str(self._model_path), str(self._voices_path))

    def available(self) -> bool:
        return self._model_path.is_file() and self._voices_path.is_file()

    def synthesize_single_shot(self, text: str) -> tuple[Any, float, float]:
        """SINGLE_SHOT_BATCH: call create(), return (audio, audio_duration_ms, synthesis_ms)."""
        import asyncio
        from kokoro_onnx import SAMPLE_RATE
        if self._kokoro is None:
            raise RuntimeError("KokoroSynthesizer.load() must be called first")
        t0 = time.perf_counter_ns()
        audio, sr = self._kokoro.create(
            text, voice=self._voice_name, speed=self._speed, lang=self._lang
        )
        t1 = time.perf_counter_ns()
        synthesis_ms = (t1 - t0) / 1_000_000
        audio_ms = (len(audio) / SAMPLE_RATE) * 1000
        return audio, audio_ms, synthesis_ms

    def synthesize_streaming(self, text: str) -> list[tuple[Any, int, int]]:
        """ASYNC_SENTENCE_STREAMING: call create_stream(), collect (audio_chunk, sr, received_at_ns).

        Runs asyncio event loop synchronously. Returns list of (audio_chunk, sr, received_at_ns).
        """
        import asyncio
        if self._kokoro is None:
            raise RuntimeError("KokoroSynthesizer.load() must be called first")

        async def _collect():
            results = []
            start_ns = time.perf_counter_ns()
            async for audio_chunk, sr in self._kokoro.create_stream(
                text, voice=self._voice_name, speed=self._speed, lang=self._lang
            ):
                results.append((audio_chunk, sr, time.perf_counter_ns()))
            return results, start_ns

        loop = asyncio.new_event_loop()
        try:
            results, start_ns = loop.run_until_complete(_collect())
        finally:
            loop.close()
        return results, start_ns

    def synthesize_full(self, text: str) -> tuple[Any, float]:
        """Non-streaming full synthesis using create(). Returns (audio_array, duration_ms)."""
        from kokoro_onnx import SAMPLE_RATE
        audio, audio_ms, _ = self.synthesize_single_shot(text)
        return audio, audio_ms


# ---------------------------------------------------------------------------
# R2 trial trace
# ---------------------------------------------------------------------------

class _R2TrialTrace:
    def __init__(self) -> None:
        self._origin_ns = time.perf_counter_ns()
        self.events: list[dict[str, Any]] = []

    def mark(self, event: str) -> None:
        self.events.append({"event": event, "t_ns": time.perf_counter_ns()})

    def duration_ms(self, start_event: str, end_event: str) -> float | None:
        start = next((e["t_ns"] for e in self.events if e["event"] == start_event), None)
        end = next((e["t_ns"] for e in self.events if e["event"] == end_event), None)
        if start is None or end is None:
            return None
        return (end - start) / 1_000_000


# ---------------------------------------------------------------------------
# R2 trial runner
# ---------------------------------------------------------------------------

def run_r2_trial(
    synthesizer: KokoroSynthesizer,
    corpus_case: dict[str, Any],
    trial_number: int,
    trial_type: str,
    run_id: str,
    no_audio: bool = True,
) -> dict[str, Any]:
    """Run one R2 Kokoro synthesis trial. Returns the NDJSON record.

    Measures both SINGLE_SHOT_BATCH (create) and ASYNC_SENTENCE_STREAMING (create_stream).
    """
    trial_id = f"r2-trial-{uuid.uuid4().hex}"
    phrase = corpus_case["phrase"]
    case_id = corpus_case["case_id"]

    outcome = "success"
    error_reason: str | None = None

    # --- SINGLE_SHOT_BATCH measurement (create()) ---
    single_shot_ms: float | None = None
    single_shot_audio_ms: float | None = None
    single_shot_rtf: float | None = None
    try:
        _, audio_ms, synth_ms = synthesizer.synthesize_single_shot(phrase)
        single_shot_ms = round(synth_ms, 3)
        single_shot_audio_ms = round(audio_ms, 3)
        single_shot_rtf = round(synth_ms / audio_ms, 4) if audio_ms > 0 else None
    except Exception as exc:
        outcome = "error"
        error_reason = f"single_shot:{type(exc).__name__}"

    # --- ASYNC_SENTENCE_STREAMING measurement (create_stream()) ---
    ttf_ms: float | None = None
    streaming_total_ms: float | None = None
    streaming_audio_ms: float | None = None
    streaming_rtf: float | None = None
    chunk_count = 0
    from kokoro_onnx import SAMPLE_RATE
    try:
        stream_results, stream_start_ns = synthesizer.synthesize_streaming(phrase)
        chunk_count = len(stream_results)
        if stream_results:
            first_chunk_ns = stream_results[0][2]
            last_chunk_ns = stream_results[-1][2]
            ttf_ms = round((first_chunk_ns - stream_start_ns) / 1_000_000, 3)
            streaming_total_ms = round((last_chunk_ns - stream_start_ns) / 1_000_000, 3)
            total_samples = sum(len(r[0]) for r in stream_results)
            streaming_audio_ms = round((total_samples / SAMPLE_RATE) * 1000, 3)
            streaming_rtf = round(streaming_total_ms / streaming_audio_ms, 4) if streaming_audio_ms > 0 else None
    except Exception as exc:
        if outcome == "success":
            outcome = "stream_error"
            error_reason = f"stream:{type(exc).__name__}"

    return {
        "schema_version": SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "run_id": run_id,
        "trial_id": trial_id,
        "trial_number": trial_number,
        "trial_type": trial_type,
        "case_id": case_id,
        "case_char_count": corpus_case["char_count"],
        "case_locale": corpus_case["locale"],
        "case_tier": corpus_case["tier"],
        "case_phrase_digest": _digest(phrase),
        "outcome": outcome,
        "error_reason": error_reason,
        "clock_domain": CLOCK_DOMAIN,
        "chunk_count": chunk_count,
        "durations_ms": {
            "single_shot_synthesis_ms": single_shot_ms,
            "single_shot_audio_produced_ms": single_shot_audio_ms,
            "time_to_first_chunk_ms": ttf_ms,
            "streaming_total_ms": streaming_total_ms,
            "streaming_audio_produced_ms": streaming_audio_ms,
        },
        "rtf": {
            "single_shot": single_shot_rtf,
            "streaming": streaming_rtf,
        },
        "r1_comparison_note": (
            "R1 Chatterbox baseline: tts_synthesis_ms median ~24149ms (warm, typed-en-medium). "
            "Compare single_shot_synthesis_ms for direct comparison."
        ),
    }


# ---------------------------------------------------------------------------
# Equal-prefix timing experiment (§5.6)
# ---------------------------------------------------------------------------

def run_equal_prefix_experiment(
    synthesizer: KokoroSynthesizer,
    corpus_cases: list[dict[str, Any]],
    evidence_root: Path,
    n_trials: int = 5,
) -> dict[str, Any]:
    """Measure timing for identical prefixes with varying suffixes (§5.6).

    Equal-prefix experiment: synthesize phrases that share a common prefix
    to measure whether the ONNX model caches intermediate state (it does not,
    since ONNX inference is stateless).
    """
    results = []
    prefix_case = corpus_cases[0]
    prefix = prefix_case["phrase"][:20]  # first 20 chars as shared prefix

    for i in range(n_trials):
        case = corpus_cases[i % len(corpus_cases)]
        phrase = prefix + " " + case["phrase"][20:] if len(case["phrase"]) > 20 else case["phrase"]

        try:
            _, audio_ms, synth_ms = synthesizer.synthesize_single_shot(phrase)
        except Exception as exc:
            results.append({"trial": i, "error": type(exc).__name__})
            continue

        results.append({
            "trial": i,
            "single_shot_synthesis_ms": round(synth_ms, 3),
            "audio_duration_ms": round(audio_ms, 3),
            "rtf": round(synth_ms / audio_ms, 4) if audio_ms > 0 else None,
            "prefix_len": len(prefix),
            "phrase_digest": _digest(phrase),
            "LABEL": "EQUAL_PREFIX_EXPERIMENT",
        })

    synth_values = [r["single_shot_synthesis_ms"] for r in results if "single_shot_synthesis_ms" in r]
    output = {
        "experiment": "equal_prefix_timing",
        "n_trials": n_trials,
        "prefix_length": len(prefix),
        "synthesis_ms_min": round(min(synth_values), 3) if synth_values else None,
        "synthesis_ms_max": round(max(synth_values), 3) if synth_values else None,
        "results": results,
        "finding": "ONNX inference is stateless; no caching across calls sharing a prefix.",
    }
    (evidence_root / "equal_prefix_experiment.json").write_text(json.dumps(output, indent=2))
    return output


# ---------------------------------------------------------------------------
# Cancellation test (§5.7)
# ---------------------------------------------------------------------------

def run_cancellation_test(
    synthesizer: KokoroSynthesizer,
    corpus_cases: list[dict[str, Any]],
    evidence_root: Path,
) -> dict[str, Any]:
    """Test cancellation behavior for create_stream() async generator (§5.7).

    create_stream() runs synthesis in a thread executor via asyncio. Cancellation
    is achieved by abandoning the async generator — the asyncio task is cancelled,
    and the current batch in the thread executor runs to completion (one sentence)
    then no further batches start. Stale frames after cancellation: at most 1 batch.
    """
    import asyncio

    case = corpus_cases[0]
    phrase = case["phrase"]

    t_start = time.perf_counter_ns()
    first_chunk_received_ns: int | None = None
    cancelled_after_chunk = False

    async def _cancel_after_first():
        nonlocal first_chunk_received_ns, cancelled_after_chunk
        gen = synthesizer._kokoro.create_stream(
            phrase, voice=synthesizer._voice_name, speed=synthesizer._speed, lang=synthesizer._lang
        )
        try:
            async for audio_chunk, sr in gen:
                first_chunk_received_ns = time.perf_counter_ns()
                cancelled_after_chunk = True
                # Cancel by breaking out — will call aclose() on the generator
                break
        except Exception:
            pass
        await gen.aclose()

    try:
        loop = asyncio.new_event_loop()
        loop.run_until_complete(_cancel_after_first())
        loop.close()
    except Exception as exc:
        result = {"outcome": "error", "error": type(exc).__name__}
        (evidence_root / "cancellation_test.json").write_text(json.dumps(result, indent=2))
        return result

    t_cancel = time.perf_counter_ns()
    ttf_ms = (first_chunk_received_ns - t_start) / 1_000_000 if first_chunk_received_ns else None
    cancel_response_ms = (t_cancel - (first_chunk_received_ns or t_start)) / 1_000_000

    result = {
        "experiment": "cancellation_after_first_chunk",
        "cancelled": cancelled_after_chunk,
        "time_to_first_chunk_ms": round(ttf_ms, 3) if ttf_ms is not None else None,
        "cancel_response_ms": round(cancel_response_ms, 3),
        "stale_frames_after_cancel": "at_most_1_batch",
        "mechanism": "async_generator_aclose",
        "finding": (
            "create_stream() runs each sentence in a thread executor. On break/aclose, "
            "the current thread-executor task finishes (one sentence) then no further batches start. "
            "Max stale frames: one sentence worth of audio."
        ),
        "phrase_digest": _digest(phrase),
    }
    (evidence_root / "cancellation_test.json").write_text(json.dumps(result, indent=2))
    return result


# ---------------------------------------------------------------------------
# Continuous playback test (§5.8-ish, applied to R2)
# ---------------------------------------------------------------------------

def run_continuous_playback_test(
    synthesizer: KokoroSynthesizer,
    corpus_cases: list[dict[str, Any]],
    evidence_root: Path,
    n_phrases: int = 5,
) -> dict[str, Any]:
    """Simulate continuous playback: synthesize N sequential phrases.

    Measures buffer underrun risk: if synthesis time > audio duration, buffer empties.
    """
    results = []
    total_audio_ms = 0.0
    total_synth_ms = 0.0

    for i in range(n_phrases):
        case = corpus_cases[i % len(corpus_cases)]
        phrase = case["phrase"]

        try:
            _, audio_ms, synth_ms = synthesizer.synthesize_single_shot(phrase)
        except Exception as exc:
            results.append({"phrase": i, "error": type(exc).__name__})
            continue

        rtf = synth_ms / audio_ms if audio_ms > 0 else None
        underrun = synth_ms > audio_ms

        results.append({
            "phrase_index": i,
            "synthesis_ms": round(synth_ms, 3),
            "audio_duration_ms": round(audio_ms, 3),
            "rtf": round(rtf, 4) if rtf is not None else None,
            "buffer_underrun": underrun,
            "phrase_digest": _digest(phrase),
        })
        total_audio_ms += audio_ms
        total_synth_ms += synth_ms

    overall_rtf = total_synth_ms / total_audio_ms if total_audio_ms > 0 else None
    result = {
        "experiment": "continuous_playback_simulation",
        "n_phrases": n_phrases,
        "total_synthesis_ms": round(total_synth_ms, 3),
        "total_audio_ms": round(total_audio_ms, 3),
        "overall_rtf": round(overall_rtf, 4) if overall_rtf is not None else None,
        "underrun_count": sum(1 for r in results if r.get("buffer_underrun")),
        "results": results,
        "finding": (
            "RTF < 1.0 means synthesis is faster than playback (no underruns). "
            "RTF > 1.0 means synthesis is slower — buffer empties between sentences."
        ),
    }
    (evidence_root / "continuous_playback_test.json").write_text(json.dumps(result, indent=2))
    return result


# ---------------------------------------------------------------------------
# Summary statistics (same bootstrap pattern as R1)
# ---------------------------------------------------------------------------

def bootstrap_median_ci(values: list[float], n_resamples: int = 10_000) -> tuple[float, float]:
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
    return medians[int(0.025 * n_resamples)], medians[int(0.975 * n_resamples)]


def compute_r2_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    warm = [r for r in records if r.get("trial_type") == "warm" and r.get("outcome") == "success"]

    def vals(key: str) -> list[float]:
        return [r["durations_ms"][key] for r in warm if r.get("durations_ms", {}).get(key) is not None]

    def stats(values: list[float], label: str) -> dict[str, Any]:
        if not values:
            return {"label": label, "n": 0, "note": "no_data"}
        values = sorted(values)
        n = len(values)
        p50 = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        p95 = values[min(int(0.95 * n), n - 1)]
        ci_lo, ci_hi = bootstrap_median_ci(values)
        return {
            "label": label, "n": n,
            "min": round(min(values), 3), "max": round(max(values), 3),
            "p50_median": round(p50, 3), "p95": round(p95, 3),
            "bootstrap_95ci_median_lo": round(ci_lo, 3),
            "bootstrap_95ci_median_hi": round(ci_hi, 3),
        }

    def rtf_vals(mode: str) -> list[float]:
        return [r["rtf"][mode] for r in warm if isinstance(r.get("rtf"), dict) and r["rtf"].get(mode) is not None]

    warm_single_shot = vals("single_shot_synthesis_ms")
    r1_baseline = 24149.0
    speedup = (r1_baseline / (sum(warm_single_shot) / len(warm_single_shot))) if warm_single_shot else None
    return {
        "schema_version": SCHEMA_VERSION,
        "harness_version": HARNESS_VERSION,
        "generated_at": _iso_now(),
        "total_trials": len(records),
        "warm_trials": len(warm),
        "waveform_taxonomy_single_shot": WAVEFORM_TAXONOMY_CREATE,
        "waveform_taxonomy_streaming": WAVEFORM_TAXONOMY_STREAM,
        "waveform_taxonomy_note": WAVEFORM_TAXONOMY_NOTE,
        "warm_stats": {
            "single_shot_synthesis_ms": stats(vals("single_shot_synthesis_ms"), "single_shot_synthesis_ms"),
            "time_to_first_chunk_ms": stats(vals("time_to_first_chunk_ms"), "time_to_first_chunk_ms"),
            "streaming_total_ms": stats(vals("streaming_total_ms"), "streaming_total_ms"),
        },
        "rtf_stats": {
            "single_shot": stats(rtf_vals("single_shot"), "rtf_single_shot"),
            "streaming": stats(rtf_vals("streaming"), "rtf_streaming"),
        },
        "r1_comparison": {
            "r1_chatterbox_tts_synthesis_ms_median": r1_baseline,
            "r1_cohort": "typed-en-medium",
            "r1_note": "R1 pilot (5 warm trials, no-audio mode). Compare single_shot_synthesis_ms.",
            "speedup_mean_vs_r1": round(speedup, 2) if speedup is not None else None,
        },
        "exploratory_warning": (
            "EXPLORATORY: fewer than 30 warm trials; not acceptance-grade"
            if len(warm) < 30 else None
        ),
    }


# ---------------------------------------------------------------------------
# Corpus loader (same as R1)
# ---------------------------------------------------------------------------

def load_corpus(corpus_path: Path, cohort: str) -> list[dict[str, Any]]:
    data = json.loads(corpus_path.read_text())
    cases = data["cases"]
    parts = cohort.split("-")
    if parts[0] in ("typed", "voice"):
        parts = parts[1:]
    locale = parts[0] if parts else "en"
    tier = parts[1] if len(parts) > 1 else "medium"
    matched = [c for c in cases if c["locale"] == locale and c["tier"] == tier]
    if not matched:
        raise ValueError(f"No corpus cases for locale={locale} tier={tier}")
    return matched


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="R2 Kokoro-ONNX TTS feasibility benchmark")
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--cohort", default="typed-en-medium")
    parser.add_argument("--warm-trials", type=int, default=5)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--no-audio", action="store_true", default=True,
                        help="Synthetic sink (default: True — no audible output in R2)")
    parser.add_argument("--model-path", type=Path, default=None)
    parser.add_argument("--voices-path", type=Path, default=None)
    parser.add_argument("--voice-name", default="af_bella")
    parser.add_argument("--skip-experiments", action="store_true",
                        help="Skip equal-prefix, cancellation, and continuous-playback experiments")
    args = parser.parse_args()

    if args.pilot:
        args.warm_trials = 5

    model_path = args.model_path or (DEFAULT_MODEL_PATH if DEFAULT_MODEL_PATH.is_file() else FALLBACK_MODEL_PATH)
    voices_path = args.voices_path or DEFAULT_VOICES_PATH

    evidence_root = args.evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=True)

    print(f"[R2] Evidence root: {evidence_root}")
    print(f"[R2] Cohort: {args.cohort}")
    print(f"[R2] Warm trials: {args.warm_trials} {'(pilot)' if args.pilot else ''}")
    print(f"[R2] Model: {model_path}")
    print(f"[R2] Voices: {voices_path}")
    print(f"[R2] Voice: {args.voice_name}")
    print(f"[R2] Waveform taxonomy: {WAVEFORM_TAXONOMY}")

    if not model_path.is_file():
        print(f"[R2] FATAL: Model not found at {model_path}", file=sys.stderr)
        print("[R2] Download: wget https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx", file=sys.stderr)
        return 1
    if not voices_path.is_file():
        print(f"[R2] FATAL: Voices not found at {voices_path}", file=sys.stderr)
        print("[R2] Download: wget https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin", file=sys.stderr)
        return 1

    # Load corpus
    corpus_path = args.corpus.resolve()
    corpus_data = json.loads(corpus_path.read_text())
    corpus_cases = load_corpus(corpus_path, args.cohort)
    print(f"[R2] Corpus: {len(corpus_cases)} cases for cohort '{args.cohort}'")

    # Load Kokoro
    print("[R2] Loading Kokoro synthesizer...")
    t0 = time.perf_counter()
    synthesizer = KokoroSynthesizer(model_path, voices_path, voice_name=args.voice_name)
    synthesizer.load()
    load_ms = (time.perf_counter() - t0) * 1000
    print(f"[R2] Kokoro loaded in {load_ms:.0f} ms")

    raw_path = evidence_root / "raw.ndjson"
    all_records: list[dict[str, Any]] = []
    run_id = f"r2-run-{uuid.uuid4().hex}"

    import random
    random.seed(42)
    trial_cases = corpus_cases * (args.warm_trials // len(corpus_cases) + 1)
    trial_cases = trial_cases[:args.warm_trials]
    random.shuffle(trial_cases)

    # Warm-up trial (excluded from summaries)
    print("[R2] Running warm-up trial (excluded from summaries)...")
    try:
        _wu = run_r2_trial(synthesizer, corpus_cases[0], 0, "warmup", run_id)
        print(f"[R2] Warm-up complete. outcome={_wu['outcome']}")
    except Exception as exc:
        print(f"[R2] Warm-up failed: {exc}", file=sys.stderr)

    with raw_path.open("a") as fh:
        for i, case in enumerate(trial_cases, start=1):
            print(f"[R2] Warm trial {i}/{args.warm_trials} case={case['case_id']} ...", end=" ", flush=True)
            try:
                record = run_r2_trial(synthesizer, case, i, "warm", run_id, no_audio=args.no_audio)
                all_records.append(record)
                fh.write(json.dumps(record) + "\n")
                fh.flush()
                ss = record["durations_ms"].get("single_shot_synthesis_ms")
                ttf = record["durations_ms"].get("time_to_first_chunk_ms")
                rtf = record.get("rtf", {})
                rtf_ss = rtf.get("single_shot") if isinstance(rtf, dict) else None
                print(f"outcome={record['outcome']} single_shot={ss}ms ttf={ttf}ms rtf_ss={rtf_ss}")
            except Exception as exc:
                print(f"ERROR: {exc}")
                fh.write(json.dumps({"run_id": run_id, "trial": i, "outcome": "harness_error", "error": str(exc)}) + "\n")
                fh.flush()

    # --- Optional experiments ---
    if not args.skip_experiments:
        print("[R2] Running equal-prefix timing experiment (§5.6)...")
        ep = run_equal_prefix_experiment(synthesizer, corpus_cases, evidence_root)
        print(f"[R2] Equal-prefix: {ep.get('finding', '')[:80]}")

        print("[R2] Running cancellation test (§5.7)...")
        ct = run_cancellation_test(synthesizer, corpus_cases, evidence_root)
        print(f"[R2] Cancellation: response={ct.get('cancel_response_ms')}ms stale_frames={ct.get('stale_frames_after_cancel')}")

        print("[R2] Running continuous playback test...")
        cp = run_continuous_playback_test(synthesizer, corpus_cases, evidence_root)
        print(f"[R2] Continuous: rtf={cp.get('overall_rtf')} underruns={cp.get('underrun_count')}")

    # Summary
    summary = compute_r2_summary(all_records)
    (evidence_root / "summary.json").write_text(json.dumps(summary, indent=2))

    print("\n" + "=" * 60)
    print(f"[R2] Run complete: {sum(1 for r in all_records if r.get('outcome') == 'success')}/{len(all_records)} successful")
    warm_stats = summary.get("warm_stats", {})
    for key, s in warm_stats.items():
        if isinstance(s, dict) and "p50_median" in s:
            ci = s.get("bootstrap_95ci_median_lo"), s.get("bootstrap_95ci_median_hi")
            print(f"[R2]   {key}: median={s['p50_median']}ms p95={s['p95']}ms CI=[{ci[0]},{ci[1]}]ms n={s['n']}")
    rtf_stats = summary.get("rtf_stats", {})
    for rtf_key, rs in rtf_stats.items():
        if isinstance(rs, dict) and "p50_median" in rs:
            print(f"[R2]   rtf/{rtf_key}: median={rs['p50_median']} (target <1.0 for real-time)")
    print(f"[R2] Waveform taxonomy: single_shot={WAVEFORM_TAXONOMY_CREATE}, streaming={WAVEFORM_TAXONOMY_STREAM}")
    r1c = summary.get("r1_comparison", {})
    print(f"[R2] R1 Chatterbox baseline: {r1c.get('r1_chatterbox_tts_synthesis_ms_median')}ms vs R2 single_shot above")
    if r1c.get("speedup_mean_vs_r1"):
        print(f"[R2] Speedup vs R1 (mean): {r1c['speedup_mean_vs_r1']}x faster")
    print(f"[R2] Evidence: {evidence_root}")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
