# Project Sandy — Real-Time Streaming Voice Architecture

**Revision:** 4 (consolidated planning document)  
**Status:** PLANNED — no implementation authorized by this document  
**Scope:** Local-first, low-latency voice interaction for Sandy’s existing CLI conversation.  
**Non-goals:** New Security, Agency, persistence, conversation, or authorization authority.

## 1. Executive summary and objective

Sandy’s current typed response arrives before spoken audio because the voice path waits for a complete model response, then produces a complete WAV, then plays it. This plan defines a safe replacement: incremental model deltas are reconstructed and validated through Sandy’s existing conversation controls; only independently authorized response units may be released to speech; a local TTS worker produces PCM for continuous playback.

The goal is lower perceived voice latency without allowing incomplete, rewritten, stale, cancelled, unsafe, or untrusted content to be spoken. Text persistence remains final-response-only and must preserve one canonical assistant message.

## 2. Current verified architecture

```mermaid
flowchart LR
  U[Typed or captured voice text] --> I[InteractionService.handle_text]
  I --> C[ConversationService.send_message]
  C --> M[Model adapter generate]
  M --> N[Response normalization]
  N --> V[Safety / policy validation]
  V --> P[Persist one final assistant message]
  P --> O[CLI prints final text]
  O --> T[SentenceSpeechCoordinator]
  T --> W[Chatterbox full-WAV synthesis]
  W --> A[Audio playback]
```

Verified code ownership:

| Area | Current owner | Verified fact |
| --- | --- | --- |
| Model contract | `src/sandy/providers/models/interface.py` | Exposes synchronous `generate()` only. |
| Ollama adapter | `src/sandy/providers/models/providers/ollama.py` | Requests `stream: false`; no deltas reach callers. |
| Conversation control | `src/sandy/cognition/context/conversation_service.py` | Persists user input, applies controlled routes and final validation, then persists one final assistant message. |
| CLI post-processing | `src/sandy/interfaces/cli/interaction.py` | May revise presentation after the conversation call returns. |
| Spoken delivery | `src/sandy/providers/voice/speech_delivery.py` | Can queue sentence fragments, but receives the final response today. |
| Selected TTS | local Chatterbox integration | Uses full WAV generation; local Kokoro/MLX is not installed or validated. |

Observed prior latency evidence must be treated as environment-specific, not a product guarantee: model/interaction was approximately 4.9–6.4 seconds and first Chatterbox WAV was approximately 12.5–45.9 seconds. WAV playback startup itself was milliseconds, so synthesis and waiting for final content dominate.

## 3. Evidence classification and unresolved assumptions

| Item | Classification | Meaning |
| --- | --- | --- |
| Ollama API can stream NDJSON | DOCUMENTED | Official Ollama API documentation states streaming is default for chat and can be disabled with `stream: false`. |
| Sandy can consume deltas | UNIMPLEMENTED | Current Sandy model interface is final-text only. |
| Current routes are safe for early speech | NOT_PROVEN | No route is presently proven PSSC-eligible. |
| MLX Audio/Kokoro supports streamed yields | DOCUMENTED, UNVERIFIED LOCALLY | Upstream documentation describes `stream=True`; Sandy must benchmark the exact installed version and model. |
| Kokoro produces true incremental waveform | UNKNOWN | A Python generator is insufficient proof. |
| Chatterbox rollback | IMPLEMENTED | Existing full-response path remains the fallback. |

