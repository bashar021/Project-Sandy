# Project Sandy — Voice Production Architecture and Integration Plan

**Scope:** R3B–R7 production architecture and gated integration.  
**Status:** Planning only — no production integration is authorized.  
**Companion evidence plan:** [Experimental Implementation Plan](SANDY_VOICE_EXPERIMENTAL_IMPLEMENTATION_PLAN.md).  
**Archived reference:** [Revision 4 architecture](SANDY_REALTIME_STREAMING_VOICE_ARCHITECTURE_PLAN.md), retained unchanged.

## 1. Objective and non-negotiable boundaries

Define the implementation-ready path from provider streaming to trusted conversation control, authorized response units, acoustic fragmentation, local TTS worker, framed PCM IPC, and continuous playback.

The objective is natural early speech only where Sandy can prove communication safety. Model deltas are untrusted. Voice cannot create approval, Agency execution, memory, preference, calendar, or privileged state. The existing Security, Agency, ConversationService, InteractionService, final response validator, and PersistenceService remain the only authorities in their domains.

```mermaid
flowchart LR
  P[Ollama provider stream] --> R[Bounded reconstruction]
  R --> C[Conversation / cognition policy]
  C --> U[Authorization units]
  U --> F[Acoustic fragment builder]
  F --> W[Local TTS worker]
  W --> I[Framed PCM IPC]
  I --> S[SCC / continuous player]
  C --> V[Existing final validation]
  V --> D[One canonical persisted assistant message]
  S --> X[CLI text/status]
```

This plan owns architecture and integration contracts. R1/R2/R3A feasibility evidence is owned by the companion plan and is a prerequisite, not proof that early speech is safe.

## 2. Current architecture and integration boundary

| Existing owner | Verified current behavior | Production impact |
| --- | --- | --- |
| `ModelInterface` | synchronous `generate()` only | R3B needs R3A’s additive streaming capability. |
| `OllamaAdapter` | requests final non-streaming response | No token/sentence output currently reaches cognition. |
| `ConversationService.send_message()` | controls routes and persists user/final assistant records | It remains the conversation lifecycle authority. |
| `InteractionService.handle_text()` | applies interface-specific post-processing | It remains UI/presentation owner. |
| `SentenceSpeechCoordinator` | can pipeline already trusted complete-response sentences | It is not a model safety controller. |
| `VoiceInteractionBoundary` and local providers | bounded local voice input and STT | Transcript remains untrusted input. |

## 3. Correct ownership model

```mermaid
flowchart TB
  subgraph Cognition_Conversation[Conversation / cognition]
    CS[ConversationService]
    PSSC[Pre-Speech Safety Controller]
    FU[Final response consistency]
  end
  subgraph Fragmentation[Fragmentation]
    AU[Authorization Units]
    AF[Acoustic Fragment Builder]
  end
  subgraph Voice[Voice provider]
    TW[TTS worker]
    IPC[PCM transport]
    PL[Playback interface]
  end
  subgraph CLI[CLI / interaction]
    UI[Text, status, cancel, speech controls]
  end
  CS --> PSSC --> AU --> AF --> TW --> IPC --> PL
  CS --> FU
  UI --> CS
  UI --> PL
```

| Layer | Owns | Must not own |
| --- | --- | --- |
| Cognition/conversation | PSSC, streaming eligibility, authorization, Security/Agency policy integration, final consistency. | PCM, device I/O, TTS model lifecycle. |
| Fragmentation | Source-preserving segmentation, acoustic boundaries, ranges, sequence metadata. | Text authorization or policy exceptions. |
| Voice provider | TTS, worker lifecycle, PCM transport, playback interfaces. | Safety decisions about model text. |
| CLI/interaction | Text/status, speech enable/disable, cancellation request, degradation notices. | Alternative Security/conversation authority. |

### 3.1 File-level implementation map

