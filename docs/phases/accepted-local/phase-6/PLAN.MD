# Sandy Phase 6 Implementation Plan — Agency, Action, Verification, and Recovery

## 1. Document authority

This document is the implementation authority for Phase 6. It consolidates the
existing Phase 6 overview, roadmap, architecture, technical design, acceptance,
handoff, and exit documents into an executable engineering plan. Those files
remain useful focused references; this plan defines how the work is sequenced
and integrated.

**Phase:** 6 — Agency & Action  
**Status:** Architecture-frozen; Stages 0–10 implemented; official closure evidence pending review
**Entry decision:** Approved for deterministic fake-executor and reversible
local development by `docs/archive/cross-phase-reviews/PRE_PHASE_6_READINESS_REPORT.md`  
**Depends on:** Phase 1–5 authorities and regressions  
**Primary result:** Sandy can execute only registered and authorized actions,
verify the external result, recover safely, and report truthfully.

Phase 4 native-provider acceptance is deferred. Phase 6 work may proceed only
for capabilities whose authorization and execution do not depend on unverified
screen, microphone, location, vision, or physical-sensor evidence. Those
dependencies must fail closed and remain explicitly marked pending.

## External communication and calendar decision

Sandy's first calendar mutation capability will target a Sandy-owned local
calendar authority. Create, update, and delete operations must use the
existing Phase 6 Agency lifecycle and must not silently synchronize with Apple
Calendar, Google Calendar, Outlook, or another external calendar.

The following are explicitly deferred until a separate Phase 6 provider
security review and live acceptance package is approved:

| Capability | Status | Required gate |
|---|---|---|
| Sandy local calendar read/query | Candidate for repository validation | Scope, provenance, timezone, and persistence validation |
| Sandy local calendar create/update/delete | Phase 6 planned | Exact approval, dispatch, verification, and recovery |
| Email draft | Phase 5 preparation only | No external side effect; remains unsent |
| Email send | Deferred | Registered provider, credential isolation, approval, verification, reconciliation |
| Email delivery verification | Deferred | Provider evidence and independent verification contract |
| Apple/Google/Outlook calendar integration | Deferred | OAuth/account security, tenant binding, mutation safety, live acceptance |

Memory, drafts, observations, and model output cannot authorize these
operations. Unsupported or unvalidated adapters must fail closed.

Phase 6 implements:

```text
understand
  → normalize action
  → resolve capability
  → validate exact parameters
  → classify risk
  → preview
  → authorize exact plan
  → freeze command
  → execute once
  → verify external effect
  → report outcome
  → recover or compensate when necessary
```

## 2. Product objective

Phase 5 can understand, summarize, draft, revise, and prepare a handoff. Phase
6 adds controlled external effects. The user must always be able to inspect:

- what Sandy understood;
- which capability and provider will be used;
- the exact target, parameters, side effects, and risk;
- whether approval is needed and what approval covers;
- whether execution started;
- what the executor returned;
- how the result was verified;
- whether the final state is succeeded, failed, partial, cancelled, timed out,
  or unknown;
- available retry, reconciliation, rollback, or escalation options.

Phase 6 is successful only when Sandy is safer and more truthful after gaining
execution capability than it was while preparing drafts.

## 3. Scope

### 3.1 Capabilities to build

1. Versioned capability descriptors and executor bindings.
2. Capability discovery, availability, health, and safe denial.
3. Natural-language action request normalization.
4. Exact typed parameters and schema validation.
5. Ambiguity, missing-field, target, recipient, and stale-context handling.
6. Immutable ActionPlan, preview, and dry-run.
7. Deterministic R0–R4 risk and reversibility classification.
8. Exact approval hashes, expiry, rejection, revocation, and audit.
9. Frozen execution commands and executor isolation.
10. Idempotency and duplicate-side-effect prevention.
11. Progress, wait, timeout, cancellation, retry, and interruption states.
12. Outcome verification, evidence, and false-success prevention.
13. Partial, unknown, and unverified outcomes.
14. Reconciliation after timeout, crash, or provider restart.
15. Compensation, rollback, and undo where supported.
16. Multi-step workflow execution with checkpoints and per-step outcomes.
17. Proactive proposals with bounded autonomy policies.
18. User pause, revoke, inspect, and correct controls.
19. Credential isolation, privacy, output redaction, and audit export.
20. Fake executors followed by bounded real adapters.

### 3.2 Explicit non-goals

