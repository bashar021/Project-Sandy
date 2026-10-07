# Phase 2 — Exit Criteria Checklist

Status: **COMPLETE — CLOSED 2026-10-07**. Every checked item is backed by the
completion report, Stage 9 evidence, real-world hardening, or the final
regression suite. Accepted limitations are listed in
`../phase-2/phase-2-completion.md` and are not represented as missing checks.

## Model

- [x] Real model provider connected.
- [x] Vendor SDK isolated behind provider adapter.
- [x] Provider errors normalized.
- [x] Timeouts handled.
- [x] Model configuration explicit.
- [x] Request/response IDs available.
- [x] Context/token budget enforced.
- [x] Safe model observability implemented.

## Orchestration

- [x] One authoritative intelligent interaction pipeline.
- [x] Context assembled before generation.
- [x] Reasoning integrated.
- [x] Response and action paths separated.
- [x] Diagnostics identify major stages.
- [x] Outcomes return to the interaction pipeline.

## Context

- [x] Current conversation included.
- [x] Recent conversation available.
- [x] Situation/world context available.
- [x] Relevant memory available.
- [x] Relevant knowledge available.
- [x] Goals/plans included when relevant.
- [x] Personality/preferences included when relevant.
- [x] Relationships included when relevant.
- [x] Context bounded and prioritized.
- [x] Inclusion reasons inspectable.
- [x] Provenance preserved.
- [x] Entire database never blindly sent to model.

## Memory grounding

- [x] Automatic memory retrieval works.
- [x] Manual `/search` is not required for normal grounding.
- [x] Irrelevant memories are filtered.
- [x] No-result case works.
- [x] Provenance/relevance is preserved.
- [x] Conflicts can reach reasoning.
- [x] Phase 3 memory lifecycle is not required.

## Knowledge grounding

- [x] Automatic knowledge retrieval works.
- [x] Provenance preserved.
- [x] Known vs unknown distinguishable.
- [x] Conflicting knowledge can be surfaced.
- [x] Knowledge supports grounded responses.

## Reasoning

- [x] Evidence represented.
- [x] Assumptions represented.
- [x] Uncertainty represented.
- [x] Missing information identified.
- [x] Contradictions surfaced.
- [x] Hidden chain-of-thought is not persisted/exposed.

## Conversation

- [x] Multi-turn conversation works.
- [x] Follow-up references work.
- [x] Topic continuity works.
- [x] Topic changes work.
- [x] Clarification works.
- [x] Fresh-process continuation works.

## Learning

- [x] Explicit corrections create controlled learning signals.
- [x] Accepted learning affects future relevant context/behavior.
- [x] Changes remain traceable.
- [x] Learning cannot alter security authority.

## Agency

- [x] Intelligent capability selection works.
- [x] Authorization remains mandatory.
- [x] Approval remains mandatory where required.
- [x] Unauthorized actions remain blocked.
- [x] Outcomes are recorded.

## Security

- [x] Model cannot become a privileged principal.
- [x] Model cannot grant permissions.
- [x] Model cannot bypass Agency.
- [x] Context cannot override security policy.
- [x] Approval binding remains exact.
- [x] Sensitive data is not indiscriminately sent to providers.
- [x] Audit chain remains valid.

## Persistence

- [x] Existing database preserved.
- [x] Migrations repeat safely.
- [x] Restart continuity works.
- [x] Backup/restore works.
- [x] `integrity_check` passes.
- [x] `foreign_key_check` passes.
- [x] `quick_check` passes.

## Final

- [x] Unit tests pass.
- [x] Integration tests pass.
- [x] Security tests pass.
- [x] Persistence tests pass.
- [x] End-to-end tests pass.
- [x] Retrieval/grounding evaluation passes.
- [x] Real-model or deterministic provider-fixture tests pass.
- [x] Multi-turn evaluation passes.
- [x] Restart evaluation passes.
- [x] Final architecture document matches implementation.

### Closure condition

A realistic interaction must demonstrate:

```text
request
→ context
→ memory/knowledge retrieval
→ reasoning
→ model
→ grounded response
```

and an action scenario must demonstrate:

```text
request
→ reasoning
→ capability
→ security
→ approval if needed
→ action
→ outcome
```
