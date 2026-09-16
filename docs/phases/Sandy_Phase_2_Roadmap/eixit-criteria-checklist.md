# Phase 2 — Exit Criteria Checklist

## Model

- [ ] Real model provider connected.
- [ ] Vendor SDK isolated behind provider adapter.
- [ ] Provider errors normalized.
- [ ] Timeouts handled.
- [ ] Model configuration explicit.
- [ ] Request/response IDs available.
- [ ] Context/token budget enforced.
- [ ] Safe model observability implemented.

## Orchestration

- [ ] One authoritative intelligent interaction pipeline.
- [ ] Context assembled before generation.
- [ ] Reasoning integrated.
- [ ] Response and action paths separated.
- [ ] Diagnostics identify major stages.
- [ ] Outcomes return to the interaction pipeline.

## Context

- [ ] Current conversation included.
- [ ] Recent conversation available.
- [ ] Situation/world context available.
- [ ] Relevant memory available.
- [ ] Relevant knowledge available.
- [ ] Goals/plans included when relevant.
- [ ] Personality/preferences included when relevant.
- [ ] Relationships included when relevant.
- [ ] Context bounded and prioritized.
- [ ] Inclusion reasons inspectable.
- [ ] Provenance preserved.
- [ ] Entire database never blindly sent to model.

## Memory grounding

- [ ] Automatic memory retrieval works.
- [ ] Manual `/search` is not required for normal grounding.
- [ ] Irrelevant memories are filtered.
- [ ] No-result case works.
- [ ] Provenance/relevance is preserved.
- [ ] Conflicts can reach reasoning.
- [ ] Phase 3 memory lifecycle is not required.

## Knowledge grounding

- [ ] Automatic knowledge retrieval works.
- [ ] Provenance preserved.
- [ ] Known vs unknown distinguishable.
- [ ] Conflicting knowledge can be surfaced.
- [ ] Knowledge supports grounded responses.

## Reasoning

- [ ] Evidence represented.
- [ ] Assumptions represented.
- [ ] Uncertainty represented.
- [ ] Missing information identified.
- [ ] Contradictions surfaced.
- [ ] Hidden chain-of-thought is not persisted/exposed.

## Conversation

- [ ] Multi-turn conversation works.
- [ ] Follow-up references work.
- [ ] Topic continuity works.
- [ ] Topic changes work.
- [ ] Clarification works.
- [ ] Fresh-process continuation works.

## Learning

- [ ] Explicit corrections create controlled learning signals.
- [ ] Accepted learning affects future relevant context/behavior.
- [ ] Changes remain traceable.
- [ ] Learning cannot alter security authority.

## Agency

- [ ] Intelligent capability selection works.
- [ ] Authorization remains mandatory.
- [ ] Approval remains mandatory where required.
- [ ] Unauthorized actions remain blocked.
- [ ] Outcomes are recorded.

## Security

- [ ] Model cannot become a privileged principal.
- [ ] Model cannot grant permissions.
- [ ] Model cannot bypass Agency.
- [ ] Context cannot override security policy.
- [ ] Approval binding remains exact.
- [ ] Sensitive data is not indiscriminately sent to providers.
- [ ] Audit chain remains valid.

## Persistence

- [ ] Existing database preserved.
- [ ] Migrations repeat safely.
- [ ] Restart continuity works.
- [ ] Backup/restore works.
- [ ] `integrity_check` passes.
- [ ] `foreign_key_check` passes.
- [ ] `quick_check` passes.

## Final

- [ ] Unit tests pass.
- [ ] Integration tests pass.
- [ ] Security tests pass.
- [ ] Persistence tests pass.
- [ ] End-to-end tests pass.
- [ ] Retrieval/grounding evaluation passes.
- [ ] Real-model or deterministic provider-fixture tests pass.
- [ ] Multi-turn evaluation passes.
- [ ] Restart evaluation passes.
- [ ] Final architecture document matches implementation.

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