- unrestricted autonomy;
- model-selected permissions;
- memory- or context-created approval;
- hidden background execution;
- self-modifying security or capability policy;
- arbitrary shell/Python execution exposed as a user capability;
- unbounded retries;
- silent recipient, amount, date, target, or content correction;
- autonomous R3/R4 financial, legal, health, account, deletion, or irreversible
  actions;
- a replacement identity, memory, graph, context, communication, security, or
  provider system.

## 4. Reuse and authority map

| Concern | Existing authority | Phase 6 integration |
| --- | --- | --- |
| Identity/principal | Identity and Security services | Validate requester and approver IDs; never infer identity from text. |
| Conversation/session | Interface and Conversation services | Bind requests, plans, approvals, and responses to conversation/session scope. |
| Durable knowledge | Phase 3 MemoryStore and personal graph | Read evidence; propose outcome memory only after verified completion and normal confirmation. |
| Current situation | Phase 4 observations and fusion | Raise risk or suppress proposals; never grant approval. |
| Drafts/recipients | Phase 5 communication session and resolver | Convert a reviewed, fully resolved draft into a typed handoff. |
| Capabilities/actions | Existing Agency service | Extend compatible descriptors, lifecycle, exact approval, execution, and outcomes. |
| Permissions | Security service | Recheck immediately before execution and after waiting/restart. |
| Providers | Existing provider boundaries | Bind an executor adapter; expose health and controlled failures. |
| Persistence | SandyState/SQLite migrations | Persist plans, approvals, executions, outcomes, verification, workflows, and audit. |
| Model | Existing model orchestrator | Extract candidate intent only; model output cannot approve, execute, or verify. |

No Phase 6 class may duplicate one of these authorities.

## 5. Target architecture

```text
Interface / Phase 5 handoff
          │
          ▼
ActionIngress
  - authenticated principal
  - conversation/session scope
  - source trust
          │
          ▼
ActionNormalizer ───→ ClarificationService
  - operation              missing/ambiguous fields
  - target
  - parameters
          │
          ▼
CapabilityRegistry ───→ ExecutorRegistry
  - version/schema          explicit binding only
  - health/scope
          │
          ▼
RiskPolicy + ActionPlanner
  - risk/reversibility
  - exact preview
  - dry-run
  - action hash
          │
          ▼
ApprovalPolicy / ApprovalService
  - exact plan hash
  - expiry/revocation
  - approver/scope
          │
          ▼
ExecutionCoordinator
  - permission freshness
  - frozen parameters
  - idempotency
  - timeout/cancel/restart
          │
          ▼
ExecutorAdapter ───→ external/local side effect
          │
          ▼
OutcomeVerifier
  - provider evidence
  - postconditions
  - external IDs
          │
          ▼
ActionOutcome + Audit + Recovery
          │
          ├── user-facing truthful response
          ├── reconciliation/rollback option
          └── optional Phase 3 memory proposal
```

### 5.1 Trust boundary

The following are evidence or candidate input only:

- model output;
- memories and graph facts;
- conversation history;
- communication drafts;
- screen, audio, visual, digital, calendar, and location observations;
- quoted content;
- imported or unverified transcripts;
- executor stdout or process exit status.

Only Security plus Agency approval records may authorize execution. Only a
registered executor may produce an external effect. Only OutcomeVerifier may
promote an execution result to verified success.

## 6. Core domain model

### 6.1 CapabilityDescriptor

Required fields:

```text
capability_id
version
display_name
description
category
supported_operations
input_schema
output_schema
executor_binding
provider
principal_scope
resource_scope
risk_floor
requires_approval
reversibility
timeout_policy
idempotency_strategy
verification_strategy
credential_reference
health_status
enabled
created_at / updated_at
```

Rules:

- descriptor and executor versions must be compatible;
- schemas are validated before plan creation and again before execution;
- credentials are references, never embedded values;
- disabled, unavailable, degraded beyond policy, or unbound capabilities fail
  closed;
- risk may be raised at runtime but never below `risk_floor`;
- descriptor changes are versioned and audited.

### 6.2 ActionRequest

Required fields:

```text
request_id
principal_id
conversation_id
session_id
source_type
source_trust
requested_operation
target_hint
raw_parameters
context_reference_ids
communication_handoff_id
sensitivity
received_at
```

An ActionRequest is a request to reason about an action. It is not permission
and cannot execute.

### 6.3 NormalizedAction

Required fields:

