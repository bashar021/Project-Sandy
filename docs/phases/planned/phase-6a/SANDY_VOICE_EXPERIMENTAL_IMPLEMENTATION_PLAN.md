# Project Sandy — Voice Experimental Implementation Plan

**Document role:** Experimental evidence plan for R1, R2, and isolated R3A.  
**Status:** Planning only. No code, model, dependency, configuration, or benchmark execution is authorized by this document.  
**Target:** Local-first Sandy on the designated Apple Silicon M5 host.  
**Companion production plan:** [SANDY_VOICE_PRODUCTION_ARCHITECTURE_AND_INTEGRATION_PLAN.md](SANDY_VOICE_PRODUCTION_ARCHITECTURE_AND_INTEGRATION_PLAN.md).  
**Archived reference:** [SANDY_REALTIME_STREAMING_VOICE_ARCHITECTURE_PLAN.md](SANDY_REALTIME_STREAMING_VOICE_ARCHITECTURE_PLAN.md), retained unchanged.

## 1. Objective, scope, and decision boundary

The eventual Sandy voice system aims to combine Ollama streaming, trusted conversation authorization, adaptive response fragmentation, local Kokoro/MLX-Audio TTS, continuous PCM playback, and natural low-latency conversation. This document determines whether the necessary model and audio technology can support that future design.

It does **not** authorize provisional CLI text, early speech, partial assistant persistence, PSSC implementation, a TTS replacement, microphone activation, external actions, or changed production behavior. Chatterbox remains Sandy's default spoken-output path throughout these experiments.

```mermaid
flowchart LR
  R1[R1 baseline measurement] --> B[Comparable evidence baseline]
  B --> R2[R2 Kokoro / MLX feasibility]
  B --> R3A[R3A Ollama provider streaming]
  R2 --> T{Viable local TTS decision}
  R3A --> S{Reliable streaming evidence}
  T --> R5[R5 worker/player candidate]
  S --> R3B[R3B trusted integration]
  R3B --> R4[R4 PSSC eligibility]
  R4 --> R6[R6 controlled integration]
  R5 --> R6
```

`R2` and `R3A` are independent, separately approvable experiments after their own prerequisites. They are shown in preferred execution order, not as a hard dependency chain. R3B requires R3A success. R5 requires a viable TTS decision. R6 requires selected-architecture evidence from both tracks.

## 2. Repository-grounded implementation audit

### 2.1 Classification legend

| Classification | Meaning |
| --- | --- |
| `VERIFIED_IN_CODE` | Directly inspected in this repository. |
| `DOCUMENTED_EXTERNALLY` | Supported by a named upstream document but not validated in Sandy. |
| `REQUIRES_EXPERIMENT` | Cannot be established without the planned measurement. |
| `UNKNOWN` | Not established from code or reliable external documentation. |

### 2.2 Current facts and assumptions

| Topic | Classification | Evidence and consequence |
| --- | --- | --- |
| Model interface is final-response-only | `VERIFIED_IN_CODE` | `src/sandy/providers/models/interface.py::ModelInterface.generate()` is synchronous; R3A must be additive. |
| Ollama requests a final response | `VERIFIED_IN_CODE` | `src/sandy/providers/models/providers/ollama.py::OllamaAdapter.generate()` submits `stream: false`. |
| Ollama supports NDJSON streaming | `DOCUMENTED_EXTERNALLY` | Official Ollama API documentation describes streamed `/api/chat` output; exact behavior must be exercised in R3A. |
| Conversation persistence is final-message based | `VERIFIED_IN_CODE` | `ConversationService.send_message()` persists the user message then one final assistant message on successful paths. |
| Presentation policy can run after conversation return | `VERIFIED_IN_CODE` | `InteractionService.handle_text()` performs route/presentation work around the conversation service. |
| Current sentence delivery is safe model streaming | `VERIFIED_IN_CODE` (negative) | `SentenceSpeechCoordinator.deliver_fragments()` accepts externally trusted fragments; production callers provide completed response text. |
| Chatterbox worker is persistent | `VERIFIED_IN_CODE` | `scripts/sandy_chatterbox_tts.py` loads a model once and serves newline-delimited JSON over stdin/stdout. |
| Chatterbox uses full-WAV synthesis | `VERIFIED_IN_CODE` | Current speaker flow creates/playbacks validated WAV artifacts; it is not framed PCM streaming. |
| Current player can observe playback start | `VERIFIED_IN_CODE` | `SentenceSpeechCoordinator` records `first_playback_started` around `speaker.play_path()`. Physical speaker emission is not proven. |
| Local capture/STT path exists | `VERIFIED_IN_CODE` | `providers/voice/local.py` and `cognition/context/local_voice.py` provide local capture/transcript boundary. |
| Whisper initialization/decoder timing are separately observable now | `UNKNOWN` | Existing voice trace has coarse stages; R1 must add safe stage instrumentation. |
| Existing diagnostics are bounded/sanitized | `VERIFIED_IN_CODE` | `src/sandy/operations/observability.py` forwards bounded safe operational events through PersistenceService. |
| Existing tests support isolated subprocess work | `VERIFIED_IN_CODE` | Persistence, Gate 4/5, security, and voice tests use isolated roots/subprocesses. |
| Kokoro/MLX compatibility and version behavior | `REQUIRES_EXPERIMENT` | No installed/validated Kokoro integration is evidence. |
| Kokoro true incremental waveform output | `REQUIRES_EXPERIMENT` | API/generator naming alone cannot prove source-level incremental waveform production. |
| M5 continuous speech feasibility with Ollama contention | `REQUIRES_EXPERIMENT` | Requires exact model, configuration, and host evidence. |

### 2.3 Existing timing and isolation capabilities

`src/sandy/interfaces/cli/cli.py::_VoiceLatencyTrace` and `src/sandy/providers/voice/speech_delivery.py::SpeechDeliveryResult` demonstrate a safe starting point for content-free local timing. `SentenceSpeechCoordinator` already bounds its queue at two jobs and removes temporary artifacts on cancellation/failure. These facts do not establish full end-to-end timing correctness or real audible-device timing.

All experimental artifacts must use a new isolated data/evidence root. Existing personal-production and development roots are never benchmark targets. Feature flags are disabled by default. A rollback returns to existing final-response text plus Chatterbox WAV behavior.

## 3. Shared measurement, privacy, and statistical contract

### 3.1 Release and environment fingerprint

Every benchmark session produces one immutable JSON fingerprint containing:

- Git commit, worktree digest/status, schema version, and selected branch;
- hardware model, Apple Silicon generation, physical memory, macOS version/build, and power-source state;
- Python executable/version, package-lock or installed-package digest, Ollama version, selected model name/tag/quantization/context options;
- Chatterbox or Kokoro engine package/version, model/voice asset digest, configured device/runtime flags;
- benchmark harness revision, safe configuration identity/digest, isolated root identity, and test corpus digest;
- measurement tools and sampling intervals.

The fingerprint must be checked before and after a session. Any changed release, model asset, voice, power mode, or harness changes invalidate comparison with a previous session unless explicitly treated as a new cohort.

### 3.2 Timing semantics and clock rules

Use a process-local monotonic high-resolution clock (`time.perf_counter_ns()` or equivalent) for durations. A timestamp comparison is valid only when both events use the same clock domain, or a calibrated cross-process handshake establishes a bounded offset.

| Event class | Directness | Timing rule |
| --- | --- | --- |
| In-process method entry/exit | Directly observed | Same process monotonic clock; subtractable. |
| Parent writes worker request / receives worker acknowledgement | Directly observed at parent | Measure parent-side round trip; do not claim internal worker duration. |
| Worker internal stage | Direct only if worker reports its own monotonic duration | Record duration, not absolute timestamp comparison, unless calibration is documented. |
| `play_path()` invocation | Directly observed | It is playback submission, not physical acoustic onset. |
| Device callback / hardware clock | Direct only with documented device callback | May represent device acceptance; physical sound remains outside software proof. |
| Model loaded | Direct only if adapter/runtime exposes it | Otherwise `NOT_OBSERVABLE`; never infer from low latency alone. |