| Area | Likely modules | Change type |
| --- | --- | --- |
| Streaming turn lifecycle and PSSC | `src/sandy/cognition/context/conversation_service.py`, new cognition/conversation policy module | R3B/R4 additive logic. |
| Final response compatibility | existing orchestrator/final validator | Integrate; do not duplicate. |
| Authorization/fragment types | new `src/sandy/cognition/...` contract module and `src/sandy/providers/voice/...` fragment module | Split authority from acoustics. |
| Model stream adapter | `providers/models/interface.py`, `providers/models/providers/ollama.py` | R3A prerequisite only. |
| TTS worker/PCM client | `providers/voice/` | R5 only. |
| SCC/player/CLI | `interfaces/cli/cli.py`, `speech_delivery.py` | R5/R6 presentation and lifecycle. |
| Tests | `tests/unit`, `tests/integration`, benchmark harnesses | Deterministic and isolated. |

## 4. Authorization units versus acoustic fragments

An **AuthorizationUnit** is a semantically complete communication unit approved by cognition for one turn. An **AuthorizedSpeechFragment** is an acoustic subdivision of a previously approved unit. They are deliberately different types.

```python
@dataclass(frozen=True)
class AuthorizationUnit:
    turn_id: str
    epoch: int
    unit_id: str
    ordinal: int
    source_start: int
    source_end: int
    text_digest: str
    text: str
    authorization_evidence: tuple[str, ...]
    completion: Literal["SEMANTICALLY_COMPLETE"]
    revocation_state: Literal["ACTIVE", "REVOKED"]

@dataclass(frozen=True)
class AuthorizedSpeechFragment:
    turn_id: str
    epoch: int
    unit_id: str
    fragment_id: str
    ordinal: int
    source_start: int
    source_end: int
    text: str
    unit_text_digest: str
    atomic_sequence: bool
```

Contract rules:

- Every fragment maps to exactly one active unit and contiguous source range.
- Fragments are ordered within a unit; units are ordered within a turn.
- A builder may split a unit for acoustics only; it may not release an unsafe prefix or merge units with different evidence.
- Default behavior is an atomic unit sequence: interruption can stop future fragments but cannot cause a later fragment to be reclassified as independently approved.
- A unit is committed before it enters a speech queue. Revocation/stale epoch blocks unsynthesized/unqueued playback.
- Physically emitted samples cannot be retracted; the design minimizes but does not deny this limitation.

Examples:

| Case | Result |
| --- | --- |
| Deterministic pre-authorized greeting with no state claim | Potential unit only after PSSC proof. |
| “I have sent…” before Agency outcome | Not a unit; buffer. |
| “Your meeting is…” before fresh trusted context | Not a unit; buffer. |
| “The result is…” awaiting a tool | Not a unit; buffer. |
| Later model contradicts earlier prefix | Earlier prefix must not have been released absent a PSSC proof. |
| Stale/cancelled turn | All unreleased units/fragments rejected. |

## 5. PSSC — Pre-Speech Safety Controller

PSSC belongs to cognition/conversation. It is a deny-by-default release controller, not a provider feature.

### 5.1 Required proof obligations

Before an AuthorizationUnit is created, PSSC proves:

1. a deterministic route with no action, approval, memory/preference/calendar mutation, summary, rewrite, draft, translation, tool use, or Current Situation inference;
2. all suppress/rewrite policy has completed before model generation;
3. later validators can accept/reject but cannot rewrite released content;
4. no unresolved Agency, tool, memory, external, or trusted-context outcome exists;
5. turn/epoch/source ranges are contiguous and ordered;
6. each unit is independently authorized and semantically complete;
7. final content is released units plus unreleased suffix and cannot invalidate released units;
8. only one canonical final assistant message is persisted; cancellation/staleness prohibits further release/playback.

### 5.2 Eligibility classes