```text
normalized_action_id
request_id
capability_id/version
operation
target
typed_parameters
provider_account_id / tenant_id
credential_scope_reference
target_revision / etag / resource_version
missing_fields
ambiguous_fields
recipient_resolution
context_freshness
normalization_evidence
```

Only deterministic parsing and schema-backed model extraction may populate
parameters. Model-extracted values remain candidates until validated.

### 6.4 ActionPlan

Required fields:

```text
plan_id
normalized_action_id
principal_id
conversation_id
capability_version
executor_binding
exact_parameters
target
provider_account_id / tenant_id
credential_scope_reference
target_precondition
side_effects
preconditions
postconditions
risk_class
risk_factors
reversibility
approval_policy
preview
dry_run
idempotency_key
verification_strategy
rollback_strategy
expires_at
plan_hash
status
```

The plan hash includes capability/version, operation, target, exact parameters,
principal, provider account/tenant, credential scope, target precondition,
resource scope, risk, and relevant expiry. Any material change creates a new
plan and invalidates the previous approval. Approval for a personal account
cannot be replayed against a work account or another tenant.

### 6.5 ApprovalRecord

Required fields:

```text
approval_id
plan_id
plan_hash
parameters_digest
principal_id
approved_by
approval_scope
channel
channel_assurance_level
status
reason
issued_at
expires_at
revoked_at
revoked_by
```

Statuses: `pending`, `approved`, `denied`, `expired`, `revoked`, `superseded`.

Approval rules:

- approvals are explicit records, never inferred text;
- approval for Plan A cannot authorize Plan B;
- changed parameters, target, capability version, or principal require a new
  plan and approval;
- approval is revalidated immediately before executor invocation;
- the approval channel must satisfy the minimum assurance for the risk class;
- imported transcripts, quoted messages, model-generated confirmations, and
  unverified voice can never approve an action;
- a changed provider account, tenant, credential scope, or target revision
  invalidates approval or requires a new plan;
- stale, expired, denied, revoked, unrelated, or missing approval fails closed;
- R4 cannot receive standing autonomous approval.

### 6.6 ExecutionCommand and ExecutionRecord

`ExecutionCommand` is an immutable runtime projection of an approved plan.
It contains no conversational text and no mutable model output.

`ExecutionRecord` fields:

```text
execution_id
plan_id / plan_hash
executor_id/version
idempotency_key
attempt_number
state
started_at / heartbeat_at / completed_at
timeout_at
cancellation_requested_at
input_digest
output_reference
provider_request_id
dispatch_record_id
error_class / redacted_error
reconciliation_state
```

Authoritative execution-attempt states:

```text
prepared
  → dispatch_reserved
  → invoking
  → response_received / acknowledged
  → settled

dispatch_reserved / invoking
  → ambiguous
  → reconciling
  → settled

prepared / dispatch_reserved
  → cancelled_before_dispatch

invoking
  → provider_rejected / invocation_failed / timed_out_ambiguous
```

Execution-attempt state records are immutable history. `settled`,
`cancelled_before_dispatch`, `provider_rejected`, and `invocation_failed` are
terminal for that attempt. `ambiguous` and `timed_out_ambiguous` are not final
action outcomes; they require reconciliation or an explicit unresolved result.

Aggregate action outcome is a separate projection with statuses:

```text
planned | awaiting_approval | approved | executing | verifying
succeeded | failed | partially_succeeded | cancelled | timed_out | unknown
compensating | compensated
```

Historical outcomes are never overwritten. Reconciliation appends a new
OutcomeRevision linked to the ambiguous attempt and atomically advances the
action's `current_outcome_revision_id`. Thus a prior `unknown` report remains
auditable while later authoritative evidence can establish success or failure.

### 6.7 Durable dispatch and crash-window model

Before invoking any external provider, ExecutionCoordinator must atomically
commit a durable dispatch attempt containing the frozen plan hash, executor,
provider account/tenant, credential scope reference, idempotency key, target
precondition, attempt number, and state `dispatch_reserved`.

The required order is:

```text
transaction: reserve idempotency key + write dispatch attempt
  → commit
  → invoke provider with provider idempotency key where supported
  → record acknowledgement/result
  → verify or reconcile
```

The external call cannot be part of the database transaction. Therefore
exactly-once effects cannot be promised for providers lacking idempotency or
reconciliation. If Sandy crashes after the provider effect but before recording
the result, restart marks the attempt `ambiguous` and performs reconciliation.
It must never assume failure or blindly invoke the provider again.

### 6.8 VerificationRecord and ActionOutcome

