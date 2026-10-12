"""§5.8 Scheduling Simulation — ISOLATED OFFLINE SIMULATION.

This script simulates the Sandy voice pipeline using synthetic token traces.
It NEVER connects to a live Ollama instance or real audio device.

All outputs are labeled SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT.

Run with:
    PYTHONPATH=src:. ./.venv/bin/python scripts/voice_simulation.py
"""

from __future__ import annotations

import json
import math
import os
import random
import statistics
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Optional

# Use the actual SentenceAssembler from speech_delivery.py
from sandy.providers.voice.speech_delivery import SentenceAssembler

# ---------------------------------------------------------------------------
# Constants / Configuration
# ---------------------------------------------------------------------------

QUEUE_CAPACITY = 2          # Matches SentenceSpeechCoordinator._QUEUE_CAPACITY
CHARS_PER_MS_FACTOR = 0.08  # ~12.5 chars/s speaking rate → chars per audio-ms
SAMPLE_INTERVAL_MS = 100    # Queue occupancy sampling interval
BUFFER_CAPACITY_MS = 5000   # Simulated PCM buffer size (ms)

# TTS synthetic latency: conservative uniform U(5000, 60000) ms
TTS_LATENCY_MIN_MS = 5_000
TTS_LATENCY_MAX_MS = 60_000

OUTPUT_DIR = Path("data/benchmark/simulation")

# ---------------------------------------------------------------------------
# Token Trace Definitions (synthetic, NO real Ollama content)
# ---------------------------------------------------------------------------

WORKLOADS = [
    "fast_initial_slow_rest",
    "slow_first_fast_rest",
    "steady_moderate",
    "bursty",
    "long_sentence_delayed_punctuation",
    "short_conversational",
    "variable_length_mixed",
    "model_stall",
    "tts_stall",
    "concurrent_contention",
]