| Class | Policy | Examples |
| --- | --- | --- |
| Fundamentally buffered | Never early speak. | pending approval, tools, unknown external effects, stale/conflicting/private current situation. |
| Current-policy buffered | Buffer until a separate policy proof exists. | memory, summary, translation, drafts, rewrite, calendar query. |
| Later candidate | May become eligible after deterministic proof. | immutable verified lookup, explicitly pre-authorized unit route. |
| Proven safe today | None. | No arbitrary model-generated stream is early-speech eligible now. |

### 5.3 Lifecycle

```mermaid
sequenceDiagram
  participant M as Model stream
  participant C as ConversationService
  participant P as PSSC
  participant F as Fragment builder
  participant W as TTS worker
  participant V as Final validator
  participant D as Persistence
  M->>C: delta(s)
  C->>P: candidate complete unit
  P-->>C: deny or authorize
  P->>F: committed AuthorizationUnit
  F->>W: AuthorizedSpeechFragment(s)
  M->>C: terminal response
  C->>V: final candidate
  V->>D: one final assistant message
```

PSSC may be initially implemented with no eligible route. That is a valid R4 outcome: it exercises contracts while retaining buffered speech.

## 6. Adaptive acoustic fragmentation

The builder accepts only committed AuthorizationUnits. It preserves source ranges, Unicode boundaries, exact text, sequence identity, unit digest, and epoch.

Rules:

- Prefer sentence boundaries; then safe clause boundaries; never split code points, words, URLs, numbers, or abbreviations using an unreviewed heuristic.
- Apply experimental configuration: 80–240 characters and 0.7–2.5 estimated spoken seconds.
- Delay ambiguous short tails instead of inventing punctuation.
- At most two queued authorized fragments and one active synthesis job initially.
- Reject duplicate IDs, incorrect ordinals, mismatched digest/range, revoked unit, or stale epoch.
- A fragment may carry `atomic_sequence=true` when its unit must play contiguously.

## 7. Speech Continuity Controller (SCC)

Canonical states: `IDLE`, `PRIMED`, `PLAYING`, `TEMPORARY_SLOWDOWN`, `DRAINING`, `TEXT_ONLY`, `FAILED`, `CANCELLED`.

| From → to | Trigger/preconditions | Action and queue policy | Deadline owner | User-visible event | Required test |
| --- | --- | --- | --- | --- | --- |
| IDLE → PRIMED | first authorized fragment | create turn/epoch queue | SCC | “Preparing spoken reply” optional | authorized unit accepted |
| PRIMED → PLAYING | valid first PCM frame | submit frame, start player | player | spoken reply begins | first frame ordering |
| PLAYING → TEMPORARY_SLOWDOWN | queue below low watermark | preserve bounded authorized queue; do not cancel model | SCC grace timer | no interruption initially | model slowdown |
| TEMPORARY_SLOWDOWN → PLAYING | high watermark restored before grace | resume normal queue policy | SCC | none | refill |
| TEMPORARY_SLOWDOWN → DRAINING | grace expires | no new audio; finish active phrase only | player phrase cap | “Continuing in text” | sustained starvation |
| DRAINING → TEXT_ONLY | active phrase ends/cap reached | stop audio, retain valid text stream | SCC | text-only notice | active phrase finish |
| PLAYING → TEXT_ONLY | worker/device failure | stop audio immediately | SCC | sanitized audio failure | worker/device failure |
| any active → CANCELLED | security revoke, stale epoch, user cancellation | discard queue, request worker/player stop | cancellation controller | cancelled | cancellation race |
| any active → FAILED | unrecoverable protocol/internal failure | stop audio; no retry mid-turn | SCC | sanitized failure | invalid protocol |

Initial experimental configuration: 0.5-second worker staging, 1.0-second client queue, 0.25-second device feed, low watermark 0.25 seconds, high watermark 0.75 seconds, and a grace period to be measured in R6. Cancellation always overrides draining.

## 8. PCM IPC and continuous playback protocol

### 8.1 Protocol

Transport is a local length-prefixed byte stream between CLI client and isolated worker. Version negotiation occurs before model loading or synthesis.