Safe fallback where exact timing is unavailable: record the nearest enclosing direct boundary, mark the stage `INFERRED_BOUNDARY` or `NOT_OBSERVABLE`, and exclude it from precise stage-duration arithmetic. Never subtract timestamps from unrelated process monotonic clocks.

### 3.3 Privacy-safe evidence

- Benchmark corpus uses reviewed neutral synthetic phrases identified only by case ID and corpus digest.
- Store character count, token estimate, locale label, punctuation class, and salted/digest reference; do not store phrase, transcript, response, raw model output, audio, prompt, memory, calendar, or secrets in standard logs.
- Optional audio retained for listening review stays under the isolated evidence root, has explicit retention metadata, restrictive permissions, and is deleted at campaign close unless an owner explicitly retains it.
- Exceptions become allowlisted reason codes plus stack-trace digest; no raw exception string is persisted by default.
- Resource sampling captures process IDs, numeric resource measures, and safe engine labels only.

### 3.4 Pre-registered statistical policy

| Category | Pilot | Minimum acceptance evidence | Reporting |
| --- | ---: | ---: | --- |
| Warm deterministic/local case | 5 | 30 successful trials per cohort | median, p90, p95, min/max, mean, standard deviation, bootstrap 95% CI for median/p95 where stable. |
| Cold start | 3 | 10 independent cold trials when feasible | all raw observations, median/range; explicitly exploratory if fewer than 10. |
| Failure/cancellation | 10 | 30 attempts per deterministic failure class | success/failure count and Wilson 95% interval. |
| Subjective listening | 3 pilot listeners | sample size set before study | individual ratings, aggregate and protocol limits. |

Thirty observations can support exploratory p95 estimates but **cannot** establish a robust production p99/tail guarantee. Report empirical p99 only as an order statistic with sample-count warning. Preserve all raw observations. Outliers are never silently removed: report all-values metrics and, if pre-registered, a secondary robust summary with documented exclusion reason. Timeouts are censored failures, included in failure rate and reported separately from completed-latency distributions. Repeated sessions must use randomized/interleaved case order and record session identity.

### 3.5 Fair-comparison controls

Compare Chatterbox and Kokoro only when corpus case, text length, locale, voice parameters, output sample format, warm/cold definition, model residency definition, power mode, background load, and measurement boundary are equivalent or explicitly labeled non-comparable.

Control and record:

- fixed response text and length tier; voice identity/configuration; audio sample rate/format;
- cold versus warm state, model cache/residency process state, and pre-warm procedure;
- thermal state, ambient/background load, battery/AC state, Low Power Mode, display/sleep state;
- CPU/GPU/unified-memory pressure sampling cadence and tool;
- Ollama model name/quantization/context options and whether it is idle or concurrently generating;
- randomized benchmark order to prevent thermal drift from favoring one engine.

### 3.6 Performance targets

Performance targets for this experimental plan are provisional planning values, not proven service-level objectives. No target below is a deployment commitment. Targets are used to define "sufficient improvement" criteria for R2 acceptance and to bound simulation workloads in §5.8.

### 3.6A Aspirational user-experience targets (provisional, not proven SLOs)

All targets below are contingent on the R1 baseline, the exact hardware fingerprint, Ollama model and quantization, and system load. No target is a contract until it has been pre-registered in a frozen §3.7 manifest, measured in at least 30 warm trials, and confirmed at the stated percentile with documented bootstrap 95% confidence intervals.

| Metric | Proposed target | Measurability |
| --- | --- | --- |
| Warm capture-complete to playback-submission latency (`capture.completed` → `playback.submitted`) | ≤ 2.0 s | Direct: `playback.submitted` minus `capture.completed` (§4.2 event names; `playback.submitted` maps to `SpeechDeliveryResult.first_playback_started`). This interval covers STT → interaction → conversation → Ollama → validation → TTS, but excludes the time the user spent speaking and excludes physical acoustic onset. It is **not** true end-to-end latency. True end-to-end would start when the user finishes speaking (not when capture processing returns) and end at physical speaker emission; both boundaries require device callbacks not yet available. Cold-start trials excluded; warm cohort only after documented pre-warm procedure. |
| Short-fragment first PCM ready (text fragment enters TTS → first PCM data available at application layer) | ≤ 500 ms | Direct: measured from TTS request submission to first PCM byte or synthesized WAV validated; applicable to R2 Kokoro only — Chatterbox baseline will document its own observed equivalent. |
| Sustained TTS real-time factor under Ollama contention | ≤ 0.7 (synthesis_wall_time_seconds / produced_audio_duration_seconds) | Direct: measured during concurrent fixed-load Ollama workload cohort. `synthesis_wall_time_seconds` is the wall-clock time spent running synthesis; `produced_audio_duration_seconds` is the playback duration of the resulting audio. RTF < 1.0 means synthesis is faster than real-time; RTF > 1.0 sustained means synthesis is slower than real-time — if sustained long enough to exhaust buffered audio, playback underruns will occur (whether they occur depends on buffer depth and how long the elevated RTF persists, not on a single-interval RTF value). A target of 0.7 provides a nominal headroom margin against brief RTF spikes; the margin assumption requires empirical verification. |
| Inter-fragment audible gap | ≤ 150 ms at p95 | Proxy: gap between `playback.completed` for fragment N and `playback.submitted` for fragment N+1; physical silence duration requires owner listening confirmation. Sample count: minimum 30 consecutive-fragment pairs across mixed-length workloads. |
| Controlled continuous playback underruns | Zero PCM underruns in 60-second synthetic-sink test | Direct: underrun counter in the synthetic-sink harness (§5.5); applicable only to the synthetic sink mode — audible device underruns require separate owner-confirmed listening review. |
| Speech cancellation responsiveness | Queued audio rejected immediately; no post-barrier PCM submitted | Direct: measured as time from cancellation request to confirmed queue drain; stale-frame submission count must be zero in deterministic tests. |

**Disclosure of hidden cold-start effects:** Any target involving model latency conflates cold-start (model not yet resident) with warm latency (model cached). Cold-start trials must form a separate, labeled cohort. The current Chatterbox worker warm-up is approximately 10.6 s (observed in TTS review); first-turn speech latency before warm-up completion cannot satisfy a 2.0-second target. All warm targets assume the worker warm-up exclusion procedure from §4.3 is followed.

**Disclosure of metric scope and naming:** The 2.0-second target measures `capture.completed` → `playback.submitted` — a software-internal interval, not true end-to-end user-perceived latency. `playback.submitted` records the moment `play_path()` is entered (stored in `SpeechDeliveryResult` as `first_playback_started`); it is not physical acoustic onset. Do not confuse it with `playback.started` (§4.2), which is the uncertain player-callback boundary classified as `INFERRED_BOUNDARY`. True end-to-end latency encompasses the user-speech duration before `capture.completed` and the acoustic-onset delay after `playback.submitted`; neither boundary is directly observable without device callbacks. Reports must name this metric `capture_complete_to_playback_submission` and must not describe it as end-to-end or audible-onset latency.

### 3.6B Minimum acceptable improvement for R2 (Kokoro versus Chatterbox)

R2 PASS for the "materially faster" criterion requires:

1. **Warm cohort equivalence:** both engines must use identical corpus cases, text lengths, locale, voice parameters, output sample format, and system load conditions as specified in §3.5. Any non-equivalent dimension is labeled a different cohort and excluded from the primary comparison.
2. **Cold cohort equivalence:** separate cold-start cohorts with the same documented teardown/restart procedure. Cold comparison is reported separately from warm.
3. **Statistical comparison method:** Let D = median(Kokoro_warm_latency) − median(Chatterbox_warm_latency) for the same length tier, computed via bootstrap resampling (10 000 resamples). "Meaningful improvement" is defined by the single criterion:

   > CI_upper(D) < −Δ_min

   where CI_upper is the upper bound of the bootstrap 95% confidence interval for D, and Δ_min is the pre-registered minimum absolute advantage frozen in the §3.7 manifest before measurement begins. This criterion simultaneously requires statistical significance (the whole interval is negative) and practical meaningfulness (even the most conservative end of the interval exceeds the minimum threshold). No separate point-estimate check is needed — CI_upper < −Δ_min implies D < −Δ_min.
   - Result where CI_upper ∈ (−Δ_min, 0): statistically favours Kokoro but practical improvement not established — INCONCLUSIVE.
   - Result where CI_upper ≥ 0: improvement not statistically established — INCONCLUSIVE or FAIL depending on §3.6C safety status.
