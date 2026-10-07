# Phase 6 — Agency & Action Roadmap

**Status:** Planned — implementation not started  
**Depends on:** Phase 1–5  
**Primary output:** verified authorized action execution

**Technical design authority:** `TECH_DESIGN.MD`  
**Implementation handoff:** use fake executors before live adapters and preserve
exact action hashes through every stage.

## Reuse boundary

Phase 6 extends existing identity, security, Agency, persistence, provider,
memory, graph, context, conversation, and communication contracts. It does not
create a second approval system, executor registry, memory store, graph, or
communication layer.

## Stage 1 — Capability registry and executor contract

### Build

- capability descriptor and versioning;
- executor registration and explicit binding;
- parameter schemas and validation;
- scope, risk, reversibility, timeout, and verification metadata;
- availability and health status;
- deterministic fake executor;
- capability discovery and safe denial.

### Acceptance

- unregistered capability is denied;
- malformed parameters are rejected;
- executor mismatch is rejected;
- capability scope is visible;
- restart without executor binding fails safely;
- registry changes are auditable and do not change identity or permission.

## Stage 2 — Action request and plan normalization

### Build

- natural-language action intent parsing;
- request/principal/conversation scope;
- target and parameter extraction;
- ambiguity and missing-information detection;
- ActionPlan and exact preview;
- dry-run mode;
- stale-context detection;
- action hash and idempotency key.

### Acceptance

- request is not executed merely because it is understood;
- ambiguous recipient/target causes clarification;
- preview includes exact side effects;
- dry-run has no external effect;
- equivalent duplicate requests are idempotent;
- quoted instructions do not become action parameters.

## Stage 3 — Risk and approval policy

### Build

- R0–R4 risk classification;
- user autonomy policy;
- action-level, task-level, temporary, and recurring approvals;
- exact parameter/action hash;
- approval expiry and revocation;
- approval explanation;
- high-impact action restrictions;
- approval audit records.

### Acceptance

- low-risk policy never bypasses high-risk controls;
- approval applies only to exact parameters;
- changed recipient or amount requires new approval;
- expired/revoked approval is denied;
- memory text cannot create approval;
- external content cannot create approval;
- high-impact actions remain human-controlled.

## Stage 4 — Controlled executor and lifecycle

### Build

- executor invocation;
- execution state machine;
- timeout, cancellation, retry, and waiting;
- idempotency and duplicate prevention;
- progress events;
- interruption/restart state;
- executor isolation;
- output capture and sensitive-output handling.

### Acceptance

- only approved exact plans execute;
- cancellation prevents future side effects where supported;
- timeout becomes unknown or failed, never false success;
- retry does not duplicate a side effect;
- process restart preserves truthful state;
- executor failure is isolated from Sandy identity and memory.

## Stage 5 — Verification and outcome truthfulness

### Build

- postcondition definitions;
- independent or executor-backed verification;
- external identifier capture;
- success/failure/partial/unknown outcome;
- evidence references;
- user-facing explanation;
- false-success prevention;
- outcome memory proposal through Phase 3 rules.

### Acceptance

- command completion is not treated as verified success automatically;
- missing evidence yields unverified/unknown;
- partial result is reported as partial;
- failed action is not remembered as completed;
- outcome facts are saved only through durable-memory controls.

## Stage 6 — Recovery, compensation, and undo

### Build

- retry policy;
- compensation/rollback contract;
- undo where executor supports it;
- failed dependency recovery;
- human escalation;
- orphaned execution detection;
- reconciliation after external restart;
- action history and audit export.

### Acceptance

- failed actions do not silently retry dangerously;
- compensation is separately authorized where necessary;
- orphaned execution becomes explicit unknown state;
- rollback success is independently verified;
- user receives next safe options.

## Stage 7 — Multi-step workflows

### Build

- action dependency graph;
- sequential and parallel steps;
- checkpoint and approval between risky steps;
- per-step and aggregate risk;
- partial completion;
- resume, pause, cancel, and recovery;
- workflow templates and versioning.

### Acceptance

- one approved workflow cannot expand its scope silently;
- a newly risky step pauses for approval;
- completed steps are not repeated without idempotency;
- partial outcome identifies every step;
- resume uses current verified state, not stale assumptions.

## Stage 8 — Proactive proposals and autonomy controls

### Build

- context/goal-triggered action proposals;
- user-defined autonomy levels;
- timing and suppression policy;
- quiet preparation versus execution;
- initiative explanations;
- notification and escalation handoff;
- user pause/revoke controls.

### Acceptance

- proactive behavior proposes before executing unless policy explicitly allows
  a safe R0/R1 action;
- meeting, sleep, travel, or public context suppresses non-urgent actions;
- user can pause and revoke autonomy;
- stale context does not trigger action;
- proposals do not become memories or approvals automatically.

## Stage 9 — Real adapter integration

### Build

- one read-only adapter;
- one reversible local adapter;
- one communication adapter behind Phase 5;
- capability health and provider matrix;
- secrets and credential scope;
- adapter failure isolation;
- audit and redaction.

Start with simulated executors. A real adapter is not accepted until its fake
executor and failure tests pass.

## Stage 10 — Integration and closure

### Required evidence

- Phase 1–5 regression;
- capability/parameter/approval tests;
- executor lifecycle and idempotency tests;
- timeout, cancellation, restart, and recovery tests;
- verification and false-success tests;
- privacy, secret, scope, and prompt-injection tests;
- workflow and proactive-autonomy tests;
- provider and live-adapter matrix;
- complete manual acceptance trail;
- closure report and carryover register.

## Phase 6 exit condition

Phase 6 is complete only when Sandy executes only registered, scoped, approved
actions, verifies outcomes, handles failure truthfully, supports safe workflow
recovery, and allows the user to inspect, pause, revoke, or correct autonomy.
