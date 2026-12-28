# Phase 6 — Agency & Action

## Status

**Phase:** 6  
**Depends on:** Phase 1–5  
**Status:** Repository implementation complete for frozen local scope; Stage F
Gates 1–5 locally accepted. External capabilities remain deferred and production
deployment remains a separate decision. See `README.md` for current evidence.
**Primary output:** verified, user-authorized action execution

The complete execution and integration plan is defined in `PLAN.MD`.

## 1. Purpose

Phase 6 transforms Sandy from a system that can recommend or prepare work into
a system that can perform authorized external actions and report truthfully on
their outcomes.

The central boundary is:

```text
understand → prepare → explain → approve → execute → verify → report
```

Phase 6 owns the execution segment. It does not replace Phase 3 memory,
Phase 4 context, Phase 5 communication, or the security contracts built before
it.

## 2. Reused foundations

- Phase 1 capability, persistence, task, file, and runtime contracts;
- Phase 2 orchestration and provider boundaries;
- Phase 3 identity, memory, graph, retrieval, provenance, privacy, and Agency
  foundations;
- Phase 4 Current Situation Model and context freshness/scope;
- Phase 5 interaction, communication drafts, notification, and handoff
  contracts.

## 3. New Phase 6 capabilities

- capability discovery and executor binding;
- action intent normalization;
- action plans and immutable parameters;
- dry-run and preview;
- risk classification;
- approval policies and approval requests;
- action execution and idempotency;
- progress, waiting, retry, timeout, cancellation, and escalation;
- result verification and evidence;
- undo, compensation, recovery, and failure reporting;
- user autonomy settings and proactive action proposals;
- complete audit trail.

## 4. Explicit non-goals

Phase 6 does not create unrestricted autonomy, self-modifying permissions,
unbounded background agents, financial authority, hidden execution, a new
identity system, a new memory/graph system, or a new communication layer.

High-risk financial, legal, health, account, deletion, and external-contact
actions require explicit capability, scope, approval, execution, verification,
and auditable outcome evidence.

## 5. User outcome

At the end of Phase 6, the user can say:

> “Prepare this action, show me exactly what will happen, ask for approval when
> required, execute only the approved parameters, verify the result, and tell me
> honestly what happened.”