4. **No arbitrary single-percentage threshold:** only CI_upper(D) < −Δ_min (with Δ_min pre-registered in the §3.7 manifest) qualifies as PASS for the "materially faster" criterion. Percentage improvements are not used as acceptance criteria.
5. **Real-time factor comparison:** R2 must separately demonstrate that Kokoro's real-time factor under concurrent Ollama load is at or below the pre-registered threshold (§3.6A target: ≤ 0.7); Chatterbox's observed real-time factor is reported as the baseline reference.
6. **Minimum sample size:** 30 warm trials per engine per length tier. Smaller samples produce exploratory results only.

### 3.6C Hard safety and reliability requirements (non-negotiable)

These requirements are pass/fail with no partial credit. Any single violation is a FAIL for the associated experiment run.

| Requirement | Verification method |
| --- | --- |
| No content leakage into benchmark logs | Privacy scan of all NDJSON evidence files; zero occurrences of transcript, response, prompt, or model output text. |
| No unauthorized network activity | Network monitor or firewall log during R2; all Kokoro/MLX requests must resolve to local filesystem only. |
| No production model or TTS defaults changed | Diff of production configuration before and after each experiment; must match. |
| No unbounded queues or memory growth | RSS/unified-memory sampling for duration of continuous playback test; no monotonic growth trend exceeding pre-registered threshold. |
| No stale audio after cancellation | Deterministic cancellation tests: zero stale frames accepted into play queue after cancellation boundary. |
| No duplicate or partial assistant persistence | Persistence audit after each R1 trial: exactly one assistant message persisted per turn; no partial content. |
| No unsupported streaming capability claims | All waveform classifications from §5.3 must be supported by source inspection plus timing evidence; no claim may exceed `FRAGMENT_LEVEL_STREAMING` without `TRUE_INCREMENTAL_WAVEFORM` proof. |

### 3.7 Pre-execution acceptance manifest

A complete, owner-approved manifest must be frozen **before** R1, R2, or R3A benchmarking begins. Each experiment has its own manifest instance. Changing a threshold after reviewing results requires a new manifest version; the original is preserved and the new run is a separate cohort — the original experiment cannot retroactively pass under the new thresholds.

### 3.7A Manifest schema

The following schema must be completed in YAML or JSON format and stored alongside the experiment evidence root. After the manifest file is complete and owner-approved, compute its SHA-256 digest and store it in a **separate companion file** named `manifest.sha256` (containing only the hex digest and filename, e.g. `sha256sum manifest.yaml > manifest.sha256`). Do not embed the digest inside the manifest file itself — a file cannot contain its own hash.

```yaml
# SANDY Voice Experiment Pre-Execution Acceptance Manifest
# After this file is complete and approved, run: sha256sum manifest.yaml > manifest.sha256
manifest_version: "1.0"
# manifest_digest is stored in manifest.sha256, NOT here — embedding a file's own hash is circular.

experiment_id: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL     # e.g. "R1-2026-10-10-001"
repository_commit: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL # full git SHA
hardware_fingerprint:
  machine_model: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL   # e.g. "MacBook Pro M5"
  apple_silicon_generation: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  physical_memory_gb: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  macos_version: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  power_source: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL    # "AC" or "battery"

engine_versions:
  python: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  ollama: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  ollama_model_name: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  ollama_model_quantization: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  chatterbox_package_version: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # required: R1 and R2 baseline; not applicable to R3A (set to null)
  kokoro_package_version: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL      # required: R2 only; must be null for R1 and R3A manifests
  mlx_audio_version: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL           # required: R2 only; must be null for R1 and R3A manifests

corpus_digest: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # SHA-256 of the benchmark corpus file

cohort_definitions:
  warm_pre_warm_procedure: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # textual description
  cold_teardown_procedure: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # textual description
  warm_cohort_exclusion_rule: "first trial after pre-warm is excluded from summaries"

# Fields below are annotated with which experiments they apply to.
# NOT_APPLICABLE fields must be set to null in that experiment's manifest
# and do not block approval of the unrelated experiment.

sample_counts:
  # Universal
  warm_trials_per_cohort_minimum: 30         # R1 and R2; NOT_APPLICABLE for R3A (use deterministic test counts instead)
  cold_trials_per_cohort_minimum: 10         # R1 and R2; NOT_APPLICABLE for R3A
  # R2 only
  cancellation_attempts_minimum: 30          # R2 and R3A cancellation tests; NOT_APPLICABLE for R1
  sequential_fragment_pairs_minimum: 30      # R2 gap measurement; NOT_APPLICABLE for R1 and R3A
  # R3A only
  deterministic_parser_test_cases_minimum: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # R3A; NOT_APPLICABLE for R1/R2

timeout_limits:
  # Universal
  per_trial_wall_time_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  total_session_timeout_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  # R1 and R2 only
  ollama_idle_timeout_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL   # NOT_APPLICABLE for R3A (mock transport)
  tts_synthesis_timeout_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL # NOT_APPLICABLE for R3A
  # R3A only
  ndjson_idle_timeout_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL   # R3A; NOT_APPLICABLE for R1/R2
  ndjson_total_deadline_seconds: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL # R3A; NOT_APPLICABLE for R1/R2

queue_limits:
  # R1 and R2 only (voice playback pipeline)
  max_speech_queue_depth: 2                  # matches SentenceSpeechCoordinator bound; NOT_APPLICABLE for R3A
  max_synthesis_jobs_concurrent: 1           # NOT_APPLICABLE for R3A
  # R3A only
  max_ndjson_event_count: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL        # R3A; NOT_APPLICABLE for R1/R2
  max_ndjson_aggregate_bytes: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL    # R3A; NOT_APPLICABLE for R1/R2

memory_limits:
  # Universal
  rss_growth_ceiling_mb_per_minute: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
  unified_memory_ceiling_mb: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL

latency_thresholds:
  # R1 and R2
  warm_capture_complete_to_playback_submission_ms: 2000  # §3.6A; NOT true end-to-end latency; NOT_APPLICABLE for R3A
  tts_real_time_factor_max: 0.70                         # §3.6A; under Ollama contention; NOT_APPLICABLE for R3A
  # R2 only
  short_fragment_first_pcm_ms: 500                       # §3.6A; NOT_APPLICABLE for R1 and R3A

cancellation_thresholds:
  # R2 and R3A
  max_stale_frames_after_barrier: 0                      # NOT_APPLICABLE for R1
  max_cancellation_response_ms: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # R2 and R3A; NOT_APPLICABLE for R1

underrun_gap_thresholds:
  # R2 only
  synthetic_sink_underruns_60s_max: 0                    # NOT_APPLICABLE for R1 and R3A
  inter_fragment_gap_p95_ms: 150                         # §3.6A; audible confirmation separate; NOT_APPLICABLE for R1 and R3A

statistical_comparison_method:
  primary: "bootstrap 95% CI for median difference (10000 resamples)"
  meaningful_improvement_min_absolute_ms: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # Δ_min; e.g. 500; R2 only — NOT_APPLICABLE for R1/R3A
  significance_criterion: "CI_upper(D) < -meaningful_improvement_min_absolute_ms"  # single conservative criterion per §3.6B

failure_classification:
  PASS: "all non-PENDING thresholds met; all §3.6C safety requirements met; cleanup verified"
  FAIL: "any §3.6C safety requirement violated; or any pre-registered threshold exceeded; or content leak detected; or cross-clock arithmetic performed"
  INCONCLUSIVE: "insufficient sample count; non-equivalent cohort conditions; unexplained outlier dominates distribution without documented cause"

required_evidence_artifacts:
  - fingerprint.json
  - raw.ndjson
  - resource.ndjson
  - summary.json
  - privacy_scan.json
  - artifact_inventory_sha256.json
  - manifest.sha256  # external SHA-256 of the frozen manifest file (see §3.7A)

approval_identity: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL  # owner name / identifier
approval_timestamp: REQUIRES_PRE_EXECUTION_OWNER_APPROVAL
```

