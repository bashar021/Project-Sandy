# Sandy — Phase 1 Development Checklist

## Week 0 — Preparation

- [ ] Create repository.
- [ ] Decide language/runtime.
- [ ] Decide initial database.
- [ ] Decide initial model provider.
- [ ] Define configuration.
- [ ] Set up local run command.
- [ ] Set up tests.
- [ ] Set up logging.
- [ ] Create migrations.
- [ ] Copy Phase 1 docs into repository.
- [ ] Create issue/task board.

## Week 1 — Kernel

- [ ] Runtime starts.
- [ ] Runtime stops cleanly.
- [ ] Configuration loads.
- [ ] Logging works.
- [ ] Sessions exist.
- [ ] Event loop exists.
- [ ] Model adapter exists.
- [ ] Basic request/response works.
- [ ] State persistence exists.

## Week 2 — Identity

- [ ] Sandy identity record exists.
- [ ] User profile exists.
- [ ] Personality profile exists.
- [ ] Identity is injected into context.
- [ ] Identity survives restart.
- [ ] Identity is independent from model provider.

## Week 3 — Memory

- [ ] Memory schema exists.
- [ ] Memory creation works.
- [ ] Memory retrieval works.
- [ ] Memory ranking works.
- [ ] Memory provenance works.
- [ ] Importance/confidence exist.
- [ ] Correction works.
- [ ] Supersession works.
- [ ] Memory tests pass.

## Week 4 — Knowledge

- [ ] Entities work.
- [ ] Relationships work.
- [ ] Project model works.
- [ ] Task model works.
- [ ] Goal model works.
- [ ] Knowledge updates from memory.
- [ ] Multi-hop retrieval works.

## Week 5 — Context

- [ ] CurrentSituation exists.
- [ ] Context assembler works.
- [ ] Relevant memories are selected.
- [ ] Relevant knowledge is selected.
- [ ] Active project/task are selected.
- [ ] Goals are included.
- [ ] Uncertainty is represented.

## Week 6 — Reasoning + basic planning

- [ ] Intent classification works.
- [ ] Context-aware response works.
- [ ] Basic planning works.
- [ ] Uncertainty handling works.
- [ ] Structured reasoning metadata is recorded.
- [ ] Full conversational loop works.

## Week 7 — Agency

- [ ] Capability registry works.
- [ ] Input validation works.
- [ ] Permission check works.
- [ ] Approval flow works.
- [ ] Action execution works.
- [ ] Verification works.
- [ ] Action history works.
- [ ] Failure handling works.

## Week 8 — Learning

- [ ] Experience model works.
- [ ] Correction learning works.
- [ ] Outcome recording works.
- [ ] Memory update works.
- [ ] Knowledge update works.
- [ ] One-off vs durable preference distinction exists.

## Week 9 — Interface + observability

- [ ] Usable chat UI exists.
- [ ] Session history works.
- [ ] Action approval UI works.
- [ ] Tool result display works.
- [ ] Error states work.
- [ ] Audit viewer/basic diagnostics exist.

## Week 10 — Recovery + hardening

- [ ] Backup works.
- [ ] Restore works.
- [ ] Migration works.
- [ ] Crash recovery works.
- [ ] Security checks pass.
- [ ] Acceptance tests pass.
- [ ] 7-day continuity test passes.

## If the build takes longer

Do not skip:

- identity
- memory
- provenance
- context
- action approval
- outcome recording
- backup/recovery

Instead defer:

- advanced voice
- multimodal perception
- complex autonomous planning
- broad external integrations
- sophisticated multi-agent orchestration
- advanced personality evolution
- broad financial/business intelligence
- physical embodiment

## Daily development loop

Every development session should follow:

1. Pick one vertical slice.
2. Implement it.
3. Test it.
4. Use Sandy with the feature.
5. Record failures.
6. Fix the highest-value failure.
7. Update the relevant design document.
8. Commit the working state.