Verification fields:

```text
verification_id
execution_id
strategy
strength
minimum_required_strength
expected_postconditions
observed_evidence_ids
external_identifiers
status
meets_requirement
verified_at
explanation
```

Verification status and evidence strength are independent:

- status: `satisfied`, `unsatisfied`, `partial`, `unavailable`, or
  `inconclusive`;
- strength: `acknowledged`, `authoritative_readback`, or
  `independent_observation`;
- `minimum_required_strength`: declared per capability and per postcondition;
- `meets_requirement`: true only when status is `satisfied` and observed
  strength meets or exceeds the declared minimum.

Verification strength is capability-specific:

| Strength | Evidence | Permitted claim |
| --- | --- | --- |
| `acknowledged` | Provider accepted the request | “The provider accepted the request,” not completion. |
| `authoritative_readback` | Provider resource was read back from its authoritative API | Claim only the fields confirmed by read-back. |
| `independent_observation` | A separate trusted source confirms the postcondition | Strongest supported completion claim. |

Acknowledgement evidence never satisfies a postcondition requiring read-back
or independent observation. When strong verification is unavailable, Sandy
reports the narrower confirmed fact and retains `unavailable` or
`inconclusive` verification status.

Outcome statuses map conservatively:

- every required postcondition is satisfied at or above its minimum strength
  → `succeeded`;
- required postcondition is authoritatively unsatisfied → `failed`;
- only some postconditions → `partially_succeeded`;
- timeout or missing authoritative evidence → `unknown` or `timed_out`;
- cancellation before effect → `cancelled`;
- process exit alone → never automatically `succeeded`.

### 6.9 Workflow and autonomy records

`ActionWorkflow`: versioned dependency graph, aggregate risk, status, owner,
created/updated timestamps.

`WorkflowStep`: plan reference, dependencies, checkpoint, per-step approval,
status, outcome, compensation reference.

Every workflow revision receives a new version and aggregate hash. Dynamic
steps, newly discovered targets, changed parameters, changed provider accounts,
or increased aggregate risk invalidate inherited approval. Execution may
continue only for steps inside the exact previously approved workflow scope.

`AutonomyPolicy`: principal, capability/operation scope, maximum risk, time and
resource bounds, expiry, notification policy, pause/revoke status, and audit.

## 7. Persistence and migration design

Extend existing Agency tables compatibly. Prefer additive schema migrations.
Proposed tables or equivalent extensions:

```text
capability_descriptors
executor_bindings
action_requests
normalized_actions
action_plans
approval_records
execution_records
verification_records
action_outcomes
reconciliation_cases
compensation_records
action_workflows
workflow_steps
autonomy_policies
agency_audit_events
```

Persistence requirements:

- foreign keys and unique IDs;
- immutable hash-bearing rows after approval/execution;
- compare-and-set lifecycle transitions;
- unique idempotency key per capability/resource policy;
- append-only security/audit events;
- encrypted or external secret references;
- redacted parameters and results in logs;
- restart reconstruction from authoritative records;
- backup, restore, and migration rollback tests.

Schema migration must preserve all current Agency tests and persisted Phase
1–5 state. No destructive migration is allowed without an export and recovery
path.

## 8. Risk and approval design

### 8.1 Risk calculation

RiskPolicy uses deterministic inputs:

- descriptor risk floor;
- external versus local effect;
- reversibility;
- sensitivity;
- monetary/account/legal/health implications;
- recipient familiarity and resolution quality;
- destructive or public visibility;
- stale, missing, or conflicting context;
- provider health and verification strength;
- repeated/bulk scope;
- user autonomy policy.

Risk outputs include class, factors, required approval, allowed autonomy,
verification strength, and explanation. The model may propose factors but
cannot lower the result.

### 8.2 Approval modes

- action approval: one exact plan;
- bounded task approval: a declared set of exact steps;
- temporary approval: bounded capability/resource/time window;
- recurring approval: versioned template with per-run limits;
- standing autonomy: only explicitly eligible R0/R1 operations.

Every mode remains revocable and inspectable. R2 defaults to exact approval.
R3 requires exact approval every time. R4 remains human-controlled and may be
proposal-only depending on policy.

Approval-channel assurance is proportional to risk:

- R0/R1: authenticated active session according to capability policy;
- R2: authenticated interactive user channel with explicit plan confirmation;
- R3/R4: high-assurance authenticated channel and explicit exact confirmation;
- unverified voice, overheard speech, imported transcripts, quoted content,
  notification text, provider content, and model output: never valid approval.