### 3.7B Anti-gaming rule

If any threshold in this manifest is changed after experiment results have been reviewed:

1. The original manifest file must be preserved with its original digest.
2. A new manifest version (e.g., `1.1`) must be created with all changes documented and a new `approval_timestamp`.
3. All runs under the new manifest form a new, labeled cohort (`R1-revised-001`).
4. The original cohort (`R1-001`) cannot retroactively pass or fail under the new thresholds.
5. This rule applies to any threshold, definition, or scope change, including changes that would make acceptance easier.

### 3.7C Outcome definitions

| Outcome | Criteria |
| --- | --- |
| **PASS** | All pre-registered thresholds met at required sample counts; all §3.6C hard safety requirements verified; fingerprint unchanged; cleanup confirmed; evidence artifacts complete and digested. |
| **FAIL** | Any §3.6C safety requirement violated; any pre-registered latency, memory, queue, or underrun threshold exceeded at the declared percentile; content leak detected; cross-clock arithmetic invalidated; cleanup failure. |
| **INCONCLUSIVE** | Sample count below minimum (report as exploratory only); cohort conditions non-equivalent; manifest incomplete at time of measurement; unexplained outlier exceeds 3× IQR without documented physical cause; contradictory outcome between two measurement boundaries. |

## 4. R1 — Current Sandy baseline instrumentation

### 4.1 Goal

Produce a reproducible content-free latency decomposition for the existing voice path:

```text
microphone capture → Whisper.cpp → InteractionService → ConversationService
→ Ollama → final response validation → CLI output → Chatterbox → WAV → player
```

R1 does not alter authority, prompt construction, output, persistence, or engine choice.

### 4.2 Proposed instrumentation contract

The following event names are proposed. Each record includes `run_id`, `turn_id`, `clock_domain`, `observability`, `outcome`, and safe size metadata.

| Event | Location / owner | Directness |
| --- | --- | --- |
| `capture.requested` | CLI/local capture adapter | Direct. |
| `capture.started` | source helper acknowledgement, if available | Direct only if helper confirms. |
| `capture.completed` | bounded capture returns artifact/status | Direct. |
| `stt.provider_started` | `WhisperCppSpeechProvider` request entry | Direct. |
| `stt.model_ready` | only if provider exposes readiness | `NOT_OBSERVABLE` unless exposed. |
| `stt.completed` | transcript classification returned | Direct. |
| `interaction.started/completed` | `InteractionService.handle_text()` | Direct. |
| `conversation.started/completed` | `ConversationService.send_message()` | Direct. |
| `ollama.request_started` | adapter immediately before request | Direct. |
| `ollama.first_byte` | transport callback, if implemented | `REQUIRES_R3A` otherwise unavailable. |
| `ollama.completed` | current response body read/validated | Direct. |
| `model.loaded` | provider-specific runtime indicator | Usually `NOT_OBSERVABLE`; do not infer. |
| `final_validation.started/completed` | existing final response safety/normalization boundary | Direct when entry points are identified. |
| `cli.text_emitted` | successful final `stdout` write/flush | Direct submission, not terminal rendering. |
| `tts.worker_request_written` | parent Chatterbox request write | Direct. |
| `tts.worker_ready` | worker startup handshake | Direct when present; otherwise process-start-to-first-response only. |
| `tts.model_ready` | worker explicit model-load acknowledgement | Direct only after worker adds a safe readiness event. |
| `tts.synthesis_completed` | worker response returned | Direct parent-side receipt. |
| `wav.validated` | WAV artifact validates/opens | Direct. |
| `playback.submitted` | `speaker.play_path()` entered | Direct. |
| `playback.started` | player callback/ack, if exposed | Otherwise `INFERRED_BOUNDARY`. |
| `playback.completed` | player returns normally | Direct completion of software player, not speaker membrane. |

Cross-process Chatterbox durations must be reported as parent request-to-receipt unless the worker includes its own duration tagged with the worker clock domain. R1 must never combine raw absolute timestamps from parent and worker clocks.

### 4.3 R1 setup, fixtures, and matrix

Prerequisites: approved local microphone test scope if capture is included; installed current Chatterbox environment; local Ollama model already configured; isolated evidence root; no live Agency/provider operations; a feature flag that emits content-free timing only.

Benchmark corpus is generated/reviewed neutral text. Voice trials and typed-equivalent trials use distinct cohort labels; typed runs do not claim microphone/STT performance.

| Cohort | Input | Final response tier | Cold trials | Warm trials |
| --- | --- | --- | ---: | ---: |
| `voice-en-short` | local fixed recording | short | 3–10 | 30 |
| `voice-en-medium` | local fixed recording | medium | 3–10 | 30 |
| `voice-hi-short` | local fixed recording | short | 3–10 | 30 |
| `voice-hinglish-medium` | local fixed recording | medium | 3–10 | 30 |
| `typed-en-medium` | fixed typed input | medium | 3–10 | 30 |

Cold trials are independent worker/model starts according to a documented teardown procedure. If costly/unsafe to repeat, report fewer than ten as exploratory, not acceptance-grade. Warm trials begin only after a single documented warm-up that is excluded from summaries.

### 4.4 Proposed command templates and outputs

No R1 command is currently verified as executable because the benchmark harness does not yet exist. A future implementation may expose a command shaped like:

```bash
# PROPOSED — not currently implemented or authorized
PYTHONPATH=src:. ./.venv/bin/python scripts/voice_benchmark.py \
  --engine chatterbox --corpus neutral-v1 --mode warm --isolated-root /path/to/root
```

Expected evidence, not current output: `fingerprint.json`, `raw.ndjson`, `resource.ndjson`, `summary.json`, `privacy_scan.json`, and artifact inventory with SHA-256 digests.

### 4.5 R1 acceptance, failure, cleanup, rollback

R1 uses the global three-outcome model from §3.7C (PASS / INCONCLUSIVE / FAIL). Instrumentation coverage is recorded as a separate evidence-quality attribute, not a distinct outcome, to prevent a technically incomplete run from receiving an ambiguous intermediate classification.

| Outcome | Criteria |
| --- | --- |
| PASS | Fingerprint valid; stage semantics correct; raw safe records complete; cold/warm cohorts distinct; no changed functional result/persistence; cleanup verified. Evidence-quality attribute records any `NOT_OBSERVABLE` stages. |
| INCONCLUSIVE | Any required direct stage is unavailable without prior labeling (unlabeled `NOT_OBSERVABLE`); aggregate boundary not reproducible; manifest incomplete at time of measurement; unexplained outlier dominates. |
| FAIL | Content leak, altered final answer/persistence, invalid cross-clock calculation, unbounded artifact/process leak, or benchmark root safety failure. |

**Evidence-quality attribute:** When a direct stage is `NOT_OBSERVABLE` and correctly labeled before the run, the run is still PASS-eligible. Record `instrumentation_gaps: [list of NOT_OBSERVABLE stages]` in `summary.json`. This is an evidence-quality note, not an outcome modifier.

Cleanup terminates benchmark-owned children, removes temporary WAV/capture files, retains only approved evidence, releases runtime lock, and verifies no runner-owned process remains. Rollback disables/removes the benchmark flag only; it leaves the Chatterbox default untouched.

## 5. R2 — Exact Kokoro / MLX-Audio feasibility

### 5.1 Goal

