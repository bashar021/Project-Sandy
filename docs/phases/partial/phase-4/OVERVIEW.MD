# Phase 4 — Context & Perception

## Authoritative scope

Phase 4 gives Sandy a reliable model of the user's **current situation** from
available evidence. It is a context-acquisition and situation-understanding
phase, not a second Phase 3 and not an action phase.

```text
observations → temporary context → lifecycle metadata → fusion
             → Current Situation Model → bounded conversational context
```

## What is already complete and reused

Phase 3 already provides identity, durable memory, memory confirmation and
supersession, the personal knowledge graph, retrieval, reasoning, security,
Agency, approvals, persistence, and provider boundaries. Phase 4 consumes
these through their existing interfaces. It must not reproduce them.

## What Phase 4 actually builds

- source-aware `Observation` and `ContextSource` contracts;
- temporary Context State separate from durable memory;
- normalization, timestamps, freshness, expiry, confidence, and provenance;
- duplicate and out-of-order handling;
- conflict and uncertainty representation;
- context-change detection;
- temporal, spatial, digital, perceptual, and bounded physical observations;
- deterministic cross-source fusion;
- evidence-backed `CurrentSituationModel` output;
- safe, scoped projection of current context to Sandy.

## What is explicitly not included

Phase 4 does not implement universal search, communication, email, file or
calendar actions, proactive execution, autonomous workflows, robotics control,
embodiment control, unrestricted smart-home control, or new durable memory and
graph databases. Those remain later-phase work.

## Completion definition

Phase 4 is complete only when the Current Situation Model is explainable,
freshness-aware, conflict-aware, scoped, isolated from durable memory, and
safe to consume; all Phase 1–3 acceptance tests continue to pass.

The detailed execution sequence is in `ROADMAP.MD`. Architecture and behavioral
acceptance requirements are in `ARCHITECTURE.MD` and `ACCEPTANCE.MD`.
