# Sandy Phase 3 — Memory & Personal Knowledge

## Status

**IMPLEMENTATION IN PROGRESS — STAGES 1 THROUGH 6 COMPLETE**

Planning authorization date: **2026-10-07**

Progress: Phase 3 Stage 1 (additive memory contracts and schema migration) was
implemented and verified on **2026-10-07**. The accepted Stage 2 candidate and
confirmation policy, hybrid local semantic retrieval, and core memory lifecycle
are complete. Stages 5 and 6 now provide canonical personal entities and typed
relationships, safe alias resolution, bounded graph grounding, and integration
through the existing ContextAssembler and ReasoningEngine. Stage 7 conversation
quality and Stage 8 reliability/provider hardening remain.

Phase 2 is closed. Phase 3 may be implemented only through the identity,
persistence, conversation, orchestration, security, and Agency contracts that
Phase 2 established. Phase 2 behavior remains a mandatory regression baseline.

## Documents

| Document | Purpose |
| --- | --- |
| `00_PHASE_3_OVERVIEW.md` | Objective, scope, principles, boundaries, and target end-state |
| `01_PHASE_3_BUILD_ORDER.md` | Ordered implementation stages and stage gates |
| `02_PHASE_3_CARRYOVER_REGISTER.md` | Every accepted Phase 2 limitation and its disposition |
| `03_PHASE_3_ACCEPTANCE.md` | Functional, security, persistence, live-provider, and conversational acceptance |
| `04_PHASE_3_IMPLEMENTATION_GAP_AUDIT.md` | Current implementation truth and remaining acceptance gaps |
| `05_PHASE_3_STAGE_3_4_ACCEPTANCE_TRAIL.md` | Manual chat trail and automated verification for Stages 3 and 4 |
| `06_PHASE_3_STAGES_1_TO_4_ACCEPTANCE_TRAIL.md` | Combined manual and automated acceptance trail before Stage 5 |
| `07_PHASE_3_STAGES_5_6_ACCEPTANCE_TRAIL.md` | Manual and automated acceptance trail for graph and integration stages |

## Source of truth order

When documents disagree, use this order:

1. Security and authority invariants in the implementation and security docs.
2. This Phase 3 roadmap.
3. The archived Phase 2 completion and gap registers.
4. The broad multi-phase development roadmap.

Phase 3 planning does not authorize unrestricted autonomy, self-modifying
permissions, distributed execution, or implementation of the entire feature
catalogue.