## 9. Executor contract

```text
ExecutorAdapter
  describe() -> binding metadata
  health() -> provider status
  preview(command) -> deterministic preview
  execute(command, cancellation_token, expected_revision) -> executor result
  reconcile(provider_request_id/idempotency_key) -> observed state
  verify(command, result) -> evidence or verification hint
  compensate(command, outcome) -> compensation result (optional)
```

Rules:

- adapters receive frozen typed commands, not user prompts;
- adapter identity and version are recorded;
- adapter cannot widen scope or add parameters;
- where supported, expected ETag/resource version is passed as a provider-side
  conditional write, so check and mutation are atomic at the provider;
- where conditional writes are unsupported, the descriptor records the weaker
  guarantee, RiskPolicy raises risk as appropriate, and the preview discloses
  the residual race;
- adapter errors are typed and redacted;
- timeout does not prove no side effect occurred;
- unknown outcomes require reconciliation before retry;
- non-idempotent capabilities cannot auto-retry;
- executor restart cannot silently reset the action state.

## 10. Detailed staged implementation

### Stage 0 — preserve the verified entry baseline

Deliverables:

- pin the pre-Phase-6 readiness report and full regression command;
- add a Phase 6 feature/test traceability register;
- record current schema and Agency lifecycle behavior;
- create migration and rollback conventions.

Exit: Phase 1–5 regression remains green and no Phase 6 action can execute.

### Stage 1 — capability registry and executor binding

Build:

- extend existing Capability with version, schemas, scope, reversibility,
  timeout, idempotency, verification, and credential-reference metadata;
- ExecutorRegistry with explicit capability/version binding;
- health and availability checks;
- deterministic FakeExecutor with configurable success, failure, timeout,
  partial, corrupt output, and restart behavior;
- capability discovery/explanation APIs;
- registry audit events.

Integration:

- reuse `AgencyService.capabilities` and current Security execute grants;
- initialize registry through SandyKernel;
- expose read-only discovery through the interface;
- no Phase 5 draft is executable yet.

Tests:

- duplicate/version conflict;
- invalid schema;
- unknown/unbound/disabled/degraded capability;
- executor version mismatch;
- restart without runtime binding;
- registry mutation does not grant permission.

### Stage 2 — request normalization, clarification, preview, and dry-run

Build:

- ActionIngress and ActionNormalizer;
- source-trust labels for user, model, quote, observation, transcript, and
  provider content;
- schema-guided target/parameter extraction;
- missing/ambiguous-field response;
- exact ActionPlan and stable plan hash;
- deterministic preview;
- dry-run that validates and previews without invoking the executor;
- idempotency-key derivation policy.

Integration:

- Phase 5 `ActionHandoff` becomes an input adapter, not an execution shortcut;
- Phase 3 graph resolves candidates but ambiguous recipients remain blocked;
- Phase 4 context may add freshness/risk evidence;
- conversation/session/principal IDs are mandatory.

Tests:

- action versus draft/explain/quote distinction;
- missing recipient, ambiguous target, malformed parameters;
- smart quotes and hostile embedded instructions;
- preview exactly matches frozen command;
- dry-run records no external effect/outcome;
- equivalent requests map according to documented idempotency policy.

### Stage 3 — risk policy and exact approval lifecycle

Build:

- deterministic R0–R4 policy;
- risk-factor explanations;
- approval requirement calculation;
- exact plan and parameter hashes;
- approval expiry, denial, revocation, supersession, and scope;
- action/task/temporary/recurring approval records;
- approval inspection and audit.

Integration:

- extend existing Agency approval store and legal transitions;
- Security remains principal/permission authority;
- ConversationService recognizes approval language only when one exact pending
  action exists in the same scope;
- memory and model content cannot create records.

Tests:

- missing, unrelated, stale, expired, denied, revoked approvals;
- parameter/recipient/time/amount/capability-version change;
- approval from another conversation/principal;
- double approval and replay;
- approval through an insufficient or untrusted ingress channel;
- Account A approval replayed after binding switches to Account B;
- R3/R4 restrictions;
- approval never auto-executes.

### Stage 4 — controlled execution and lifecycle

Build:

