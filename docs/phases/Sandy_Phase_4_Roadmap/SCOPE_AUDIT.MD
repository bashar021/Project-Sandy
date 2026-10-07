# Phase 4 — Scope Audit Against Phase 3, Specifications, and Master Roadmap

Audit date: **2026-10-07**
Status: **Applied to the Phase 4 roadmap, architecture, and acceptance documents**

## Verdict

Phase 4 is architecturally suitable for Sandy and is aligned with the master
roadmap's Phase 4 objective: **Context & Perception**. It is not yet ready for
implementation exactly as written because the roadmap contains repeated Phase
3 foundations and several capabilities that belong to later phases.

The correct Phase 4 boundary is:

```text
authoritative observations
    → normalized temporary context
    → freshness/provenance/confidence
    → context fusion
    → Current Situation Model
    → bounded Sandy/model consumption
```

Phase 4 must reuse Phase 3 authorities and must not create a second memory,
knowledge graph, reasoning, Agency, identity, or provider orchestration path.

## Phase 3 capabilities to reuse, not rebuild

| Existing Phase 3 capability | Phase 4 treatment |
| --- | --- |
| Memory provenance, confidence, sensitivity, validity, supersession, stale/revival | Reuse as durable-history evidence; temporary observations remain separate |
| Personal entities, aliases, typed relationships, temporal qualifiers | Reuse canonical entities; add only temporary contextual associations |
| Hybrid retrieval and semantic fallback | Use as one bounded evidence source; do not create a second retrieval engine |
| ContextAssembler and ReasoningEngine | Extend through existing contracts; no parallel context/orchestration path |
| Identity and authority boundaries | Treat as immutable authorities |
| Agency, approval, capability, and executor controls | Context can inform actions but never grant authority |
| Persistence, migration, backup/restore, and schema controls | Extend through additive migrations only |
| Conversation, provider, and response safety | Preserve as mandatory regression gates |

These are not Phase 4 deliverables. Reimplementing them would create duplicate
truth stores and regressions.

## Phase 4 work that is genuinely new

- `Observation` and `ContextSource` contracts;
- temporary Context State separate from durable Memory;
- observation normalization and validation;
- source, timestamp, freshness, confidence, and scope handling;
- duplicate and out-of-order observation policy;
- context expiration without deleting intentional history;
- conflict representation between current observations;
- change detection and context-change events;
- deterministic context fusion;
- Current Situation Model;
- bounded, inspectable situation explanations;
- simulated adapters before real OS/application/sensor integrations;
- privacy/minimization rules for current-world evidence.

## Features specification alignment

The feature catalogue is a long-term capability backlog, not a Phase 4
acceptance list. Phase 4 is on track for the following specification themes:

| Feature themes | Phase 4 relationship |
| --- | --- |
| 19–20 life context and life-context understanding | Current context complements Phase 3 durable personal knowledge |
| 53 habit awareness | Only observation/context foundations; pattern discovery remains later |
| 57 context-aware interaction | Bounded situation context input, not full communication intelligence |
| 68, 80 device awareness/status | Context adapters and observation contracts only |
| 86 personal information landscape | Context representation only; universal search remains later |
| 116 situation awareness | Primary Phase 4 target |
| 169 situational awareness | Primary context objective, bounded by evidence |
| 247 contextual chat and 250 interface awareness | Context signals may be consumed; interaction expansion belongs to Phase 5 |

The following feature catalogue areas must not be pulled into Phase 4
acceptance: web/universal search, communication management, file actions,
proactive behavior, action execution, meeting intelligence, multi-device
continuity, remote device control, robotics, financial intelligence, and
autonomous/background operation. Their foundations may be represented as
future adapter contracts, but they are not Phase 4 implementation targets.

## Duplicate or re-scoped roadmap items

The following Phase 4 wording is retained only with the stated boundary:

| Roadmap wording | Correct interpretation |
| --- | --- |
| Provenance, confidence, freshness, conflicts | New metadata for temporary observations; do not duplicate Phase 3 memory metadata |
| Digital relationship graph | Temporary context links between active digital entities; Phase 3 personal graph remains canonical |
| Digital project understanding | Relate current digital observations to existing Phase 3 projects; no new project truth store |
| Universal digital search | Deferred to later research/search phases; Phase 4 may expose context references only |
| Physical-world intelligence and embodiment | Simulated observation contracts only in Phase 4; real robotics/embodiment is future |
| Audio, video, screen, and multimodal perception | Provider-neutral observation boundary and deterministic fixtures first; real providers are optional adapters |
| Contextual chat | Bounded consumption of Current Situation Model; communication and personality evolution remain Phase 5 |
| Memory/context separation | A Phase 4 invariant and integration test, not a new memory subsystem |

## Required roadmap changes before implementation

1. Mark Phase 4 as **planned — scope audited**, not started.
2. Add this audit to the Phase 4 document index.
3. Add a Phase 3 reuse gate to every Phase 4 stage.
4. Make Stage 1–2 observation/context contracts mandatory before providers.
5. Require deterministic simulated adapters for every source category.
6. Move real universal search, communications, actions, robotics, and
   multi-device execution to their later roadmap phases.
7. Make Current Situation Model the only Phase 4 completion output.

## Suitability conclusion

The architecture is suitable for Sandy if Phase 4 remains an evidence and
current-situation phase. It becomes unsuitable if it creates duplicate memory
or graph stores, lets model output become context truth, or attempts to deliver
the entire feature catalogue through context adapters.
