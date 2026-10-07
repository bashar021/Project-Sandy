# Phase 3 — Implementation Gap Audit

Audit date: **2026-10-07**

## Verdict

**Phase 3 is in progress and is not accepted or complete.**

Stage 1 is implemented. Parts of Stage 2 and Stage 4 are inherited or newly
implemented, but the full Phase 3 aim and acceptance matrix are not yet met.

## Acceptance gate status

| Gate | Status | Implemented evidence | Remaining gap |
| --- | --- | --- | --- |
| A — Phase 1/2 regression | PASS | Full suite remained green after schema 3 | Must remain mandatory after every stage |
| B — Truthful acquisition | PASS | Accepted Stage 2 project/profile/person proposals, confirmation, rejection, pending state, and truthful save | Broader conversational forms may expand in Stage 7, but are not a Stage 2 blocker |
| C — Hybrid retrieval | PASS | Provider-neutral local embedder, rebuildable hybrid index, lexical fallback, score diagnostics, sensitivity filtering | External embedding provider remains optional future optimization |
| D — Lifecycle/explanation | PASS | Active/superseded/invalidated/stale/revived lifecycle, temporal recall, consolidation, explicit conflict sets, `explain_memory` | Broader natural-language temporal phrasing can expand in Stage 7 |
| E — Personal knowledge graph | PASS (Stage 5 scope) | Canonical person/project/organization records, aliases, typed friend/colleague/roommate/work edges, source/confidence metadata, ambiguity handling | Goals, decisions, preferences, and event projection expand in later Stage 5/7 work |
| F — Personal-history intelligence | PARTIAL | Current/previous project, person/profile summary, bounded personal graph grounding | Evidence-based preference inference, events/decisions/lessons, “last time” and “because” |
| G — Security/privacy | PARTIAL/PASS FOUNDATION | Phase 2 authority and injection controls remain; sensitivity field exists | Sensitivity-aware provider filtering, graph/embedding injection and retention tests |
| H — Persistence/recovery | PARTIAL | Additive schema 5, alias/relationship migration, restart/backup baseline | Index rebuild/stale-index recovery, crash-injected lifecycle transitions, executor restoration policy |
| I — Provider/conversation robustness | PARTIAL | Deterministic tests, bounded typo handling, Ollama manual use | Required live-provider matrix, broader paraphrase corpus, explicit quality thresholds |

## Fixed during this audit

1. Added safe `MemoryStore.explain_memory(memory_id)` output.
2. Confirmed conversational memories now record provenance, confidence,
   direct/inferred state, sensitivity, and validity start.
3. “Why do you believe that?” now explains the durable record supporting the
   preceding grounded answer instead of falling through to identity handling.
4. Previous-project explanations identify superseded lifecycle state and the
   replacement record.
5. Added bounded support for the observed `currenly` spelling variant.
6. Added focused unit and end-to-end conversational tests.
7. Added provider-neutral hybrid semantic retrieval with a deterministic local fallback.
8. Added explicit invalidation, stale/revival, temporal recall, consolidation, and conflict-resolution lifecycle APIs.

## Required implementation sequence

1. Complete Stage 2 candidate types, policy, corrections, and sensitivity.
2. Build Stage 3 provider-neutral embeddings/index and hybrid retrieval.
3. Complete Stage 4 lifecycle, temporal history, conflict sets, and consolidation.
4. Complete Stage 7 broader personal-history and conversational-quality coverage.
5. Complete Stage 8 privacy, migration, crash, provider, and long-chat acceptance.

Phase 3 must not be marked complete until all mandatory gates pass and this
audit is replaced by a final closure report.
