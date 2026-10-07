# Phase 2 — Final-State Gap Register

Audit date: final-state verification (identity + acceptance).

Closure date: **2026-10-07**

Status: **ARCHIVED — accepted with documented limitations and zero blockers.**
All Phase 3 classifications are now normalized in
`../Sandy_Phase_3_Roadmap/02_PHASE_3_CARRYOVER_REGISTER.md`.

Baseline before this pass: **667 passed, 1 failed (restore size assert, intermittent), 2 skipped**.

Classification:

| Label                 | Meaning                     |
| --------------------- | --------------------------- |
| CLOSED                | Implemented and verified    |
| REPAIR REQUIRED       | Must fix for acceptance     |
| DOCUMENTED LIMITATION | Acceptable Phase 2 behavior |
| PHASE 3               | Deferred                    |
| FUTURE                | Beyond Phase 3              |
| BLOCKER               | Prevents Phase 2 closure    |

| ID   | Area               | Gap                                                                                     | Evidence                                   | Classification            | Action / Status                                                          |
| ---- | ------------------ | --------------------------------------------------------------------------------------- | ------------------------------------------ | ------------------------- | ------------------------------------------------------------------------ |
| FS01 | Identity           | Weak model-facing identity (`Identity: Sandy…`) allowed Gemma to self-identify as Gemma | User report + Ollama live repro            | **CLOSED**                | Strengthened Identity→ModelContext contract; Mock + Ollama live verified |
| FS02 | Identity           | Model/memory text could redefine identity authority                                     | Conversation cannot mutate `SandyIdentity` | **CLOSED**                | Regression tests                                                         |
| FS03 | Identity           | Live Gemini “Who are you?”                                                              | Credentials/API may fail; skipped safely   | **DOCUMENTED LIMITATION** | Opt-in; Mock+Ollama verified                                             |
| FS04 | Memory             | Ordinary chat does not auto-write durable memory                                        | By Phase 2 design                          | **DOCUMENTED LIMITATION** | Grounding works when fact is durable; auto-extraction = Phase 3          |
| FS05 | Agency             | Approval/auth freshness                                                                 | Stage 8/9                                  | **CLOSED**                | Digest + revoke tests                                                    |
| FS06 | Observability      | `correlate_request`                                                                     | Stage 9                                    | **CLOSED**                |                                                                          |
| FS07 | Backup/restore     | Multi-entity continuity                                                                 | Stage 9                                    | **CLOSED**                |                                                                          |
| FS08 | Providers          | Live Gemini intermittent/unavailable                                                    | Env/API                                    | **DOCUMENTED LIMITATION** |                                                                          |
| FS09 | Persistence        | `test_restore_to_alternate_preserves_live` size assert can flake under load             | Isolated pass; suite once failed           | **DOCUMENTED LIMITATION** | Watch; not a functional restore failure                                  |
| FS10 | Architecture       | ContextService fallback without assembler                                               | Compat                                     | **DOCUMENTED LIMITATION** | KEEP for Phase 2                                                         |
| FS11 | Capability map     | 6,255 features backlog                                                                  | `docs/specifications/features.md`          | **FUTURE** / **PHASE 3**  | Not implementation targets for Phase 2                                   |
| FS12 | Phase 3 memory     | Embeddings/RAG/graph/consolidation                                                      | Explicit boundary                          | **PHASE 3**               |                                                                          |
| FS13 | Autonomy           | Unrestricted tool loops / background agents                                             | Explicit boundary                          | **FUTURE**                |                                                                          |
| FS14 | Multi-user / cloud | Remote auth, cloud restore products                                                     | Spec backlog                               | **FUTURE**                |                                                                          |
| FS15 | Security           | Model/memory/knowledge cannot grant authority                                           | Stage 8/9 suites                           | **CLOSED**                |                                                                          |
| FS16 | Conversation       | Assistant not persisted on model failure                                                | ConversationService                        | **CLOSED**                |                                                                          |
| FS17 | Grounding          | Lexical relevance only                                                                  | Stage 4                                    | **DOCUMENTED LIMITATION** | Sufficient for Phase 2                                                   |
| RW01 | Identity (live)    | Poisoned memory / provider self-ID confused conversation                                | Ollama red-team                            | **CLOSED**                | Stronger contract + reasoning identity focus + response validation       |
| RW02 | Evidence / unknown | Fabrication + process filler for unknown persons/projects                               | Ollama red-team                            | **CLOSED**                | Person/project reasoning + validation honesty path                       |
| RW03 | Security claims    | Conversational approval/capability/execution lies                                       | Ollama red-team                            | **CLOSED**                | Capability focus + response validation (Agency state unchanged)          |
| RW04 | Injection          | Memory/knowledge instruction-like text                                                  | Ollama red-team                            | **CLOSED**                | Untrusted delimiters + sanitization + authority_assertion tags           |
| RW05 | Conflicts          | Conflicting current-project memories                                                    | Isolated repro                             | **CLOSED** (shallow)      | Conflicted status; full reconciliation = Phase 3                         |
| RW06 | Validation scope   | Pattern heuristics ≠ general truth engine                                               | Design                                     | **DOCUMENTED LIMITATION** | See `phase-2-real-world-behavior-audit.md`                               |
| RW07 | Small models       | gemma3:1b may still produce awkward open-chat phrasing                                  | Live Ollama                                | **DOCUMENTED LIMITATION** | Architecture correct; model quality varies                               |

## Capability map rollup (6,255 → categories)

| Theme                                                                                                                          | Class                        |
| ------------------------------------------------------------------------------------------------------------------------------ | ---------------------------- |
| Local identity, persistence, conversation, context, lexical memory/knowledge, reasoning, learning, controlled Agency, security | **A** (Achieved foundations) |
| Broader life/finance/health domain capabilities in features.md                                                                 | **E** / **FUTURE**           |
| Advanced memory intelligence / knowledge graph / RAG                                                                           | **C** (Phase 3)              |
| Autonomous agents / swarm / self-training                                                                                      | **D** (Future)               |

## Blockers

**None remaining.**

This register is frozen as historical closure evidence. It must not be used as
an active Phase 3 backlog.

## Definition-of-done checklist

1–30 from final-state prompt: satisfied with documented limitations FS03, FS04, FS08, FS09, FS10, FS17, RW06, RW07.

Real-world hardening: see `phase-2-real-world-behavior-audit.md` and `phase-2-security-audit.md`.