def _build_token_traces() -> dict[str, list[dict]]:
    """Build synthetic token traces for all 10 workload types."""
    traces: dict[str, list[dict]] = {}

    # fast_initial_slow_rest: First 30% tokens fast (50ms), remaining 70% slow (2500ms)
    tokens = []
    words = ["The", " quick", " brown", " fox", " jumps", " over", " the",
             " lazy", " dog.", " Then", " it", " ran", " back", " again."]
    fast_count = max(1, len(words) * 3 // 10)
    t = 0
    for i, w in enumerate(words):
        tokens.append({"offset_ms": t, "text": w})
        t += 50 if i < fast_count else 2500
    traces["fast_initial_slow_rest"] = tokens

    # slow_first_fast_rest: First 3 tokens delayed (3000ms each), rest burst (30ms)
    tokens = []
    words = ["Hello,", " let", " me", " think.", " Actually,", " the", " answer",
             " is", " simple.", " Yes,", " indeed."]
    t = 0
    for i, w in enumerate(words):
        tokens.append({"offset_ms": t, "text": w})
        t += 3000 if i < 3 else 30
    traces["slow_first_fast_rest"] = tokens

    # steady_moderate: Even 300ms arrival at moderate rate
    tokens = []
    words = ["Sandy", " speaks", " at", " a", " steady", " moderate", " pace",
             " throughout", " the", " entire", " response."]
    t = 0
    for w in words:
        tokens.append({"offset_ms": t, "text": w})
        t += 300
    traces["steady_moderate"] = tokens

    # bursty: Irregular bursts with multi-second gaps
    tokens = []
    pattern = [
        (0, "One"),
        (50, " two"),
        (100, " three."),
        (5000, " Then"),
        (5050, " four"),
        (5100, " five"),
        (5150, " six."),
        (12000, " Finally"),
        (12050, " seven."),
    ]
    for offset, text in pattern:
        tokens.append({"offset_ms": offset, "text": text})
    traces["bursty"] = tokens

    # long_sentence_delayed_punctuation: Long sequence, punctuation only at end
    tokens = []
    t = 0
    long_words = [
        "This", " is", " a", " very", " long", " sentence", " that", " keeps",
        " going", " and", " going", " without", " any", " punctuation", " for",
        " a", " very", " extended", " period", " of", " time", " because",
        " sometimes", " speakers", " do", " this", " when", " they", " are",
        " thinking", " out", " loud", " and", " cannot", " find", " a", " natural",
        " stopping", " point", " until", " the", " very", " end."
    ]
    for w in long_words:
        tokens.append({"offset_ms": t, "text": w})
        t += 150
    traces["long_sentence_delayed_punctuation"] = tokens

    # short_conversational: Short sentences with quick punctuation
    tokens = []
    pattern_words = ["Yes.", " Okay.", " I", " see.", " Got", " it.", " Sure."]
    t = 0
    for w in pattern_words:
        tokens.append({"offset_ms": t, "text": w})
        t += 200
    traces["short_conversational"] = tokens

    # variable_length_mixed: Mix of short, medium, long sentences
    tokens = []
    segments = [
        (0, "Hi."),
        (200, " This is a medium-length sentence that spans several words."),
        (1000, " And here we have another short one."),
        (1500, " This is quite a long sentence that goes on for a while and covers many topics before finally reaching its conclusion."),
    ]
    for base_offset, text in segments:
        for i, word in enumerate(text.split(" ")):
            if i > 0:
                word = " " + word
            tokens.append({"offset_ms": base_offset + i * 100, "text": word})
    traces["variable_length_mixed"] = tokens

    # model_stall: Token stream pauses 5-10s mid-sentence
    tokens = []
    t = 0
    pre_stall = ["The", " calculation", " is"]
    post_stall = [" forty", " two,", " confirmed."]
    for w in pre_stall:
        tokens.append({"offset_ms": t, "text": w})
        t += 100
    # 8000ms stall
    t += 8000
    for w in post_stall:
        tokens.append({"offset_ms": t, "text": w})
        t += 100
    traces["model_stall"] = tokens

    # tts_stall: TTS job takes longer than expected (simulated via extra-high latency flag)
    # We mark this with a special workload that the simulation treats as slow TTS
    tokens = []
    t = 0
    words_tts = ["Sandy", " is", " processing", " the", " request", " now."]
    for w in words_tts:
        tokens.append({"offset_ms": t, "text": w})
        t += 200
    traces["tts_stall"] = tokens

    # concurrent_contention: Simultaneous token arrival + TTS delay
    tokens = []
    t = 0
    words_conc = [
        "First", " fragment.", " Second", " fragment.", " Third", " fragment.",
        " Fourth", " fragment.", " Fifth", " fragment.",
    ]
    for w in words_conc:
        tokens.append({"offset_ms": t, "text": w})
        t += 50  # Very fast arrival to create contention
    traces["concurrent_contention"] = tokens

    return traces


# ---------------------------------------------------------------------------
# Simulation Data Structures
# ---------------------------------------------------------------------------

@dataclass
class FragmentEvent:
    fragment_index: int
    boundary_detection_time_ms: float
    tts_submission_time_ms: float
    pcm_available_time_ms: float
    pcm_duration_ms: float
    text: str


@dataclass
class SimulationResult:
    workload: str
    trace_id: str
    label: str  # Always "SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT"
    tts_latency_model: str
    time_to_first_fragment_ms: float
    time_to_first_pcm_ms: float
    queue_occupancy_timeline: list[dict]   # [{time_ms, occupancy}]
    buffer_underrun_count: int
    fragment_delay_distribution: list[float]  # boundary -> TTS submission delta
    playback_gap_distribution: list[float]    # inter-fragment gap durations
    throughput_audio_per_wall_s: float
    real_time_factor_distribution: list[float]
    fragment_events: list[dict]


# ---------------------------------------------------------------------------
# Core Simulation Engine
# ---------------------------------------------------------------------------

def _sample_tts_latency(workload: str, rng: random.Random) -> float:
    """Return a synthetic TTS latency in ms.

    For tts_stall workload, use upper half of distribution to model stall.
    Otherwise uses the conservative U(5000, 60000) assumption.
    """
    if workload == "tts_stall":
        return rng.uniform(45_000, 60_000)
    return rng.uniform(TTS_LATENCY_MIN_MS, TTS_LATENCY_MAX_MS)


def _estimate_pcm_duration_ms(text: str) -> float:
    """Synthetic PCM duration: text_length × chars_per_ms_factor."""
    return max(500.0, len(text) * (1.0 / CHARS_PER_MS_FACTOR))


def run_simulation(workload: str, tokens: list[dict], rng: random.Random) -> SimulationResult:
    """Run a discrete-event scheduling simulation for one workload.

    Pipeline:
        token_arrival → text_accumulation → sentence_boundary_detection
        → fragment_scheduling (queue_depth ≤ 2) → tts_job_submission
        → pcm_availability → buffer_fill → gap_measurement
    """
    label = "SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT"
    tts_latency_model = (
        f"Conservative uniform U({TTS_LATENCY_MIN_MS}ms, {TTS_LATENCY_MAX_MS}ms) "
        f"per sentence — pre-R2 measurement assumption"
    )

    assembler = SentenceAssembler()

    # --- Phase 1: Token arrival → fragment detection ---
    # We process tokens in offset order and accumulate text.
    # When SentenceAssembler emits a fragment, record the emission time.

    fragment_texts: list[tuple[float, str]] = []  # (detection_time_ms, text)

    sim_wall_ms = 0.0
    trace_id = f"{workload}-sim-001"

    for token in tokens:
        arrival_ms = float(token["offset_ms"])
        text = token["text"]
        sim_wall_ms = max(sim_wall_ms, arrival_ms)

        for emitted in assembler.feed(text):
            fragment_texts.append((sim_wall_ms, emitted))

    # Flush remaining buffer
    for emitted in assembler.flush():
        fragment_texts.append((sim_wall_ms, emitted))

    # --- Phase 2: Fragment scheduling with queue depth enforcement ---
    # Model: queue can hold at most QUEUE_CAPACITY in-flight TTS jobs.
    # If queue is full, TTS submission is delayed until a slot opens.

    # We compute a simulated timeline:
    # - Each fragment has: boundary_time, tts_submit_time, pcm_available_time
    # - TTS jobs run sequentially (single worker) with synthetic latency
    # - PCM buffer is filled as jobs complete

    fragment_events: list[FragmentEvent] = []
    queue_depth_timeline: list[tuple[float, int]] = []  # (time_ms, depth)

    # TTS worker state: tracks when the worker becomes free
    tts_worker_free_ms = 0.0

    # Playback cursor: current wall time when audio playback is consuming
    playback_cursor_ms = 0.0
    buffer_ms = 0.0      # Current PCM buffer level in ms
    underrun_count = 0
    playback_gap_distribution: list[float] = []
    last_pcm_available_ms: Optional[float] = None

    # Queue state: list of (tts_submit_ms, pcm_available_ms) for in-flight jobs
    in_flight: list[tuple[float, float]] = []

    for i, (boundary_time_ms, text) in enumerate(fragment_texts):
        # Queue enforcement: wait until queue has space
        tts_submit_ms = max(boundary_time_ms, tts_worker_free_ms)

        # If queue is full (QUEUE_CAPACITY items in flight that haven't yielded PCM yet),
        # we need to wait for the oldest to complete
        while len(in_flight) >= QUEUE_CAPACITY:
            # Drain the oldest job from the queue
            oldest_submit, oldest_pcm = in_flight.pop(0)
            # We must wait at least until the oldest job's PCM is available
            tts_submit_ms = max(tts_submit_ms, oldest_pcm)

        # TTS synthetic latency
        latency_ms = _sample_tts_latency(workload, rng)
        pcm_available_ms = tts_submit_ms + latency_ms
        pcm_duration_ms = _estimate_pcm_duration_ms(text)

        # Record queue depth at submission time
        queue_depth_timeline.append((tts_submit_ms, len(in_flight) + 1))

        in_flight.append((tts_submit_ms, pcm_available_ms))
        tts_worker_free_ms = pcm_available_ms  # Worker busy until PCM is ready

        # Buffer state update:
        # If buffer runs dry before this PCM arrives, record a gap/underrun
        if last_pcm_available_ms is not None and pcm_available_ms > last_pcm_available_ms + pcm_duration_ms:
            gap_ms = pcm_available_ms - (last_pcm_available_ms + pcm_duration_ms)
            if gap_ms > 0:
                underrun_count += 1
                playback_gap_distribution.append(gap_ms)

        fragment_events.append(FragmentEvent(
            fragment_index=i,
            boundary_detection_time_ms=boundary_time_ms,
            tts_submission_time_ms=tts_submit_ms,
            pcm_available_time_ms=pcm_available_ms,
            pcm_duration_ms=pcm_duration_ms,
            text=text,
        ))

        last_pcm_available_ms = pcm_available_ms

    # --- Phase 3: Compute metrics ---

    if not fragment_events:
        # Empty trace — return zero metrics
        return SimulationResult(
            workload=workload,
            trace_id=trace_id,
            label=label,
            tts_latency_model=tts_latency_model,
            time_to_first_fragment_ms=0.0,
            time_to_first_pcm_ms=0.0,
            queue_occupancy_timeline=[],
            buffer_underrun_count=0,
            fragment_delay_distribution=[],
            playback_gap_distribution=[],
            throughput_audio_per_wall_s=0.0,
            real_time_factor_distribution=[],
            fragment_events=[],
        )

    first_event = fragment_events[0]
    time_to_first_fragment_ms = first_event.boundary_detection_time_ms
    time_to_first_pcm_ms = first_event.pcm_available_time_ms

    # Fragment delay distribution: boundary detection → TTS submission
    fragment_delay_distribution = [
        ev.tts_submission_time_ms - ev.boundary_detection_time_ms
        for ev in fragment_events
    ]

    # Queue occupancy timeline sampled at SAMPLE_INTERVAL_MS intervals
    total_sim_time_ms = max(ev.pcm_available_time_ms for ev in fragment_events)
    queue_occupancy_timeline = []
    sample_t = 0.0
    while sample_t <= total_sim_time_ms + SAMPLE_INTERVAL_MS:
        # Count how many fragments are in flight at this time
        depth = sum(
            1 for ev in fragment_events
            if ev.tts_submission_time_ms <= sample_t < ev.pcm_available_time_ms
        )
        queue_occupancy_timeline.append({"time_ms": sample_t, "occupancy": depth})
        sample_t += SAMPLE_INTERVAL_MS

    # Throughput: total audio produced / total wall time
    total_audio_ms = sum(ev.pcm_duration_ms for ev in fragment_events)
    total_wall_ms = total_sim_time_ms - time_to_first_pcm_ms
    throughput_audio_per_wall_s = (
        (total_audio_ms / 1000.0) / (total_wall_ms / 1000.0)
        if total_wall_ms > 0 else 0.0
    )

    # Real-time factor distribution: audio_ms / wall_ms per fragment
    rtf_distribution = [
        ev.pcm_duration_ms / max(1.0, ev.tts_submission_time_ms - ev.boundary_detection_time_ms + 1)
        for ev in fragment_events
    ]

    return SimulationResult(
        workload=workload,
        trace_id=trace_id,
        label=label,
        tts_latency_model=tts_latency_model,
        time_to_first_fragment_ms=time_to_first_fragment_ms,
        time_to_first_pcm_ms=time_to_first_pcm_ms,
        queue_occupancy_timeline=queue_occupancy_timeline,
        buffer_underrun_count=underrun_count,
        fragment_delay_distribution=fragment_delay_distribution,
        playback_gap_distribution=playback_gap_distribution,
        throughput_audio_per_wall_s=throughput_audio_per_wall_s,
        real_time_factor_distribution=rtf_distribution,
        fragment_events=[asdict(ev) for ev in fragment_events],
    )


# ---------------------------------------------------------------------------
# Summary Computation
# ---------------------------------------------------------------------------

def compute_summary(results: list[SimulationResult]) -> dict:
    """Aggregate per-workload results into a cross-workload summary."""

    def _safe_mean(values: list[float]) -> Optional[float]:
        return statistics.mean(values) if values else None

    def _safe_stdev(values: list[float]) -> Optional[float]:
        return statistics.stdev(values) if len(values) >= 2 else None

    def _safe_median(values: list[float]) -> Optional[float]:
        return statistics.median(values) if values else None

    all_ttff = [r.time_to_first_fragment_ms for r in results]
    all_ttfp = [r.time_to_first_pcm_ms for r in results]
    all_underruns = [r.buffer_underrun_count for r in results]
    all_throughput = [r.throughput_audio_per_wall_s for r in results]
    all_fragment_delays = [d for r in results for d in r.fragment_delay_distribution]
    all_gaps = [g for r in results for g in r.playback_gap_distribution]
    all_rtf = [f for r in results for f in r.real_time_factor_distribution]

    return {
        "label": "SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT",
        "tts_latency_assumption": (
            f"Conservative uniform U({TTS_LATENCY_MIN_MS}ms, {TTS_LATENCY_MAX_MS}ms) — "
            "pre-R2 measurement assumption; replace with empirical distribution when available"
        ),
        "workload_count": len(results),
        "workloads": [r.workload for r in results],
        "time_to_first_fragment_ms": {
            "mean": _safe_mean(all_ttff),
            "median": _safe_median(all_ttff),
            "stdev": _safe_stdev(all_ttff),
            "min": min(all_ttff) if all_ttff else None,
            "max": max(all_ttff) if all_ttff else None,
        },
        "time_to_first_pcm_ms": {
            "mean": _safe_mean(all_ttfp),
            "median": _safe_median(all_ttfp),
            "stdev": _safe_stdev(all_ttfp),
            "min": min(all_ttfp) if all_ttfp else None,
            "max": max(all_ttfp) if all_ttfp else None,
        },
        "buffer_underrun_count": {
            "total": sum(all_underruns),
            "mean_per_workload": _safe_mean([float(u) for u in all_underruns]),
            "max_per_workload": max(all_underruns) if all_underruns else None,
        },
        "throughput_audio_per_wall_s": {
            "mean": _safe_mean(all_throughput),
            "median": _safe_median(all_throughput),
            "stdev": _safe_stdev(all_throughput),
            "min": min(all_throughput) if all_throughput else None,
            "max": max(all_throughput) if all_throughput else None,
        },
        "fragment_delay_distribution_ms": {
            "mean": _safe_mean(all_fragment_delays),
            "median": _safe_median(all_fragment_delays),
            "stdev": _safe_stdev(all_fragment_delays),
            "p95": sorted(all_fragment_delays)[int(0.95 * len(all_fragment_delays))] if all_fragment_delays else None,
        },
        "playback_gap_distribution_ms": {
            "count": len(all_gaps),
            "mean": _safe_mean(all_gaps),
            "median": _safe_median(all_gaps),
            "max": max(all_gaps) if all_gaps else None,
        },
        "real_time_factor_distribution": {
            "mean": _safe_mean(all_rtf),
            "median": _safe_median(all_rtf),
            "stdev": _safe_stdev(all_rtf),
            "min": min(all_rtf) if all_rtf else None,
            "max": max(all_rtf) if all_rtf else None,
        },
        "per_workload": {
            r.workload: {
                "label": r.label,
                "time_to_first_fragment_ms": r.time_to_first_fragment_ms,
                "time_to_first_pcm_ms": r.time_to_first_pcm_ms,
                "buffer_underrun_count": r.buffer_underrun_count,
                "throughput_audio_per_wall_s": r.throughput_audio_per_wall_s,
                "fragment_count": len(r.fragment_events),
                "fragment_delay_mean_ms": _safe_mean(r.fragment_delay_distribution),
                "playback_gap_count": len(r.playback_gap_distribution),
                "rtf_mean": _safe_mean(r.real_time_factor_distribution),
            }
            for r in results
        },
    }


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 72)
    print("Sandy §5.8 Scheduling Simulation")
    print("ISOLATED OFFLINE SIMULATION — No Ollama, No real audio device")
    print("All outputs: SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT")
    print("=" * 72)
    print()
    print(f"TTS latency model: Conservative uniform U({TTS_LATENCY_MIN_MS}ms, {TTS_LATENCY_MAX_MS}ms)")
    print(f"Queue capacity: {QUEUE_CAPACITY} (matches SentenceSpeechCoordinator._QUEUE_CAPACITY)")
    print()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results_path = OUTPUT_DIR / "results.ndjson"
    summary_path = OUTPUT_DIR / "summary.json"

    traces = _build_token_traces()
    rng = random.Random(42)  # Deterministic seed for reproducibility

    all_results: list[SimulationResult] = []

    with open(results_path, "w") as ndjson_f:
        for workload in WORKLOADS:
            tokens = traces.get(workload, [])
            print(f"  Simulating workload: {workload!r} ({len(tokens)} tokens)...")

            result = run_simulation(workload, tokens, rng)
            all_results.append(result)

            # Serialize to NDJSON — convert dataclass to dict
            record = {
                "label": result.label,
                "workload": result.workload,
                "trace_id": result.trace_id,
                "tts_latency_model": result.tts_latency_model,
                "time_to_first_fragment_ms": result.time_to_first_fragment_ms,
                "time_to_first_pcm_ms": result.time_to_first_pcm_ms,
                "queue_occupancy_timeline": result.queue_occupancy_timeline,
                "buffer_underrun_count": result.buffer_underrun_count,
                "fragment_delay_distribution": result.fragment_delay_distribution,
                "playback_gap_distribution": result.playback_gap_distribution,
                "throughput_audio_per_wall_s": result.throughput_audio_per_wall_s,
                "real_time_factor_distribution": result.real_time_factor_distribution,
                "fragment_events": result.fragment_events,
            }
            ndjson_f.write(json.dumps(record) + "\n")

            fcount = len(result.fragment_events)
            print(f"    → fragments={fcount}, "
                  f"ttff={result.time_to_first_fragment_ms:.0f}ms, "
                  f"ttfp={result.time_to_first_pcm_ms:.0f}ms, "
                  f"underruns={result.buffer_underrun_count}, "
                  f"throughput={result.throughput_audio_per_wall_s:.3f}x")

    print()
    print(f"  Results written to: {results_path}")

    summary = compute_summary(all_results)
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"  Summary written to: {summary_path}")
    print()
    print("=" * 72)
    print("SIMULATION COMPLETE — SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT")
    print("=" * 72)
    print()
    print("Cross-workload summary:")
    print(f"  Total workloads simulated: {len(all_results)}")
    ttfp = summary["time_to_first_pcm_ms"]
    print(f"  time_to_first_pcm_ms:  mean={ttfp['mean']:.0f}ms  median={ttfp['median']:.0f}ms")
    ur = summary["buffer_underrun_count"]
    print(f"  buffer_underruns:      total={ur['total']}  mean/workload={ur['mean_per_workload']:.1f}")
    tput = summary["throughput_audio_per_wall_s"]
    print(f"  throughput:            mean={tput['mean']:.3f}x  median={tput['median']:.3f}x")
    rtf = summary["real_time_factor_distribution"]
    print(f"  RTF:                   mean={rtf['mean']:.3f}  median={rtf['median']:.3f}")
    print()
    print("NOTE: These are synthetic scheduling model outputs.")
    print("      Replace TTS latency distribution with empirical R2 measurements.")


if __name__ == "__main__":
    main()
