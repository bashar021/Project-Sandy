# Phase 3 — Carryover Register

## Purpose

This register is the single active destination for incomplete, limited, or
deferred items discovered during Phase 2 closure. The archived Phase 2 gap
registers remain evidence and must not become competing backlogs.

## Classification

| Class | Meaning |
| --- | --- |
| P3-CORE | Required for the Phase 3 objective |
| P3-HARDENING | Required before Phase 3 closure, but not a memory feature |
| ACCEPTED | Known operating constraint; document and monitor |
| FUTURE | Explicitly outside Phase 3 |

## Active carryovers

| ID | Source | Item | Class | Owner stage | Completion evidence |
| --- | --- | --- | --- | --- | --- |
| P3-C01 | G10, FS12, FS17, RW-L3 | Lexical grounding lacks semantic retrieval, embeddings, and RAG | P3-CORE | 3 | **CLOSED:** provider-neutral local semantic embedder, rebuildable hybrid index, lexical fallback, score diagnostics, sensitivity filtering, and tests |
| P3-C02 | G11, FS12 | No personal knowledge graph | P3-CORE | 5 | **CLOSED:** entity, relationship, provenance, alias, ambiguity, temporal qualifier, and graph-query tests |
| P3-C03 | FS04 | Ordinary conversation lacks general structured memory-candidate extraction | P3-CORE | 2 | **CLOSED:** accepted Stage 2 proposal extraction, statement/question separation, confirmation, rejection, and truthfulness tests |
| P3-C04 | G08 | No dedicated safe `explain_memory(memory_id)` API | P3-CORE | 4 | **CLOSED:** API and conversational provenance/lifecycle explanation tests added |
| P3-C05 | RW05, RW-L4 | Reconciliation is shallow; current/historical/contradictory facts need a full lifecycle | P3-CORE | 4 | **CLOSED:** supersession, invalidation, stale/revival, temporal recall, consolidation, explicit conflict sets, and provenance tests |
| P3-C06 | Acceptance chats | Typo, paraphrase, list, and statement-versus-question handling is incomplete | P3-CORE | 2 and 7 | **CLOSED:** fixed intent corpus, typo/paraphrase/list tests, pending-proposal boundaries, and long-chat regression |
| P3-C07 | Acceptance chats | Person/entity recall needs general aliases, coreference, relationship traversal, and temporal relationship corrections | P3-CORE | 5 and 7 | **CLOSED:** person/friend/colleague/alias/ambiguity/prior-work/timeline-correction trails |
| P3-C08 | G07, FS10 | ContextService fallback remains as an orchestration compatibility shim | P3-HARDENING | 6 | **ACCEPTED LIMITATION:** retained as a read-only compatibility API; production orchestration uses ContextAssembler and regression equivalence passes |
| P3-C09 | G06, FS03, FS08, RW-L5 | Live provider coverage is opt-in and environment-dependent | P3-HARDENING | 8 | **CLOSED:** Mock required profile passes; Ollama `llama3:8b` live profile passes; Gemini is explicitly optional/unavailable without `GEMINI_API_KEY` |
| P3-C10 | G05 | Runtime custom executors require re-registration after restart | P3-HARDENING | 8 | **ACCEPTED LIMITATION:** capabilities/actions persist, custom executor bindings require explicit re-registration and fail safely; tests cover no false execution |
| P3-C11 | G09 | Perception correlation ID and intelligence request ID are separate | P3-HARDENING | 8 | **CLOSED:** correlation mapping and interaction inspection tests pass |
| P3-C12 | G18 | Formal mid-execution process-kill behavior is not proven | P3-HARDENING | 8 | **ACCEPTED LIMITATION:** provider process-kill cannot be forcibly guaranteed in this local Python runtime; interruption/restart and no-false-outcome guarantees are tested |
| P3-C13 | FS09 | Historical alternate-restore size assertion showed load sensitivity | P3-HARDENING | 0 and 8 | **CLOSED:** semantic backup/restore integrity is tested; byte-size equality is not used as a truth criterion |
| P3-C14 | RW-L2 | Pattern validation is not a general truth engine | P3-HARDENING | 2, 6, and 8 | **ACCEPTED LIMITATION:** patterns only select bounded proposals; durable truth remains behind Memory/World/Agency authorities and adversarial tests pass |
| P3-C15 | RW-L6 | Environment configuration is process-env only; `.env` is not auto-loaded | ACCEPTED | 8 | **ACCEPTED LIMITATION:** explicit process environment is the documented configuration policy; no implicit secret loading |
| P3-C16 | RW-L1 | Very small models may produce awkward open-chat phrasing | ACCEPTED | 7 and 8 | **ACCEPTED LIMITATION:** deterministic factual, authority, and persistence paths are provider-independent; open-chat style may vary |

## Explicitly future, not Phase 3

| ID | Source | Item | Reason |
| --- | --- | --- | --- |
| F-01 | G12, FS13 | Unrestricted agents, background autonomy, and open-ended tool loops | Different safety and product phase |
| F-02 | G19, FS14 | Multi-user/cloud/distributed identity and execution | Requires remote auth and distributed consistency design |
| F-03 | Phase 2 completion | Self-training, model routing, and distributed Agency | Not required for personal memory intelligence |
| F-04 | FS11 | Entire 6,255-item capability catalogue | Product backlog, not a phase acceptance target |

## Carryover rule

Every active item must be resolved in the Phase 3 completion report as
**closed**, **accepted limitation**, or **future with explicit approval**. No
item may disappear merely because tests for it were not run.