| Message | Direction | Required fields |
| --- | --- | --- |
| `HELLO` / `HELLO_ACK` | both | protocol versions, limits, sample capabilities, worker identity. |
| `SYNTHESIZE` | client → worker | turn/epoch/unit/fragment IDs, text, digest, cancel token. |
| `PCM_FRAME` | worker → client | header, payload, sequence, frame count, EOS flag. |
| `ACK` | client → worker | contiguous received sequence and window. |
| `CANCEL` / `CANCEL_ACK` | client ↔ worker | turn/epoch, reason, confirmed/uncertain termination. |
| `ERROR` | both | typed safe reason code and scope. |
| `EOS` | worker → client | final sequence, fragment disposition. |

Frame header uses a documented binary/network-byte-order format: magic, protocol version, type, header length, payload length, turn UUID bytes, epoch, unit/fragment UUID bytes, sequence, sample rate, channels, sample format, frame count, flags, and CRC32. Exact field widths are frozen before R5 implementation. Maximum control message and PCM payload sizes are bounded; partial reads accumulate until exactly one validated frame is available.

### 8.2 PCM assumptions and memory

Initial PCM candidate: little-endian float32, mono, 24,000 Hz. Conversion happens only in the worker; the player rejects mismatching format unless explicit capability negotiation succeeds.

```text
24,000 samples/s × 1 channel × 4 bytes = 96,000 bytes/s = 93.75 KiB/s
```

| Application-controlled component | Duration | Approx. bytes |
| --- | ---: | ---: |
| Worker staging | 0.5 s | 48,000 |
| IPC frame budget | 0.25 s | 24,000 plus framing |
| Client queue | 1.0 s | 96,000 |
| Device feed | 0.25 s | 24,000 |
| Total controlled PCM | 2.0 s | 192,000 / 187.5 KiB |

MLX tensors, Python allocator memory, model weights, CoreAudio/device buffers, pipes, unified-memory behavior, and OS scheduler memory are outside this controlled PCM budget and require independent R2/R6 measurements.

### 8.3 Safety and recovery

- Backpressure window prevents worker production beyond accepted queue limits.
- Client discards stale/wrong turn or epoch frames before player submission.
- Cancellation forms a barrier: no post-barrier frame can enter the application queue; already emitted device samples are acknowledged as unretractable.
- Worker restart happens only between turns; current turn becomes text-only.
- Protocol violation stops speech, records bounded sanitized diagnostics, and preserves text conversation.

## 9. Persistence and final response consistency

| Content state | Persistence rule |
| --- | --- |
| Model delta | Ephemeral; never assistant message. |
| Candidate unit | Ephemeral unless approved bounded diagnostics are enabled. |
| Authorized/spoken fragment | Ephemeral operational evidence only; not a second conversation record. |
| Final response | Existing final validator determines exactly one canonical assistant message. |
| Cancelled/rejected response | Preserve existing truthful result behavior; never fabricate completion. |

If final validation rejects a later response, no previously released content may have been invalidated; this is why PSSC eligibility is restrictive. Partial playback is reported as spoken/queued/generated operational state only, not as a claim the conversation completed. The voice subsystem never creates a second conversation authority.

## 10. R3B–R7 roadmap

| Revision | Purpose | Prerequisites | Acceptance/rollback |
| --- | --- | --- | --- |
| R3B | Connect R3A reconstruction to existing turn lifecycle and final persistence. | R3A PASS. | No early CLI/speech; final response/persistence regression PASS; disable flag rollback. |
| R4 | Implement PSSC, AuthorizationUnit contracts, and one narrowly scoped candidate route. | R3B PASS, Security review. | Deny-by-default matrix PASS; may conclude no route eligible; remove route flag rollback. |
| R5 | Local Kokoro worker, protocol, player, SCC, Chatterbox fallback. | R2 decision and R4 contracts. | Protocol/SCC/resource tests PASS; Chatterbox selectable rollback. |
| R6 | Controlled end-to-end voice trials and performance/security acceptance. | R5 PASS, separate mic/speech consent. | Fingerprinted evidence; degradation/cancel/device tests PASS; disable streaming/TTS rollback. |
| R7 | Tune with evidence, write runbook, release decision. | R6 evidence. | Owner sign-off required; no inferred production authorization. |

