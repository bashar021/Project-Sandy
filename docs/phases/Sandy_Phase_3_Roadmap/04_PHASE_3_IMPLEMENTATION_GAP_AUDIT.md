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
| B — Truthful acquisition | PARTIAL | Supported project/profile/person proposals, confirmation, rejection, pending state, truthful save | General typed candidate extraction, sensitivity policy, broader correction intent |
| C — Hybrid retrieval | NOT IMPLEMENTED | Lexical deterministic retrieval only | Embedding boundary, vector index, hybrid ranker, fallback/index recovery/privacy evaluation |
| D — Lifecycle/explanation | PARTIAL | Active/superseded history, metadata, `explain_memory`, previous-answer provenance | Invalidated/stale/decayed/revived states, conflict sets, general temporal queries, consolidation |
| E — Personal knowledge graph | NOT IMPLEMENTED | Narrow person facts are stored as memory text | Canonical entities, aliases, typed edges, temporal relationships, graph traversal |
| F — Personal-history intelligence | PARTIAL | Current/previous project, person/profile summary | Evidence-based preference inference, events/decisions/lessons, “last time” and “because” |
| G — Security/privacy | PARTIAL/PASS FOUNDATION | Phase 2 authority and injection controls remain; sensitivity field exists | Sensitivity-aware provider filtering, graph/embedding injection and retention tests |
| H — Persistence/recovery | PARTIAL | Additive schema 3, restart/backup baseline | Index rebuild/stale-index recovery, crash-injected lifecycle transitions, executor restoration policy |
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

## Required implementation sequence

1. Complete Stage 2 candidate types, policy, corrections, and sensitivity.
2. Build Stage 3 provider-neutral embeddings/index and hybrid retrieval.
3. Complete Stage 4 lifecycle, temporal history, conflict sets, and consolidation.
4. Build Stage 5 canonical personal entities and typed relationships.
5. Integrate through the existing ContextAssembler and ReasoningEngine.
6. Complete privacy, migration, crash, provider, and long-chat acceptance.

Phase 3 must not be marked complete until all mandatory gates pass and this
audit is replaced by a final closure report.