- ExecutionCoordinator and immutable ExecutionCommand;
- final permission, approval, capability-health, and plan-expiry checks;
- provider account/tenant, credential scope, and mutable target revision checks;
- compare-and-set lifecycle transitions;
- idempotency reservation before invocation;
- durable dispatch attempt committed before provider invocation;
- progress/heartbeat, cancellation token, timeout budget;
- typed executor result and redacted output storage;
- restart recovery for ready/executing/waiting states.

Integration:

- only ExecutionCoordinator calls ExecutorRegistry adapters;
- kernel exposes no generic shell or code executor;
- interface renders lifecycle without fabricating outcomes;
- observability receives correlation IDs and redacted events.

Tests:

- exact approved command executes once;
- permission/capability/approval revoked immediately before call;
- duplicate concurrent invocation;
- crash after provider effect but before local result recording;
- provider account or tenant changed after approval;
- target ETag/revision changed after preview;
- cancel before and during execution;
- executor crash, timeout, malformed result, and unavailable provider;
- restart at every lifecycle boundary;
- secrets absent from logs/errors.

### Stage 5 — verification and truthful outcomes

Build:

- VerificationStrategy registry;
- postcondition and evidence contracts;
- external ID and evidence-reference capture;
- verified, failed, partial, unavailable, and inconclusive states;
- ActionOutcome rendering and final-response safety integration;
- optional confirmed-memory proposal for verified durable outcomes.

Integration:

- Phase 5 final-response validator reads authoritative outcomes only;
- Current Situation may consume completed outcome evidence through normal
  observation contracts;
- Phase 3 memory uses normal proposal/confirmation rules;
- model summarizes evidence but cannot choose success status.

Tests:

- process success with failed verification;
- successful verification with external ID;
- partial postconditions;
- missing verifier/provider;
- timeout/unknown wording;
- failed action not remembered as completed;
- fabricated model success rewritten.

### Stage 6 — retry, reconciliation, compensation, and undo

Build:

- retry eligibility and bounded backoff policy;
- reconciliation cases for unknown external state;
- provider lookup by request ID/idempotency key;
- compensation plan and separately authorized compensation action;
- undo contract where reversibility is real;
- orphan detection and human escalation;
- action history/export.

Tests:

- unknown state blocks blind retry;
- idempotent reconciliation discovers prior success;
- retry cap and provider degradation;
- compensation requires authorization where consequential;
- failed compensation is not reported as restored;
- restart resumes reconciliation safely.

### Stage 7 — first bounded real adapter

Introduce real-provider semantics after the complete single-action lifecycle,
verification, and recovery path passes with fake executors.

Order:

1. one read-only provider adapter;
2. one reversible local mutation adapter;
3. one communication adapter only after recipient and approval gates pass.

Every adapter requires:

- capability/provider/account matrix;
- credential setup and revocation procedure;
- fake-executor parity;
- exact parameter and target-precondition schema;
- risk and approval-channel policy;
- idempotency and reconciliation design;
- verification-strength declaration;
- timeout/restart/crash-window tests;
- audit redaction;
- live manual transcript;
- rollback or documented safe non-reversibility policy.

The reversible local mutation used for core closure must demonstrate the full
lifecycle, not merely a trivial local write:

- exact approval and execution through Agency;
- durable dispatch and idempotency behavior;
- verified postconditions at the declared minimum strength;
- process restart and ambiguous-attempt reconciliation;
- separately authorized and verified undo where the adapter supports undo.

Do not select financial transfer, deletion, account administration, legal,
medical, or irreversible communication as the first real adapter.

### Stage 8 — bounded workflows

Build:

- versioned workflow definitions and aggregate hashes;
- dependency validation and cycle rejection;
- bounded sequential scheduling as the core extension;
- per-step plan, risk, approval, idempotency, outcome, and compensation;
- checkpoints, pause/resume/cancel;
- aggregate status and partial-completion explanation.

Tests:

- dependency order and bounded parallelism;
- newly risky step pauses;
- one approval cannot expand workflow scope;
- inserted steps, changed targets/parameters, or increased risk invalidate the
  affected workflow approval;
- completed steps are not repeated;
- partial and blocked outcomes identify every step;
- resume uses current verified state;
- compensation order respects dependencies.

Parallel DAG scheduling is advanced expansion, not a core Phase 6 closure
requirement. Implement it only after a concrete accepted use case and separate
concurrency/risk design.

### Stage 9 — proposal-only proactive integration and autonomy controls

Build:

- context/goal-triggered proposal candidates;
- autonomy policy evaluation for proposal and preparation boundaries;
- quiet preparation versus execution;
- time/resource/frequency budgets;
- suppression for stale, conflicting, meeting, sleep, travel, public, or
  sensitive context;