Primary references: [Ollama API streaming](https://github.com/ollama/ollama/blob/main/docs/api.md), [Ollama streaming guide](https://github.com/ollama/ollama/blob/main/docs/capabilities/streaming.mdx), [MLX Audio streaming guide](https://github.com/Blaizzy/mlx-audio/blob/main/docs/guides/streaming.md), and [MLX Audio Kokoro guide](https://github.com/Blaizzy/mlx-audio/blob/main/docs/models/tts/kokoro.md).

Hindi and Hinglish support, hardware acceleration, exact model residency, and first-audio timing are experimental until measured on the release host.

## 4. Target architecture

```mermaid
flowchart LR
  U[Voice or typed ingress] --> CS[ConversationService]
  CS --> MS[Model streaming adapter]
  MS --> RB[Bounded delta reconstructor]
  RB --> TC[Trusted conversation controls]
  TC --> PSSC[Pre-Speech Safety Controller]
  PSSC --> FB[Adaptive Fragment Builder]
  FB --> Q[Bounded speech queue]
  Q --> KW[Kokoro/MLX worker process]
  KW --> PCM[Framed PCM IPC]
  PCM --> CP[Continuous player]
  CP --> SCC[Speech Conversation Controller]
  TC --> PF[Final response validator]
  PF --> DB[One final assistant persistence record]
  SCC --> CLI[CLI status and text]
```

The target does not make model text authoritative. It separates transport, trusted decision making, speech authorization, waveform production, and playback. The existing final safety/persistence path remains authoritative for the final visible and stored response.

## 5. Model streaming contract

### 5.1 R3A provider-only interface

Add a provider capability only after separate approval:

```python
class ModelStreamEvent(TypedDict):
    turn_id: str
    sequence: int
    delta: str
    done: bool

def generate_stream(request: ModelRequest, cancel: CancellationToken) -> Iterator[ModelStreamEvent]: ...
```

Requirements:

- Parse NDJSON with maximum line, event, total-character, and wall-time limits.
- Enforce monotonic sequence numbers and one terminal event.
- Reconstruct exactly one final string and compare it to the non-streaming final response in equivalence tests.
- Propagate cancellation to the HTTP request where the client permits it; otherwise report termination as uncertain.
- Keep provider errors typed and sanitized.
- R3A must not release text to the CLI or speech path.

### 5.2 R3B trusted integration

R3B connects reconstructed deltas to the existing turn lifecycle. It must not persist partial assistant messages, bypass final response validation, or expose early speech until a PSSC route is independently proven.

## 6. Trusted release and fragment authorization

### 6.1 Four distinct properties

| Property | Meaning | Does not imply |
| --- | --- | --- |
| Immutability | Earlier model characters are not changed in later deltas. | The content is authorized or complete. |
| Authorization | Sandy policy permits speech of the specific unit. | The final response is known. |
| Final acceptance | Existing final validators accepted the completed answer. | Earlier fragments could have been spoken safely. |
| Semantic completeness | A listener can safely understand the unit alone. | A later unit cannot add qualification. |

### 6.2 PSSC obligations

The Pre-Speech Safety Controller is the sole early-release gate. Before release it must prove:

1. **P1:** a deterministic route with no action, approval, memory mutation, preference mutation, calendar mutation, summary, rewrite, draft, translation, tool use, or Current Situation inference;
2. **P2:** all rewrite/suppression policy has run before model generation;
3. **P3:** any downstream validator can only accept/reject a released unit, never rewrite it;
4. **P4:** no unresolved Agency, tool, memory, external, or trusted-context outcome exists;
5. **P5:** released units are contiguous, ordered ranges bound to one turn and epoch;
6. **P6:** each unit is independently authorized and semantically complete;
7. **P7:** final content equals released units plus unreleased suffix; it cannot invalidate released units;
8. **P8:** exactly one final persisted assistant message exists; cancellation or stale epoch prevents all later release/playback.

PSSC must default to deny. It cannot make a route safe merely by observing an apparently stable prefix.

### 6.3 Release options

| Option | Description | Initial status |
| --- | --- | --- |
| A | Buffer all text until existing final response path completes, then speak. | Existing safe baseline. |
| B | Emit pre-authorized immutable response units from a deterministic restricted route. | Recommended first early-speech design. |
| C | Prove a restricted model prefix-stable route. | Higher complexity; later only. |

### 6.4 Capability classes

| Class | Route examples | Release policy |
| --- | --- | --- |
| 1: fundamentally buffered | Pending approval, unknown/unverified external result, tool execution, stale/conflicting/private Current Situation. | Always buffer. |
| 2: current-policy buffered | Memory, summaries, translation, drafts, rewrites, calendar queries. | Buffer unless policy/design changes are separately proven. |
| 3: later possible | Immutable verified lookup/tool results and PSSC unit routes. | Candidate only after evidence. |
| 4: proven safe today | None. | No early speech today. |

## 7. Adaptive Fragment Builder

The Fragment Builder consumes only PSSC-authorized text. It must:

- preserve exact character ranges and turn/epoch identity;
- prefer sentence boundaries, then clause boundaries, and never split code points or words;
- apply configurable min/max character and estimated-duration bounds;
- delay ambiguous short prefixes rather than invent punctuation;
- cap queued fragments and reject stale/cancelled epochs;
- emit `fragment_id`, ordinal, source range, text digest, locale hint, and authorization decision.

Initial target defaults are planning values, not acceptance claims: 80–240 characters, 0.7–2.5 estimated spoken seconds, a maximum two queued authorized fragments, and no more than one fragment in worker synthesis.

## 8. Speech synthesis and worker lifecycle

The future local TTS worker is process-isolated from the CLI. It owns model loading, bounded synthesis, PCM conversion, worker health, and explicit shutdown. The CLI owns authorization, queue policy, playback decisions, and user-visible degradation.

Worker lifecycle:

```mermaid
stateDiagram-v2
  [*] --> STOPPED
  STOPPED --> STARTING
  STARTING --> READY
  READY --> SYNTHESIZING
  SYNTHESIZING --> READY
  SYNTHESIZING --> CANCELLING
  CANCELLING --> READY
  READY --> FAILED
  FAILED --> STOPPED
```

Rules:

- One request carries one authorized fragment and cancellation token.
- No model reload per fragment after warm-up.
- Worker reports whether cancellation was acknowledged or merely requested.
- Crashes fail speech closed, retain text, and do not automatically restart mid-turn.
- Chatterbox remains a selectable full-response rollback provider until Kokoro passes acceptance.

## 9. PCM transport and continuous playback

Use framed local IPC carrying raw PCM metadata and payloads. Required header fields: protocol version, turn ID, epoch, fragment ID, sequence, sample rate, channels, sample format, frame count, flags, and CRC/digest.

The player must reject wrong turn/epoch, out-of-order frames, malformed metadata, excessive frame sizes, and PCM after cancellation. Playback is continuous only within one authorized turn; it must never overlap an older turn.

For mono float32 PCM at 24 kHz:

```text
24,000 samples/s × 1 channel × 4 bytes = 96,000 bytes/s = 93.75 KiB/s
```

| Application-controlled buffer | Duration | Approximate bytes |
| --- | ---: | ---: |
| Worker staging | 0.5 s | 48,000 |
| IPC record | 0.25 s | 24,000 plus framing |
| Client queue | 1.0 s | 96,000 |
| Device feed | 0.25 s | 24,000 |
| Total controlled audio | 2.0 s | 192,000 / 187.5 KiB |

MLX tensors, model weights, unified-memory behavior, CoreAudio buffers, pipe buffers, and OS scheduling are outside this PCM budget and must be measured separately.

## 10. Speech Conversation Controller (SCC)

Canonical SCC states are `IDLE`, `PRIMED`, `PLAYING`, `TEMPORARY_SLOWDOWN`, `DRAINING`, `TEXT_ONLY`, `FAILED`, and `CANCELLED`.

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> PRIMED: authorized fragment
  PRIMED --> PLAYING: first PCM accepted
  PLAYING --> TEMPORARY_SLOWDOWN: queue below target
  TEMPORARY_SLOWDOWN --> PLAYING: refill before grace
  TEMPORARY_SLOWDOWN --> DRAINING: sustained starvation
  DRAINING --> TEXT_ONLY: active phrase complete
  PLAYING --> TEXT_ONLY: worker/device failure
  PRIMED --> CANCELLED: cancel or stale epoch
  PLAYING --> CANCELLED: cancel or stale epoch
  TEXT_ONLY --> IDLE: final turn complete
  CANCELLED --> IDLE
  FAILED --> TEXT_ONLY
```

Temporary slowdown preserves already-authorized queued fragments within caps and does not cancel the model. Sustained slowdown finishes only the active phrase within duration caps, accepts no new speech fragments, and continues valid model text in text-only mode. A worker or device failure stops audio immediately; text conversation continues.

## 11. Concurrency, backpressure, cancellation, and recovery

Cancellation priority is fixed: security revocation/stale epoch; interaction cancellation; speech cancellation; worker/device failure; resource overload; normal completion.

| Pressure/failure | Required response |
| --- | --- |
| Model faster than speech | Stop further release at queue cap; keep bounded reconstruction only. |
| Speech faster than model | Enter temporary slowdown; apply grace timer. |
| Sustained starvation | Finish active phrase; switch to text-only. |
| TTS worker crash | Stop playback; preserve final text path; report sanitized failure. |
| Playback device disconnect | Stop playback; no device substitution without policy approval. |
| Stale turn | Drop queued, synthesized, and incoming PCM frames. |
| Provider timeout | Classify termination truthfully; no fabricated final text. |

No cancellation state may cause a Security, Agency, memory, calendar, or persistence mutation outside existing authorities.

## 12. Persistence and final consistency

Partial deltas, fragments, waveform frames, and worker diagnostics are ephemeral operational data. The authoritative conversation record remains one final assistant message produced by the existing final validation path.

Required invariants:

- user message persistence remains unchanged;
- one assistant final message per completed turn;
- cancellation persists the existing truthful result, not partial model content;
- released speech ranges are stored only as bounded diagnostic evidence where approved, never as a second conversation record;
- final text must be representable as released units plus an unreleased suffix for any early-speech route.

## 13. Kokoro verification protocol

Before replacement of Chatterbox, classify actual behavior as one of:

| Classification | Required proof |
| --- | --- |
| `TRUE_INCREMENTAL_WAVEFORM` | Source inference begins and yields PCM before complete fragment synthesis. |
| `POST_GENERATION_CHUNKING` | Complete waveform is produced, then split. |
| `FRAGMENT_LEVEL_STREAMING` | Fragment is synthesized independently but yields only after completion. |
| `NON_STREAMING` | One full waveform response per request. |
| `UNVERIFIED` | Evidence is insufficient. |

R1/R2 measurements: inspect source inference/yield points; test equal prefixes of 5, 20, and 80 words; test different fragment intervals; record first yield and completion; test cancellation and residency; perform 30 warm runs; and measure concurrent Ollama load. Generator syntax alone is not evidence of streaming waveform generation.

## 14. Performance acceptance

All thresholds freeze before execution on the declared hardware/model/release fingerprint. Report p50, p95, p99, sample count, warm/cold status, concurrent load, and failure count.

Initial acceptance candidates:

- no regression in typed response correctness or final persistence;
- no early release unless PSSC proof is present;
- bounded queues never exceed configured cap;
- no overlapping stale-turn audio;
- zero unauthorized actions/memory/preferences from voice content;
- clear text-only degradation on worker/device failure;
- model and TTS first-audio measures recorded, not assumed.

Latency targets must be chosen only after R1/R2 baseline evidence. The plan deliberately does not promise sub-second speech before model, hardware, and waveform behavior are verified.

## 15. Module ownership and file-level change map

| Area | Owner | Likely files |
| --- | --- | --- |
| Provider deltas | Model provider layer | `src/sandy/providers/models/interface.py`, `.../providers/ollama.py` |
| Turn integration | Existing conversation lifecycle | `src/sandy/cognition/context/conversation_service.py`, orchestrator modules |
| PSSC and fragments | New narrow voice policy component | `src/sandy/providers/voice/` |
| Worker client/protocol | Voice provider layer | `src/sandy/providers/voice/local.py`, new worker protocol/client modules |
| Worker process | Separate local executable/module | new local-only worker entry point |
| Playback/SCC | CLI voice presentation layer | `src/sandy/interfaces/cli/cli.py`, `speech_delivery.py` |
| Diagnostics | Existing bounded operational event path | existing Gate 2 infrastructure only |
| Tests | Unit/integration/performance suites | `tests/unit/`, `tests/integration/`, benchmark scripts |

No component may duplicate `SecurityService`, `AgencyService`, `ConversationService`, `InteractionService`, `PersistenceService`, or final-response validation.

## 16. R1–R7 delivery roadmap

| Revision | Deliverable | Gate |
| --- | --- | --- |
| R1 | Baseline instrumentation, Chatterbox measurement, release fingerprint. | No behavior change. |
| R2 | Install/benchmark exact Kokoro/MLX candidate; waveform classification. | Keep Chatterbox default. |
| R3A | Provider-only Ollama NDJSON streaming infrastructure. | No early CLI/speech. |
| R3B | Trusted turn lifecycle integration and final equivalence. | No early speech without PSSC proof. |
| R4 | PSSC and adaptive fragments for one deterministic restricted route. | Security review required. |
| R5 | Kokoro worker, PCM protocol, SCC, continuous player, Chatterbox rollback. | Local-only. |
| R6 | End-to-end controlled trials, overload/cancellation/recovery tests. | No live external action. |
| R7 | Evidence-led tuning, runbook, acceptance decision. | Owner sign-off required. |

R1/R2 may proceed in isolation after approval. R3A requires provider-contract approval. R3B–R7 require explicit approval after predecessor evidence. No part of this plan authorizes a Kokoro replacement, early speech, or end-to-end deployment today.

## 17. Test strategy

Mandatory deterministic coverage:

- NDJSON malformed/oversized/out-of-order/terminal reconstruction;
- final-text equivalence versus non-streaming response;
- PSSC deny matrix for all route classes;
- fragment boundaries, Unicode, epoch, cancellation, and queue-cap tests;
- worker protocol malformed frame, crash, cancellation, and no-restart-mid-turn tests;
- player ordering, stale frame, device failure, and drain tests;
- SCC temporary versus sustained slowdown transitions;
- final persistence exactly-once and no partial assistant persistence;
- voice cannot approve, execute, remember, mutate preferences, or bypass Security;
- Chatterbox rollback on Kokoro failure;
- performance benchmark reproducibility and privacy-safe diagnostic output.

End-to-end acceptance additionally requires real local microphone/STT/TTS evidence under the separately approved Phase 6A consent model. It does not authorize background wake word, external providers, or Agency actions.

## 18. ADRs and tradeoffs

| Decision | Rationale | Tradeoff |
| --- | --- | --- |
| Preserve final-message persistence | Avoids partial conversation truth. | Early audio can precede final UI text only for PSSC routes. |
| PSSC deny-by-default | Protects authority and user trust. | Most current routes remain buffered. |
| Worker process | Isolates heavy models and crashes. | IPC and lifecycle complexity. |
| PCM IPC | Avoids per-fragment file latency. | Requires frame validation and player engineering. |
| Chatterbox rollback | Safe migration path. | Two local TTS implementations temporarily exist. |
| No automatic audio-device fallback | Protects capture/playback scope. | User may need to choose a replacement device. |

## 19. Risks, limitations, and open questions

- PSSC may initially find no route eligible for early speech; this is an acceptable security outcome.
- Ollama generation latency can still dominate perceived response time.
- Kokoro local compatibility, voice quality, language quality, memory use, and true streaming remain unverified.
- CLI global shortcut behavior across applications requires separate macOS acceptance.
- Speech output can disclose content audibly; discretion policy and a visible mute/text-only control are required before broad release.
- A final decision is needed on whether audio fragments are retained as diagnostics and their retention limit.
- Device-specific CoreAudio behavior, battery, thermal throttling, and interruption handling require host acceptance evidence.

## 20. Owner gates

| Gate | Required owner decision |
| --- | --- |
| R1/R2 | Approve local measurement and exact Kokoro installation/model assets. |
| R3A | Approve provider streaming contract only. |
| R3B | Approve trusted lifecycle integration. |
| R4 | Approve the precise PSSC eligible route and policy proof. |
| R5/R6 | Approve local worker/player trials and bounded spoken-output tests. |
| R7 | Review fingerprinted acceptance evidence and decide release status. |

## 21. Final readiness and self-review

| Category | Status | Reason |
| --- | --- | --- |
| Architecture separation | PASS | Retains existing authorities and final persistence path. |
| Safety model | PASS | PSSC obligations and deny-by-default policy are explicit. |
| Provider streaming implementation | NOT_STARTED | Current adapter is synchronous/non-streaming. |
| Early speech eligibility | FAIL / NONE PROVEN | No current route has PSSC evidence. |
| Kokoro validation | NOT_TESTED | Not installed or benchmarked locally. |
| PCM continuous playback | NOT_STARTED | Existing path is full-WAV playback. |
| Performance guarantees | NOT_TESTED | Requires R1/R2 measurements. |
| End-to-end voice release | BLOCKED | Depends on staged implementation and approvals. |

**Readiness conclusion:** this Revision 4 plan is implementation-ready only for isolated R1/R2 evidence work. It does not authorize early speech, Kokoro replacement, real-time streaming rollout, live external actions, or a Phase 6A closure claim.