### 10.1 Dependency matrix

| Later activity | R1 | R2 | R3A | Additional gate |
| --- | --- | --- | --- | --- |
| R3B | baseline compatibility | no | PASS | conversation lifecycle review |
| R4 | no | no | PASS | Security/PSSC route proof |
| R5 | latency baseline | TTS choice/cancellation evidence | no | local worker review |
| R6 | latency budget | selected engine evidence | PASS | microphone/speech acceptance |
| R7 | reporting baseline | final engine evidence | PASS | owner release decision |

## 11. Security and regression strategy

Every invariant needs a deterministic test:

| Invariant | Test evidence |
| --- | --- |
| No Agency approval/execution from stream/transcript | route/PSSC adversarial tests. |
| No memory, preference, calendar mutation | controlled path regression tests. |
| Current Situation uncertainty remains buffered | stale/conflicting/private context tests. |
| Prompt injection remains content | hostile transcript/model-content tests. |
| No duplicate/partial assistant persistence | turn/persistence integration tests. |
| No stale audio | epoch/cancellation frame tests. |
| Worker robustness | crash, timeout, malformed frame, restart-between-turn tests. |
| Playback safety | overload, underrun, device disconnect, cancellation barrier tests. |
| TTS fallback | forced Kokoro failure yields Chatterbox/full-text safe fallback. |

No test may invoke live external actions, activate unapproved providers, or infer real microphone/TTS acceptance from fake adapters.

## 12. Cross-document traceability

| Shared topic | Experimental owner | Production consumer |
| --- | --- | --- |
| R1 timing/fingerprint | Experimental plan §4 | SCC thresholds and R6 evidence. |
| Kokoro waveform/residency/cancel evidence | Experimental plan §5 | Worker/PCM implementation choice. |
| Provider stream limits and reconstruction | Experimental plan §6 | R3B trusted lifecycle. |
| R3A/R3B boundary | Experimental plan §6 | Roadmap §10. |
| Chatterbox fallback | Experimental decision | R5 rollback. |

Both documents agree: R3A has no provisional output; PSSC is cognition/conversation-owned; authorization units differ from acoustic fragments; current safe early-speech class is empty; and unverified Kokoro streaming must not be claimed.

## 13. Risks, limits, and owner decisions

- Arbitrary model text cannot be presumed truthful, prefix-stable, or eligible for early speech.
- A valid initial R4 result may be “no early-speech routes.”
- M5, MLX, model assets, language quality, and real-time factor remain evidence questions.
- Spoken output has privacy/discretion risk; mute and text-only controls must remain immediate.
- Device disconnection must never silently substitute a different output device without policy approval.
- Any exact live voice/microphone validation requires the separate bounded permission/consent flow.

Required approvals: R3B lifecycle integration; R4 precise route/PSSC proof; R5 local worker/player trial; R6 bounded real voice trial; R7 owner evidence/release decision.

## 14. Final self-review

| Required review item | Status | Evidence |
| --- | --- | --- |
| PSSC owns authorization in cognition/conversation | PASS | §§3 and 5. |
| Units differ from acoustic fragments | PASS | §4. |
| SCC transition behavior executable | PASS | §7 transition table. |
| PCM framing/resource accounting specified | PASS | §8. |
| Final response/persistence consistency | PASS | §9. |
| R3B–R7 gated | PASS | §10. |
| Chatterbox fallback retained | PASS | §§8, 10, 11. |
| No unverified Kokoro claim | PASS | §§8, 10, 12. |
| Current early speech safe | FAIL / NONE PROVEN | Explicit deny-by-default in §5. |
| Production implementation authorized | PENDING | This is planning only. |