Determine, through version-specific source review and local measurement, whether the exact selected Kokoro/MLX-Audio candidate is compatible, local-only, sufficiently fast, cancellable, memory-stable, and able to support continuous playback design choices. R2 does not replace Chatterbox.

### 5.2 Exact-candidate inventory

Before experiment approval, record exact package/version/commit, Python and MLX versions, model and voice asset digests, local storage root, license, device selection, invocation parameters, and upstream source location. Source inspection must record the function/class where text is converted to audio and the exact point at which audio becomes yieldable.

| Claim to test | Evidence needed |
| --- | --- |
| Compatible on M5 | Import, model load, one local synthesis, and version fingerprint. |
| Local-only inference | Network-disabled or audited invocation plus local asset provenance. |
| Model residency | Process/RSS/unified-memory behavior across warm repeated requests. |
| Cancellation | Request/acknowledgement timing and confirmed versus uncertain worker termination. |
| True waveform streaming | Source path plus timing showing first PCM before full fragment completion. |
| Fragment-level synthesis | Independent fragment results and inter-fragment gap evidence. |
| Continuous playback feasibility | Sustained generation/playback harness with underrun/backpressure measures. |

### 5.3 Waveform taxonomy and proof protocol

| Classification | Proof required |
| --- | --- |
| `TRUE_INCREMENTAL_WAVEFORM` | Source inference produces and exposes valid PCM before the entire requested fragment exists; repeated timing verifies it. |
| `POST_GENERATION_CHUNKING` | Entire waveform completes first, then code chunks/yields it. |
| `FRAGMENT_LEVEL_STREAMING` | Each independent text fragment synthesizes independently but only yields after its own complete waveform. |
| `NON_STREAMING` | Whole requested waveform arrives as one result. |
| `UNVERIFIED` | No sufficient source and timing evidence. |

For equal-prefix inputs of 5, 20, and 80 words, vary suffix length and supported interval options. Measure request start, source inference start, first PCM-ready, first yielded PCM, complete-waveform-ready, terminal response, and playback submission. The common prefix experiment detects post-generation chunking disguised as a stream. Generator return type alone is not evidence.

### 5.4 R2 experimental matrix

| Dimension | Cases |
| --- | --- |
| Length | one short sentence, one long sentence, 5/20/80-word equal-prefix cases. |
| Sequence | multiple short sentences, connected clauses, five fragments, ten fragments, mixed short/long fragments. |
| Text complexity | punctuation-heavy text, numbers, abbreviations, neutral English. |
| Locale | English required; Hindi/Hinglish exploratory and separately reported. |
| Engine state | cold, warm, persistent selected voice, repeated sequential requests. |
| System load | idle and concurrent fixed Ollama workload with identical model options. |
| Options | default and every supported `streaming_interval`/equivalent option. |
| Faults | cancellation, worker failure, model-load failure, bounded memory pressure simulation. |

Measures: first PCM latency; first yielded audio; full synthesis latency; audio duration; real-time factor (`synthesis_wall_time_seconds / produced_audio_duration_seconds` — see §3.6A for definition); sustained generated-audio seconds per wall-clock second; inter-fragment gap distribution; voice consistency/prosody rating; underrun count/duration; worker RSS/unified-memory trend; CPU/GPU contention; cancellation request/acknowledgement latency; and cleanup outcome.

### 5.5 Continuous playback and throughput protocol

Build an isolated local harness that can run in two explicitly labeled modes:

- **Synthetic sink:** consumes PCM at configured real-time pace and measures generation/queue behavior without physical device timing.
- **Audible device sink:** submits to the selected local audio device and separately records software submission/acknowledgement; it does not claim measured acoustic onset unless a device callback supports it.

The harness must pre-register high/low watermarks, initial buffering, maximum queue duration, and underrun definition. It measures whether generated audio arrives faster than consumption in three forms:

1. average throughput over the whole sequence;
2. tail synthesis latency and worst sustained gap;
3. buffer trajectory, including initial fill and depletion under concurrent Ollama.

“Acceptable continuous speech” is a pre-registered experimental parameter, not an assumed value. R2 reports whether the candidate satisfies the declared gap/underrun/resource criteria and recommends one of: true streaming worker, fragment-level worker, alternative engine, or retain Chatterbox. It does not decide PSSC or early speech safety.

### 5.6 Objective and subjective assessment separation

Objective performance uses the raw timing/resource schema. Subjective evaluation uses a separate blind/randomized listening protocol with anonymized engine labels, fixed volume/output settings, criteria for intelligibility, naturalness, voice consistency, and clause continuity, plus free-text notes stored only with participant consent. Hindi/Hinglish results are exploratory until a pre-registered evaluator cohort and language criteria exist.

### 5.7 R2 acceptance, failure, cleanup, rollback

| Decision | Evidence condition |
| --- | --- |
| Candidate for R5 | Exact version compatible; bounded local behavior; source/timing classification; sustained throughput evidence; cancellation/resource evidence; acceptable pre-registered objective and subjective results. |
| Fragment-level only candidate | True waveform streaming unproven, but fragments meet measured gap and throughput criteria. |
| Evaluate another engine | Incompatible, unreliable, unacceptable contention, unbounded growth, poor cancellation, or failed quality criteria. |
| Retain Chatterbox | Candidate lacks sufficient advantage/evidence; no regression is accepted. |

Failure includes any unapproved network/model download, unbounded retained audio, worker leak, unsupported claim, or unsafe artifact handling. Cleanup removes temporary assets not explicitly retained and terminates the candidate worker. Rollback means no production selection change; Chatterbox remains default.

### 5.8 Model-to-speech scheduling simulation

### 5.8.1 Purpose and isolation constraints

This section defines an isolated offline simulation for verifying model-to-speech scheduling feasibility before any real Ollama connection or speaker device is used. All outputs from this simulation must be labeled **SIMULATED** and may not be cited as physical performance measurements.

**Safety caveat:** This simulation proves scheduling and acoustic scheduling feasibility only. It does not constitute:
- PSSC eligibility evidence or authorization-unit safety proof;
- permission to claim early speech is safe on any route;
- production latency guarantees;
- replacement for R1 or R2 physical measurements;
- evidence that any live provider or audio device will behave as modeled.

### 5.8.2 Simulation inputs: token-arrival traces

The simulation uses prerecorded or synthetically generated token-arrival traces, NOT live Ollama connections. Trace format:

```json
{"trace_id": "fast-initial-001", "workload": "fast_initial_slow_rest",
 "tokens": [
   {"offset_ms": 0, "text": "The"},
   {"offset_ms": 50, "text": " answer"},
   {"offset_ms": 100, "text": " is"},
   {"offset_ms": 2500, "text": " forty"},
   {"offset_ms": 5000, "text": " two."}
 ]}
```

Required workload types (all synthetically generated; no real Ollama content):

| Workload label | Description | Purpose |
| --- | --- | --- |
| `fast_initial_slow_rest` | First 30% of tokens arrive quickly; remaining 70% arrive slowly | Tests queue fill and drain behavior |
| `slow_first_fast_rest` | First tokens delayed; remainder burst | Tests initial latency and recovery |
| `steady_moderate` | Even token arrival at moderate rate | Baseline throughput verification |
| `bursty` | Tokens arrive in irregular bursts with multi-second gaps | Tests buffer underrun probability |
| `long_sentence_delayed_punctuation` | Long sequence with punctuation only at end | Tests boundary detection under delay |
| `short_conversational` | Short sentences with quick punctuation | Tests inter-fragment gap |
| `variable_length_mixed` | Mix of short, medium, and long sentences | Tests scheduler adaptability |
| `model_stall` | Token stream pauses for 5–10 s mid-sentence | Tests grace timer and DRAINING logic |
| `tts_stall` | TTS job takes longer than expected | Tests queue backpressure |
| `concurrent_contention` | Simultaneous token arrival and TTS synthesis delay | Tests real-time factor margin |

### 5.8.3 Simulation model

The simulation models the following pipeline stages as discrete event simulation, not physical processes:

```text
token_arrival(offset_ms, text)
  → text_accumulation_buffer
  → sentence_boundary_detection (re-use SentenceAssembler from speech_delivery.py)
  → fragment_scheduling (check queue depth, apply watermarks)
  → tts_job_submission (synthetic latency drawn from pre-registered distribution)
  → pcm_availability (synthetic PCM duration = text_length × chars_per_ms_factor)
  → buffer_fill(pcm_available_ms, consumption_rate_ms_per_ms=1.0)
  → gap_measurement (time between buffer empty and next PCM available)
```

The synthetic TTS latency distribution must be drawn from a pre-registered model (e.g., normal distribution with mean and standard deviation derived from R2 measurements, or worst-case uniform distribution before R2 is available). The simulation must make its latency assumptions explicit in the output.

### 5.8.4 Required simulation outputs

All outputs must carry the label `SIMULATION_RESULT: NOT A PHYSICAL MEASUREMENT`.

| Output metric | Description | Unit |
| --- | --- | --- |
| `time_to_first_fragment_ms` | Simulated time from trace start to first fragment boundary detected | ms (simulated) |
| `time_to_first_pcm_ms` | Simulated time from trace start to first PCM available at player | ms (simulated) |
| `queue_occupancy_timeline` | Queue depth sampled at 100 ms intervals | fragments in queue |
| `buffer_underrun_count` | Number of times buffer reaches zero | count |
| `fragment_delay_distribution` | Per-fragment time from boundary detection to TTS submission | ms (simulated) |
| `playback_gap_distribution` | Per-inter-fragment gap duration | ms (simulated) |
| `throughput_audio_per_wall_s` | Simulated audio seconds produced per simulated wall second | ratio |
| `real_time_factor_distribution` | Per-workload RTF distribution | ratio |

### 5.8.5 Boundary detection edge case coverage

The simulation must exercise the `SentenceAssembler` with the following parser edge cases. Each case is classified by what is currently known from code inspection:

| Edge case | Example | Required behaviour | Classification |
| --- | --- | --- | --- |
| Abbreviations at sentence end | "Dr. Smith arrived." | Must not split at "Dr." | `VERIFIED_IN_CODE` — `_ABBREVIATIONS` set contains common titles. |
| Decimal numbers | "The value is 3.14 which is π." | Must not split at "3." | `REQUIRES_EXPERIMENT` — decimal patterns not found in `_ABBREVIATIONS`; may produce false split. |
| Ellipsis | "Wait for it... and there it is." | Must not split prematurely | `REQUIRES_EXPERIMENT` — ellipsis handling not confirmed in `_ABBREVIATIONS` or pattern list. |
| Hindi Devanagari terminators | "।" and "॥" | Must split correctly | `VERIFIED_IN_CODE` — Devanagari terminators present in assembler. |
| Mixed script | "Sandy कहती है. Let's go." | Must split at each terminator | `REQUIRES_EXPERIMENT` — mixed-script interaction not confirmed. |
| Maximum chunk overflow | Text exceeding 280 chars | Must split at the cap | `VERIFIED_IN_CODE` — cap enforced in assembler. |
| Minimum chunk enforcement | Fragments below 16 chars | Must buffer, not emit alone | `VERIFIED_IN_CODE` — minimum size enforced. |
| Empty fragments | Zero-length strings | Must be ignored without error | `VERIFIED_IN_CODE` — guard present. |
| Unicode grapheme cluster boundaries | Split inside a multi-codepoint grapheme cluster (e.g. base letter + combining diacritic) | Must not split mid-grapheme | `REQUIRES_EXPERIMENT` — Python string slicing operates on code points, not grapheme clusters; a split between a base letter and its combining character is technically valid Python but produces malformed display text. Test requires grapheme-cluster–aware verification (e.g. `unicodedata` or `regex` module with `\X` pattern). |

Cases classified `REQUIRES_EXPERIMENT` represent potential defects in `SentenceAssembler` and must be verified before the simulation results are used to inform R5 design. All cases are verifiable against `src/sandy/providers/voice/speech_delivery.py` without any live TTS connection.

### 5.8.6 Simulation limitations and what it cannot prove

| Claim | Can simulation prove? | Notes |
| --- | --- | --- |
| Scheduling logic is correct | YES | Simulation exercises SentenceAssembler and queue logic directly |
| Acoustic feasibility under ideal conditions | YES | Under declared synthetic latency model |
| Real Kokoro latency | NO | Requires R2 physical measurement |
| Real Ollama token arrival rate | NO | Requires R3A physical measurement |
| PSSC eligibility | NO | Authorization safety is a separate cognition concern |
| Production latency targets will be met | NO | Physical measurement required |
| PCM underruns will not occur in practice | NO | Actual TTS latency variance not known before R2 |

## 6. R3A — Ollama provider-only streaming foundation

### 6.1 Goal and containment

R3A adds a disabled-by-default, provider-only stream transport. It reconstructs a single completed generation, then calls the same existing normalization/final validation path. It emits no provisional CLI text, speech, partial assistant persistence, tool operation, memory update, or Agency action.

R3A technically depends on the current model/provider layer and its own parser tests—not on R2/Kokoro. It should use R1’s fingerprint/diagnostics conventions where applicable.

### 6.2 NDJSON responsibility model

| Item | Source/owner |
| --- | --- |
| JSON fields, message chunks, `done`, terminal metadata | Ollama transport contract; validate empirically against exact version. |
| Event sequence number | Assigned by Sandy on accepted event order; Ollama sequence ID must not be assumed. |
| Request/turn identity | Assigned by Sandy; not trusted from provider payload. |
| Delta reconstruction | Sandy adapter, append-only for one generation. |
| Terminal transport completion | Sandy parser observes terminal event and stream close separately. |
| Cancellation request | Sandy caller/adapter sends request abort when client supports it. |
| Cancellation confirmation | Only provider/client acknowledgement or confirmed connection/process termination; otherwise uncertain. |

### 6.3 Additive proposed interface

```python
class ModelStreamEvent(TypedDict):
    request_id: str
    sandy_sequence: int
    delta: str
    done: bool
    terminal_metadata: Mapping[str, object]

class StreamingModelInterface(ModelInterface, Protocol):
    def generate_stream(self, messages, interaction_context, cancellation) -> Iterator[ModelStreamEvent]: ...
```

This is a proposed contract, not an existing interface. `ModelInterface.generate()` remains unchanged. The feature flag defaults to disabled. The adapter does not decide conversation policy or speech safety.

### 6.4 Parsing, bounds, and failure handling

| Condition | Required behavior |
| --- | --- |
| Partial transport read | Buffer bytes until newline-delimited complete record. |
| Partial UTF-8 | Incremental decoder; do not replace/decode-lossily. |
| Invalid JSON/schema | Typed sanitized provider failure; discard incomplete reconstruction. |
| Oversized line | Enforce pre-parse byte cap; fail closed. |
| Oversized total output | Enforce cumulative byte/character/event caps; cancel where possible. |
| Invalid terminal metadata | Typed failure; do not synthesize terminal facts. |
| Server stall | Configured idle and total deadline; distinguish timeout from confirmed stop. |
| Disconnect before terminal | Incomplete-stream failure; do not persist partial assistant content. |
| Missing terminal event | Failure even if transport closes cleanly, unless exact provider contract proves alternate terminal semantics. |
| Duplicate terminal/post-terminal delta | Reject protocol violation. |
| Caller cancellation | Stop accepting events; request transport cancellation; report confirmation uncertainty honestly. |

Limits are explicit configuration values frozen before R3A test execution: maximum line bytes, event count, aggregate bytes/characters, metadata bytes, idle timeout, total timeout, and reconstruction memory. The initial values are proposed during implementation and must be benchmarked, not guessed in this plan.

### 6.5 Reconstruction and compatibility tests

Exact reconstruction is required from one streamed generation: concatenating accepted deltas must equal the adapter’s terminal reconstructed text for that same request. Separate non-streaming calls need not match byte-for-byte because sampling can differ.

