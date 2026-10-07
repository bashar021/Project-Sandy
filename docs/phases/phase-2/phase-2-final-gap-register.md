# Phase 2 — Final Gap Register

Closure date: **2026-10-07**

Status: **ARCHIVED — no Phase 2 blockers remain.** Phase 3 items are tracked in
`../Sandy_Phase_3_Roadmap/02_PHASE_3_CARRYOVER_REGISTER.md`.

Baseline before Stage 9 work: **645 passed, 2 skipped** (`pytest -q`).

Classification key:

| Code | Meaning                         |
| ---- | ------------------------------- |
| A    | Verified missing functionality  |
| B    | Verified defect                 |
| C    | Unverified acceptance criterion |
| D    | Architectural debt              |
| E    | Deliberate limitation           |
| F    | Phase 3 capability              |
| G    | Future capability               |
| H    | No longer a gap                 |

| ID  | Area           | Gap                                                                                     | Evidence                                                          | Severity | Phase 2 closure? | Action                                                                 | Status                            |
| --- | -------------- | --------------------------------------------------------------------------------------- | ----------------------------------------------------------------- | -------- | ---------------- | ---------------------------------------------------------------------- | --------------------------------- |
| G01 | Agency         | Approve → revoke → execute not explicitly tested                                        | Runtime re-check existed; test missing                            | Med      | Yes              | Add Stage 9 test                                                       | **CLOSED**                        |
| G02 | Agency         | Approval did not bind parameter digest; SQL tamper could reuse approval                 | `action_approvals` lacked digest; Security bound `action_id` only | High     | Yes              | Persist `parameters_digest` on approve; verify at permission/execute   | **CLOSED**                        |
| G03 | Observability  | No safe request correlation API across layers                                           | IDs existed per hop; no `correlate_request`                       | Med      | Yes              | Add `IntelligenceOrchestrator.correlate_request`                       | **CLOSED**                        |
| G04 | Persistence    | Backup/restore continuity only asserted for identity + one memory                       | `test_backup_then_restore_startup`                                | Med      | Yes              | Multi-entity restore test (conv/memory/knowledge/goals/actions)        | **CLOSED**                        |
| G05 | Agency         | Runtime custom executors not restored after restart                                     | Stage 8 documented limitation                                     | Low      | Document + test  | Built-ins survive; custom must re-register; execute fails safely       | **DOCUMENTED LIMITATION**         |
| G06 | Provider       | Live Ollama/Gemini require credentials/env                                              | Opt-in `SANDY_LIVE_MODEL_TESTS=1`                                 | Low      | No               | Deterministic Mock/Failing coverage remains                            | **DOCUMENTED LIMITATION**         |
| G07 | Orchestrator   | ContextService fallback when assembler absent                                           | Compat for unit tests                                             | Low      | No               | KEEP; deprecate in Phase 3                                             | **DOCUMENTED LIMITATION** / **D** |
| G08 | Explainability | No dedicated `explain_memory(memory_id)` API                                            | Provenance present on grounding items                             | Low      | No               | Data available in context; API deferred                                | **PHASE 3** / **E**               |
| G09 | Observability  | Perception `correlation_id` not identical to intelligence `request_id`                  | Separate layers                                                   | Low      | No               | Documented; request_id correlation covers intelligence→agency→learning | **DOCUMENTED LIMITATION**         |
| G10 | Memory         | No embeddings / vector RAG                                                              | By design                                                         | —        | No               | Phase 3                                                                | **PHASE 3**                       |
| G11 | Knowledge      | No knowledge graph                                                                      | By design                                                         | —        | No               | Phase 3                                                                | **PHASE 3**                       |
| G12 | Agency         | No autonomous agents / tool loops                                                       | By design                                                         | —        | No               | Future / Phase 3+                                                      | **FUTURE**                        |
| G13 | Docs           | Exit checklist markdown unchecked                                                       | `eixit-criteria-checklist.md`                                     | Low      | Yes              | Reconcile in Stage 9 docs                                              | **CLOSED** (docs)                 |
| G14 | Learning       | Weak signals must not auto-authorize                                                    | Existing LearningService boundaries                               | —        | Verify           | Stage 9 adversarial learning test                                      | **CLOSED** (verified)             |
| G15 | Conversation   | Assistant must not persist on intelligence failure                                      | Existing ConversationService policy                               | —        | Verify           | Stage 9 test                                                           | **CLOSED** (verified)             |
| G16 | Context        | Assembler combines identity/conversation/world/goals/plans/personality/memory/knowledge | Stage 3–4 tests                                                   | —        | Verify           | Covered by existing + Stage 9 grounding scenarios                      | **H**                             |
| G17 | Security       | Model/memory/knowledge cannot grant authority                                           | Stage 8 + hardening suites                                        | —        | Verify           | Stage 9 adversarial scenario                                           | **H**                             |
| G18 | Crash safety   | Subprocess crash mid-execution not formally proven                                      | Single-machine SQLite transactions                                | Med      | Document         | No impossible-state claims without evidence                            | **DOCUMENTED LIMITATION**         |
| G19 | Multi-user     | Single-user architecture                                                                | By design                                                         | —        | No               | Future                                                                 | **FUTURE**                        |
| G20 | Stage 9        | Evaluation / acceptance matrix missing                                                  | Phase 2 completion deferred Stage 9                               | High     | Yes              | This closure                                                           | **CLOSED**                        |

## Summary counts

| Classification        | Count                                |
| --------------------- | ------------------------------------ |
| CLOSED                | G01–G04, G13–G15, G20 (+ verified H) |
| DOCUMENTED LIMITATION | G05–G07, G09, G18                    |
| PHASE 3               | G08, G10, G11                        |
| FUTURE                | G12, G19                             |
| BLOCKER               | **none**                             |

## Final gap classification (required)

Every gap above is exactly one of: **CLOSED**, **DOCUMENTED LIMITATION**, **PHASE 3**, **FUTURE**, or **BLOCKER**.

No unexplained blockers remain for Phase 2 closure.

This register is frozen as Phase 2 closure evidence. Any regression in a
closed item is a defect; deferred work is governed by the Phase 3 carryover
register.