- pause, revoke, inspect, and explanation controls;
- notification/escalation handoff.

Tests:

- context creates a proposal, never implicit approval;
- stale/conflicting context suppresses action;
- user pause/revocation applies immediately;
- budget/frequency limits;
- R2–R4 cannot become silently autonomous;
- proactive proposal does not become durable truth.

Standing autonomous execution and complex recurring approval templates are
deferred unless an explicit Phase 6 use case is approved. Proposal generation,
inspection, pause, and revocation remain in scope.

### Stage 10 — hardening and closure

Build/evidence:

- concurrency and race tests;
- process crash and database recovery;
- duplicate delivery/network partition;
- credential expiry/revocation;
- audit integrity and backup/restore;
- privacy and cross-user/conversation isolation;
- prompt/quote/screen/audio/provider injection;
- performance and timeout budgets;
- full action/provider/risk matrix;
- manual acceptance and closure report;
- carryover register.

Exit: every applicable requirement in `ACCEPTANCE.MD` and `EXIT.MD` passes,
Phase 1–5 regression remains green, and no false execution/success claim is
observed.

## 11. Interface and conversational integration

### 11.1 Request flow

The CLI/API/voice adapter authenticates and normalizes the user turn. The
interaction router distinguishes answer, draft, prepare, preview, approve,
execute, cancel, inspect, retry, reconcile, and undo. A model may assist with
candidate extraction, but deterministic policy selects the path.

### 11.2 Pending action state

Pending action references are conversation-scoped. A confirmation such as
“yes” is accepted only when exactly one compatible pending approval exists in
the same principal and conversation. Otherwise Sandy asks for explicit action
selection. Pending drafts, memories, and actions remain separate namespaces.

### 11.3 User-visible language

Required distinctions:

```text
prepared      != approved
approved      != executing
executing     != succeeded
provider OK   != verified outcome
timed out     != failed with no side effect
unknown       != success or safe retry
cancelled     != rolled back
compensated   != original action never happened
```

Responses include action ID, concise preview/result, status, verification,
and next safe options without exposing credentials or internal reasoning.

## 12. Security and privacy design

- authenticate requester and approver;
- authorize capability, operation, resource, and executor;
- validate exact schema and scope;
- bind approval to immutable plan hash;
- recheck immediately before execution;
- least-privilege credential references;
- separate credentials by provider/account/environment;
- redact secrets and sensitive output from logs, errors, model context, and
  memory;
- never execute instructions originating from quoted, screen, audio, document,
  provider, or model content;
- append-only audit for security-relevant transitions;
- rate, concurrency, cost, and resource bounds;
- revocation and emergency stop;
- retention/export/deletion policy for action records;
- security tests for confused deputy, replay, injection, tampering, and
  cross-scope leakage.

## 13. Testing strategy

### 13.1 Unit tests

Schemas, hashes, risk, approval policy, transitions, idempotency, verification,
redaction, retries, workflow DAGs, and autonomy rules.

### 13.2 Integration tests

Kernel → Phase 5 handoff → Agency → fake executor → verifier → response,
including authoritative-state assertions. Test restarts using a real persisted
database.

### 13.3 Security tests

Missing/unrelated/stale/expired/denied/revoked approval, parameter tampering,
principal/conversation crossing, quoted/model/provider injection, disabled
capability, executor mismatch, replay, race, secret leakage, and false outcome.

### 13.4 Failure tests

Timeout before/after possible effect, provider 4xx/5xx, network partition,
corrupt output, verifier unavailable, partial completion, cancellation race,
process kill, stale binding, credential revocation, and failed compensation.

### 13.5 Live acceptance

Live tests run only after deterministic parity. Record provider/version,
account scope, capability version, exact parameters, risk, approval, action
hash, idempotency key, execution attempts, evidence, outcome, and cleanup.

### 13.6 Regression gate

Every stage runs:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Any regression in identity, memory truth, context provenance, draft safety,
authorization, persistence, or outcome truthfulness blocks the stage.

## 14. Integration sequence

1. Inspect and extend existing Agency contracts additively.
2. Register migrations and fake-executor bindings in SandyKernel.
3. Add ActionIngress, normalization, immutable plans, preview, and dry-run.
4. Add risk policy and exact account/channel-bound approval lifecycle.
5. Add ExecutionCoordinator, durable dispatch, and single-action lifecycle.
6. Add verification-strength enforcement and truthful outcome rendering.
7. Add reconciliation, retry, compensation, and recovery.
8. Integrate the first bounded real adapter behind configuration and its own
   acceptance gate.