Required deterministic tests:

- valid records across arbitrary byte boundaries, including split UTF-8;
- malformed JSON, wrong field types, oversized line/event/cumulative data;
- missing/duplicate terminal, delta after terminal, empty terminal metadata;
- stalls, disconnects, timeouts, cancellation before/mid/after terminal, confirmation uncertainty;
- contiguous Sandy sequence assignment and exact same-stream reconstruction;
- existing normalizer/final validator invocation after reconstruction;
- feature flag disabled preserves current `generate()` path;
- feature flag enabled produces no provisional CLI, speech, or partial assistant persistence;
- provider failure leaves no fabricated final answer and does not alter Security/Agency state.

### 6.6 Proposed execution contract

No R3A command is currently verified as executable. A future command shape is illustrative only:

```bash
# PROPOSED — requires R3A implementation and explicit authorization
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/providers/test_ollama_streaming.py
```

Expected evidence: bounded parser test report, safe mock-stream fixtures, feature-flag regression result, same-stream reconstruction records, final-path integration result, and release fingerprint. R3A rollback disables the flag and returns to `generate()`.

## 7. Executable experiment contracts

| Item | R1 | R2 | R3A |
| --- | --- | --- | --- |
| Goal | Decompose current latency correctly. | Determine exact Kokoro/MLX feasibility. | Add safe provider streaming transport. |
| Prerequisites | Existing voice/TTS environment; isolated root; permission scope if capture. | Separate installation/model approval; R1 conventions. | Ollama adapter review; isolated test server/fixtures; feature flag design. |
| Modules | CLI trace, voice local provider, interaction, conversation, Chatterbox worker/player. | Standalone harness; no Sandy authority services. | model interface/adapter and final-path integration tests. |
| Fixtures | Neutral corpus and fixed local recordings. | Neutral fragments, equal-prefix pairs, synthetic sink. | Deterministic NDJSON byte streams and mock transport. |
| Raw evidence | timing/resource NDJSON and fingerprint. | source-inspection record, timing/resource/audio-inventory records. | parser/reconstruction/error/cancel evidence. |
| Cleanup | Reap workers, delete temporary artifacts, retain approved evidence only. | Same plus model/audio artifact policy. | Close client, clear buffers, confirm no partial persistence. |
| Rollback | Disable tracing. | No engine selection change. | Disable feature flag. |
| Approval | Local benchmark authorization. | Local dependency/model + benchmark authorization. | Provider-layer implementation authorization. |

## 8. Decision framework

### 8.1 Objective evidence questions

| Decision question | Required evidence |
| --- | --- |
| Is Kokoro compatible on M5? | Exact-version import/load/local synthesis and resource record. |
| Is it materially faster than Chatterbox? | Fair, equivalent-condition cohort comparison with uncertainty. |
| Can it sustain continuous speech? | Throughput, tail gap, buffer, underrun, and contention evidence. |
| Is waveform generation truly incremental? | Version-specific source plus repeated first-yield/full-completion timings. |
| Is fragment-level synthesis enough? | Measured gap/continuity against pre-registered targets. |
| Can it coexist with Ollama? | Concurrent workload cohorts with resource and tail-latency comparison. |
| Can it cancel safely? | Request/acknowledgement/cleanup evidence and truthful uncertainty. |
| Is R3A ready for R3B? | Bounded parser, exact reconstruction, final-path parity, no provisional output/persistence. |

### 8.2 Subjective evidence questions

Voice quality, Hindi/Hinglish acceptability, prosody, and perceived continuity are evaluated separately from latency. The decision record must distinguish listener ratings from objective metrics and state sampling limitations.

### 8.3 Decision outputs

Each revision ends `GO`, `NO_GO`, or `INVESTIGATE_FURTHER` with evidence digest, release fingerprint, test count, failure count, limitations, rollback verification, and explicit next approval. A missing measure, incomparable cohort, or unresolved security/persistence regression yields `INVESTIGATE_FURTHER` or `NO_GO`, never inferred GO.

## 9. Cross-document traceability

| Experimental evidence | Production-plan consumer |
| --- | --- |
| R1 stage timing and valid clock semantics | R5/R6 latency budgets and SCC watermarks. |
| R2 classification, throughput, cancellation, residency | R5 worker/PCM selection and resource policy. |
| R3A parser/reconstruction/final-path evidence | R3B trusted lifecycle integration. |
| R3A no-provisional-output proof | R4 PSSC gate remains separate and necessary. |
| Chatterbox comparison/rollback evidence | R5 fallback and release choice. |

Both plans agree that PSSC is cognition/conversation-owned, authorization units are distinct from acoustic fragments, current early-speech eligibility is empty, Chatterbox is retained as fallback, and Kokoro capabilities are not proven before R2.

## 10. Three-level readiness assessment

### Level 1 — Specification readiness (is the procedure detailed enough to implement?)

This level assesses whether an engineer reading this document has enough information to implement the experiment harness correctly. It does not assess whether the environment is ready or whether results have been collected.

| Criterion | Status | Evidence / remaining limitation |
| --- | --- | --- |
| Technical accuracy of code references | PASS | §2.2 classifies all major assertions with VERIFIED_IN_CODE, DOCUMENTED_EXTERNALLY, REQUIRES_EXPERIMENT, or UNKNOWN. Exact module paths verified against the repository. |
| Repository grounding | PASS | Exact current modules/functions identified in §§2 and 4; `generate()` synchronous interface and `stream: False` confirmed in code. |
| Instrumentation specification | PASS | §4.2 enumerates all R1 timing events with directness classification; NOT_OBSERVABLE events are correctly labeled. |
| Statistical design | PASS | §3.4 specifies pilot/minimum counts, CIs, tail-limitation disclosure, censored/outlier handling. |
| Reproducibility specification | PASS | §3.1 fingerprint, §3.4 cohort ordering, §3.5 equivalence controls, §4.3/5.4 cohort matrices. |
| Performance targets | PASS (added §3.6) | §3.6A targets with measurability definitions; cold-start and first-audio proxy disclosures present. |
| Acceptance manifest | PASS (added §3.7) | Machine-readable schema with anti-gaming rule and outcome definitions. |
| Failure handling | PASS | §§4.5, 5.7, 6.6 specify PASS/PARTIAL/FAIL criteria. |
| Cleanup specification | PASS | Cleanup steps defined per revision in §§4–7. |
| Rollback specification | PASS | Each revision has a bounded rollback step. |
| Scheduling simulation | PASS (added §5.8) | Isolated simulation design with workloads, parser edge cases, and limitations explicit. |
| Sentence boundary parser edge cases | PASS (added §5.8.5) | Nine specific edge cases listed in §5.8.5 with accuracy classifications (VERIFIED_IN_CODE vs. REQUIRES_EXPERIMENT); two cases (decimal numbers, ellipsis) flagged as potentially unhandled in `SentenceAssembler._ABBREVIATIONS`. |
| Dependency/licensing risks | PARTIAL | Kokoro/MLX-Audio license must be verified before R2 approval. §5.2 requires exact-candidate inventory including license. No pre-approval of any Kokoro license is granted by this document. |
| Privacy leakage through audio/diagnostics | PASS | §3.3 privacy-safe evidence requirements; §3.6C hard requirement for no content in logs. |

**Level 1 conclusion:** SPECIFICATION READY. The procedure is sufficiently detailed to guide implementation. Two partial items (dependency licensing, R2 candidate selection) are prerequisites to R2 execution approval, not specification gaps. Document 1 is closed at this level.

---

### Level 2 — Execution readiness (can an approved engineer begin?)

This level assesses whether the physical environment, dependencies, and approvals are in place. All items below are PENDING until explicitly confirmed.