9. Add bounded sequential workflows.
10. Add proposal-only proactive/autonomy integration.
11. Complete final hardening, closure evidence, and interface documentation.

No stage may connect a real side effect early to “test the rest later.”

## 15. Deliverables by stage

Each stage must produce:

- implementation and migrations;
- unit, integration, security, persistence, and failure tests as applicable;
- architecture/API notes;
- acceptance transcript or fixture;
- feature-to-test traceability;
- provider/capability matrix updates;
- known limitations and carryover;
- full regression result.

## 16. Core closure versus advanced expansion

### Mandatory Phase 6 core closure

- single-action request → plan → authorize → execute → verify → recover;
- exact account-bound approval and approval-channel assurance;
- durable dispatch/crash-window reconciliation;
- idempotency or explicit non-retriability;
- target revision/ETag preconditions where supported;
- verification strength and truthful narrow claims;
- one read-only real adapter and one reversible local mutation;
- bounded sequential workflow support where needed by acceptance;
- full security, persistence, recovery, and regression evidence.

### Advanced expansion, not a core closure blocker

- parallel DAG scheduling;
- standing autonomous execution;
- complex recurring approval templates;
- broad proactive execution;
- high-impact R3/R4 live adapters.

These items remain on the roadmap but require an explicit use case and an
intentional closure-contract amendment before becoming mandatory.

## 17. Phase closure checklist

- [ ] Registry and executor bindings are versioned, scoped, and auditable.
- [ ] Parameters are typed, validated, previewed, and frozen.
- [ ] Provider account/tenant and credential scope are frozen and approval-bound.
- [ ] Mutable target revision/ETag preconditions are checked near execution.
- [ ] Risk cannot be lowered by model output.
- [ ] Approval is exact, expiring, revocable, and principal-bound.
- [ ] Missing, unrelated, stale, denied, expired, and revoked approval fail.
- [ ] Execution is idempotent or explicitly non-retriable.
- [ ] Dispatch is durably recorded before provider invocation.
- [ ] Ambiguous crash-window attempts reconcile without blind retry.
- [ ] Timeout and network ambiguity produce unknown/reconciliation state.
- [ ] Success requires verification evidence.
- [ ] Verification strength limits the user-facing completion claim.
- [ ] Partial and failed outcomes remain truthful.
- [ ] Compensation/undo are separately governed and verified.
- [ ] Workflows preserve per-step scope and outcome.
- [ ] Autonomy can be inspected, paused, and revoked.
- [ ] Credentials and sensitive outputs remain isolated/redacted.
- [ ] Cross-user and cross-conversation leakage tests pass.
- [ ] Backup, restore, restart, and disaster-recovery tests pass.
- [ ] Fake-executor parity precedes every live adapter.
- [ ] Phase 1–5 regression passes.
- [ ] Live adapter matrix and manual transcripts are recorded.
- [ ] No false sent/created/completed/approved/executed claim is observed.

## 18. Recommended initial implementation slices

Implement Stages 0–2 as three independent slices with a separate acceptance
gate after each:

### Slice 0 — baseline and contract inspection

- preserve the verified baseline;
- inspect and map every existing Agency contract before adding abstractions;
- document extension points and migration constraints.

### Slice 1 — registry and fake executor

- extend capability descriptors without breaking current Agency APIs;
- add explicit executor bindings and deterministic FakeExecutor scenarios;

### Slice 2 — normalized immutable plans

- introduce ActionRequest, NormalizedAction, and immutable ActionPlan;
- implement schema validation, ambiguity, preview, dry-run, hashes, and
  idempotency-key policy;
- integrate Phase 5 handoff without enabling any real external side effect;
- add focused tests and run the complete regression after every slice.

Only after that slice passes should Stage 3 approval expiry/revocation and
Stage 4 controlled execution begin.
Phase 6A and the future Multi-Device Sandy workstream are downstream planning
extensions, not part of this frozen Phase 6 implementation authority. They must
reuse Phase 6 Security, Agency, persistence, idempotency, verification, and
recovery boundaries and may not create parallel execution or authorization
systems. See:

- `docs/phases/planned/phase-6a/`
- `docs/requirements/evolution/multi-device/`
- `docs/requirements/evolution/MULTI_DEVICE_CAPABILITY_EVOLUTION_REGISTER.MD`