| Criterion | Status | Notes |
| --- | --- | --- |
| Isolated evidence root created and verified | PENDING | Must be separate from production and development roots. |
| R1 benchmark harness implemented | PENDING | No harness code exists; command in §4.4 is PROPOSED only. |
| R2 benchmark harness implemented | PENDING | Standalone harness with synthetic and audible sinks required. |
| R3A test harness implemented | PENDING | Deterministic NDJSON mock transport required. |
| Exact Kokoro/MLX-Audio candidate selected | PENDING | Package version, model asset digest, license confirmed. |
| Kokoro/MLX-Audio license verified and approved | PENDING | Owner approval required before installation. |
| Model asset provenance verified | PENDING | Local storage root and asset digest documented. |
| Benchmark corpus generated and reviewed | PENDING | Neutral synthetic phrases; corpus digest frozen. |
| §3.7 manifest completed and owner-approved | PENDING | All REQUIRES_PRE_EXECUTION_OWNER_APPROVAL fields filled. |
| Microphone permission scope approved (R1 voice cohorts) | PENDING | Separate approval if live microphone capture is included. |
| Feature flag implementation reviewed | PENDING | Flag must default to disabled before R1 execution. |
| Isolation controls verified | PENDING | No live Agency/provider operations during benchmarks. |
| Power/thermal state confirmed | PENDING | AC power, stable thermal state documented in fingerprint. |

**Level 2 conclusion:** NOT YET READY. R1, R2, and R3A each require explicit execution authorization after the environment items above are satisfied. No experiment may begin without a frozen, owner-approved §3.7 manifest.

---

### Level 3 — Empirical validation (has the experiment demonstrated required behavior?)

This level assesses whether experimental results exist and meet the pre-registered criteria. All items are PENDING because no experiment has been executed.

| Criterion | Status | Notes |
| --- | --- | --- |
| R1 measured latency decomposition | PENDING — not yet executed | Requires physical voice trial after authorization. |
| R1 Chatterbox baseline fingerprint | PENDING — not yet executed | Required before R2 comparison cohorts. |
| R2 Kokoro/MLX compatibility verified on M5 | PENDING — not yet executed | Import, load, synthesis, and resource record needed. |
| R2 TTS waveform streaming classified | PENDING — not yet executed | Source inspection plus equal-prefix timing required. |
| R2 continuous playback feasibility demonstrated | PENDING — not yet executed | Synthetic-sink 60-second underrun test required. |
| R2 cancellation behavior measured | PENDING — not yet executed | Request/acknowledgement/cleanup evidence required. |
| R2 vs. Chatterbox fair-comparison cohorts | PENDING — not yet executed | §3.6B statistical comparison with frozen thresholds required. |
| R3A parser reconstruction verified | PENDING — not yet executed | Deterministic mock-stream tests required. |
| R3A no provisional output confirmed | PENDING — not yet executed | Feature-flag regression test required. |
| R3A final-path parity demonstrated | PENDING — not yet executed | Streaming reconstruction must equal non-streaming path. |
| Resource stability over sustained runs | PENDING — not yet executed | RSS/unified-memory sampling with no monotonic growth required. |
| Privacy scan passed | PENDING — not yet executed | Zero content in benchmark log artifacts required. |
| Statistical evidence with CIs | PENDING — not yet executed | Bootstrap 95% CIs for median and p95 required. |

**Level 3 conclusion:** PENDING — NOT YET EXECUTED. No empirical validation claims can be made for R1, R2, or R3A until the physical experiments are conducted under a frozen §3.7 manifest and owner authorization.

---

## 11. Final audit table

| Category | Status | Supporting section | Remaining limitation | Blocks R1/R2/R3A? |
| --- | --- | --- | --- | --- |
| Repository correctness | PASS | §2.2 — all assertions VERIFIED_IN_CODE or explicitly labeled | None | No |
| Measurement correctness | PASS | §3.2 — clock-domain rules; NOT_OBSERVABLE labels; proxy disclosures in §3.6A | No physical measurements exist yet | No |
| Reproducibility | PASS | §3.1 fingerprint; §3.4 cohort ordering; §3.5 equivalence controls | Harness not implemented | Blocks start of execution |
| Statistical design | PASS | §3.4 — minimum counts, CIs, tail disclosure, censoring, outlier handling | Sample counts cannot be verified until execution | No |
| Fair comparisons | PASS | §3.5 — equivalence controls; §3.6B warm/cold cohort equivalence | Requires equivalent harness implementation | No |
| Performance targets | PASS | §3.6 — three subsections with measurability, cold-start disclosure, proxy labeling | All targets provisional until manifested and measured | Manifest required before execution |
| Scheduling simulation | PASS | §5.8 — offline simulation design; workloads; parser edge cases; limitations explicit | Simulation harness not implemented; outputs labeled SIMULATED | Blocks simulation only, not R1/R2/R3A |
| Acceptance manifest | PASS | §3.7 — schema, anti-gaming rule, outcome definitions | All REQUIRES_PRE_EXECUTION_OWNER_APPROVAL fields unset | Blocks ALL experiments |
| Safety | PASS | §3.6C — hard requirements; §1 scope boundaries | Physical verification pending | No |
| Cancellation | PARTIAL | §5.2, §5.4, §6.4 — planned and testable; §3.6C stale-frame requirement | No cancellation evidence exists yet; uncertainty about provider confirmation acknowledged | No (testable in R2/R3A) |
| Resource bounds | PARTIAL | §3.1 fingerprint; §3.7 manifest schema includes memory limits | Concrete memory limit values in §3.7 manifest are unset (REQUIRES_PRE_EXECUTION_OWNER_APPROVAL) | Blocks R2/R3A execution |
| R1 implementation readiness | PARTIAL | §4 fully specified; §7 contracts defined | Benchmark harness not implemented; command is PROPOSED only; manifest not frozen | Blocks R1 start |
| R2 implementation readiness | PARTIAL | §5 fully specified; §5.8 simulation added; §3.6B comparison method defined | Exact Kokoro candidate not selected; license not approved; harness not implemented; manifest not frozen | Blocks R2 start |
| R3A implementation readiness | PARTIAL | §6 fully specified; additive interface proposed; failure handling specified | Provider-layer implementation not started; test harness not implemented; manifest not frozen | Blocks R3A start |
| Cross-document consistency | PASS | §9 — maps experimental to production consumers without duplicating contracts | None found | No |
| Rollback | PASS | §§4.5, 5.7, 6.6, 7 — bounded rollback per revision; flag-disable and default-restore defined | Physical rollback verification is pending execution | No |

---

## 12. Final readiness statement

Document closure and experiment execution readiness are assessed independently:

---

**DOCUMENT 1 CLOSED — SPECIFICATION READY FOR R1 AUTHORIZATION REQUEST**

This plan is specification-complete. The procedure is sufficiently precise that an engineer can implement the R1 harness without inventing missing requirements, R2 is clearly defined and separately authorizable, and R3A is scoped and bounded. Document closure does not authorize experiment execution — that requires the separate execution-readiness items below.

---

**EXPERIMENT EXECUTION: NOT YET READY — BLOCKERS REMAIN**

The following must be resolved before any experiment may begin:

**Universal blocker (applies to R1, R2, and R3A):**
- §3.7 acceptance manifest must be completed with all `REQUIRES_PRE_EXECUTION_OWNER_APPROVAL` fields filled, owner-approved, and the companion `manifest.sha256` file produced before any benchmarking begins.

**R1-specific blockers:**
- Benchmark harness implementation (command in §4.4 is PROPOSED only).
- Microphone permission scope approval (if live microphone capture cohorts are included).

**R2-specific blockers:**
- Exact Kokoro/MLX-Audio candidate selection with version, model asset digest, and license verification.
- Owner approval for Kokoro dependency installation.
- R2 benchmark harness implementation with synthetic and audible sinks.
- R1 baseline fingerprint must exist before R2 comparison cohorts begin.

**R3A-specific blockers:**
- Provider-layer streaming implementation authorization.
- Deterministic NDJSON test harness implementation.

No experiment result, early-speech claim, Kokoro replacement, PSSC authorization, or production rollout is implied or authorized by this plan. Document 2 (production architecture) and the archived plan were not modified.
