# Project Sandy — Stage F Gate 4
# Restart and Agency Recovery Plan

**Status:** OFFICIALLY CLOSED — TECHNICAL PASS; OWNER APPROVED 2026-10-09.

The integrated implementation covers Milestones 1–5. This plan remains the
normative design record; implementation evidence is recorded in
`GATE_4_ACCEPTANCE.MD`. Technical PASS is not owner sign-off, production
authorization, live-provider validation, or production authorization. Gate 5
is now planning-only and remains separately unauthorized.

**Prerequisite:** Gate 3 is officially closed within its documented local
`VERIFY_TO_ALTERNATE` recovery scope. Gate 4 owner approval is recorded on
2026-10-09; Gate 5 and production remain separate decisions.

## 1. Objective

Gate 4 will prove that Sandy remains truthful and safe when the process stops
at important lifecycle boundaries. A restart may recover durable facts, but it
must never invent that an action completed, silently replay an external action,
or lose the distinction between failure and an unknown external effect.

At completion Sandy must be able to:

1. Start with a new runtime identity after a clean or interrupted shutdown.
2. Reconcile durable runtime, Agency, calendar, persistence, and provider
   state before accepting new mutations.
3. Preserve committed records and exclude uncommitted records.
4. Detect interruption before dispatch, during dispatch, after a possible
   external effect, and before outcome persistence.
5. Keep uncertain external effects as `UNKNOWN`, never silently `FAILED` or
   `SUCCEEDED`.
6. Prevent duplicate local mutations after restart.
7. Require a new exact plan and approval for retry or compensation.
8. Report missing providers and recovery limitations truthfully.

This gate does not authorize production deployment, live database replacement,
external provider activation, Agency replay, or Phase 4 native validation.

## 2. Scope and exclusions

### In scope

- Fresh-process startup and shutdown reconciliation.
- SQLite WAL and transaction-boundary recovery.
- Interrupted local writes and Sandy calendar idempotency.
- Agency reservation, executor-attempt, and outcome recovery.
- Unknown external-effect preservation and no-replay behavior.
- Provider unavailable/stale/restarted state handling through existing Phase 4
  contracts and deterministic test doubles.
- Sanitized recovery diagnostics, resource limits, and closure evidence.

### Explicitly out of scope

- Automatic replay, retry, or compensation of an external action.
- Live database replacement or destructive restore.
- Cloud/distributed coordination or a new scheduler.
- Unapproved email, messaging, payment, external-calendar, or device actions.
- Live Phase 4 screen, microphone, location, vision, audio, or hardware
  acceptance.
- Recovery of process memory, active provider sessions, OS permissions, or
  external account state.
- A second persistence, authorization, executor, or recovery authority.

## 3. Existing ownership and boundaries

| Concern | Existing owner | Gate 4 use | Forbidden change |
| --- | --- | --- | --- |
| Durable records | `SandyState` / `PersistenceService` | Existing transactions and reads | Second database or shadow journal |
| Runtime identity | `PersistenceService` | Close/reconcile prior runtime and create a new one | Reuse old runtime as current |
| Authorization | `SecurityService` | Re-check exact approval for recovery proposals | Treat recovery metadata as approval |
| Agency lifecycle | `AgencyService` and Phase 6 records | Append recovery outcomes and inspect attempts | Rewrite history or dispatch during recovery |
| External execution | Registered executor adapters | Record truthful attempt state | Generic replay executor |
| Local calendar | Existing calendar service | Event ID/version/idempotency checks | Duplicate a committed event |
| Diagnostics | Gate 2 observability | Sanitized transitions and correlation IDs | Raw private/provider payloads |
| Context/providers | Phase 4 services | Freshness and unavailable-state projection | Treat stale evidence as current |

## 4. Recovery state contract

Runtime states:

```text
STARTING → RECOVERING → READY
                     ↘ DEGRADED
                     ↘ BLOCKED
READY → SHUTTING_DOWN → STOPPED
```

Rules:

- No mutation or Agency dispatch is available before `RECOVERING` completes.
- `DEGRADED` permits only unaffected safe reads; dependent mutations block.
- `BLOCKED` fails closed when persistence, Security, or recovery evidence is
  not trustworthy.
- Every restart creates a new runtime ID and preserves the previous runtime
  as historical data.
- Recovery is idempotent: running it twice creates no duplicate outcome or
  dispatch.

Agency action semantics remain typed:

```text
PROPOSED | APPROVED | RESERVED | EXECUTING | SUCCEEDED | FAILED |
CANCELLED | UNKNOWN | BLOCKED
```

`UNKNOWN` means Sandy cannot establish whether the external effect happened.
It is not permission to retry and must remain visible until an authorized,
evidence-based reconciliation path resolves it.

Every recovery record must retain action ID, immutable plan/version hash,
capability and executor identity, approval and parameter hash, dispatch/attempt
IDs, trusted correlation ID, prior runtime ID, interruption boundary, evidence,
reason code, timestamp, and unknown-effect status. It must not contain raw model
output, secrets, private messages, transcripts, or provider payloads.

## 5. Interruption boundary matrix

| Boundary | Required result | Automatic dispatch? |
| --- | --- | --- |
| Before plan commit | No committed plan, or durable proposal only | No |
| After plan commit | Preserve plan exactly | No |
| After approval before reservation | Approval remains historical | No |
| After reservation before executor | Reconcile reservation; do not invoke | No |
| During executor before known effect | `FAILED` only with trusted pre-effect proof; otherwise `UNKNOWN` | No |
| During executor with possible effect | `UNKNOWN` and duplication-risk warning | No |
| After effect before outcome persistence | Preserve attempt as `UNKNOWN` | No |
| After trusted outcome persistence | Preserve terminal outcome; no duplicate | No |
| During calendar commit | Atomic commit or rollback; one event maximum | No duplicate |
| During backup/publication | Use Gate 3 reconciliation | No Agency replay |
| During alternate verification | Clean/incomplete target; live state unchanged | No |

## 6. Gated implementation milestones

Each milestone is a separate approval gate. Stop and report evidence after
each one.

### Milestone 1 — Contract and startup reconciliation

Inspect existing runtime, action, attempt, reservation, outcome, calendar, and
recovery records. Document their transaction boundaries and implement the
smallest startup reconciliation pass after persistence and Security initialize
but before dispatch becomes available.

Required behavior:

- identify clean versus interrupted previous runtime;
- create a fresh runtime identity;
- find `APPROVED`, `RESERVED`, and `EXECUTING` records without trusted outcome;
- append `UNKNOWN` or `BLOCKED` evidence where outcome is not provable;
- never call an executor, provider, model, or Agency dispatch during recovery;
- emit bounded sanitized recovery events;
- make repeated recovery idempotent.

Acceptance: fresh runtime, truthful interruption detection, pre-dispatch
recovery barrier, no duplicate records, and no side effects.

### Milestone 2 — Interrupted local writes and calendar recovery

Use isolated subprocesses and deterministic fault injection at:

```text
before commit
after commit
during WAL checkpoint/close
during calendar mutation
after calendar mutation before response
```

Verify memory, preferences, conversations, and calendar records from a fresh
process. Use existing event IDs, mutation IDs, and version checks. Prove that
committed records survive, uncommitted records do not appear, and one approved
calendar mutation cannot create duplicates. Clean or explicitly report owned
temporary artifacts.

### Milestone 3 — Agency uncertain-effect recovery

Add deterministic boundaries around reservation, executor start, executor
completion, and outcome persistence. Simulate executor crash before effect,
during effect, after effect, and after outcome creation but before response.

Required behavior:

- immutable attempt history is preserved;
- possible effects become `UNKNOWN`;
- no automatic retry, replay, approval, or compensation occurs;
- user-facing responses distinguish failed, unknown, and verified success;
- any future retry requires a new exact plan and approval;
- fake executor results are labelled simulated, not live evidence.

### Milestone 4 — Provider lifecycle and degraded recovery

Use deterministic provider doubles to test unavailable, stale, revoked, and
restarted states. Apply existing freshness/provenance policies to screen,
audio, location, visual, temporal, and digital observations.

Required behavior:

- stale observations are never presented as current;
- provider failure is typed and sanitized;
- restart does not request OS permissions or activate sensors;
- dependent mutations block when provider state is unknown;
- deferred Phase 4 native capabilities remain `EXTERNALLY_DEFERRED` or
  `BLOCKED`, never falsely `PASS`.

### Milestone 5 — Stress, regression, and closure evidence

Run repeated subprocess restarts and verify bounded workers, tasks, file
descriptors, recovery events, runtime registrations, action outcomes, and
calendar events. Run Security, Agency, persistence, calendar, Phase 1–5, and
Gate 3 regression tests. Reconcile all skips and update `../../../phases/accepted-local/phase-6/EXIT.MD` with separate
technical and owner-sign-off fields.

## 7. Test matrix

### Deterministic contract tests

- legal/illegal runtime and Agency transitions;
- immutable plan and approval binding;
- recovery idempotency;
- `UNKNOWN` preservation and no-replay;
- trusted correlation-ID provenance;
- sanitized event output;
- calendar version/idempotency checks;
- provider freshness and unavailable states;
- worker ownership and bounded cleanup.

### Process-level crash tests

Use a temporary data root only. Terminate a child process at each boundary and
inspect state from a fresh process:

```text
before_plan_commit
after_plan_commit
after_approval_before_reservation
after_reservation_before_executor
during_executor
after_effect_before_outcome
after_outcome_before_response
during_calendar_commit
during_backup_publication
during_alternate_verification
```

Never use the production data directory or `replace_live=True`.

### Security and privacy tests

- forged recovery status cannot grant authorization;
- old approval cannot authorize changed parameters;
- correlation IDs are not principals, tokens, or approvals;
- diagnostics exclude raw model/provider/exception payloads;
- recovery reports exclude private memories, message bodies, secrets, audio,
  and screen contents;
- untrusted transcript or screen content cannot create an action;
- Agency unknown outcomes remain unknown.

### External acceptance boundary

Live external action acceptance is separate and requires capability-specific
approval. Fake executors cannot prove live email, messaging, payment, external
calendar, microphone, screen, location, or physical-device recovery.

## 8. Acceptance matrix

| Requirement | Evidence | Allowed status |
| --- | --- | --- |
| New runtime after restart | Runtime records and subprocess test | PASS/FAIL/BLOCKED/NOT_TESTED |
| Interrupted startup reconciliation | Fresh-process report | PASS/FAIL/BLOCKED/NOT_TESTED |
| Transaction atomicity | WAL and fault-injection tests | PASS/FAIL/NOT_TESTED |
| Calendar no-duplicate recovery | Event/version assertions | PASS/FAIL/NOT_TESTED |
| Pre-dispatch interruption | Agency attempt report | PASS/FAIL/BLOCKED/NOT_TESTED |
| Mid/post-executor interruption | Unknown-effect evidence | PASS/FAIL/BLOCKED/NOT_TESTED |
| Exact approval preservation | Approval hash and parameter tests | PASS/FAIL/NOT_TESTED |
| Recovery idempotency | Repeat-recovery comparison | PASS/FAIL/NOT_TESTED |
| Provider stale/unavailable handling | Provider lifecycle tests | PASS/FAIL/EXTERNALLY_DEFERRED |
| Resource and worker cleanup | Stress evidence | PASS/FAIL/NOT_TESTED |
| Privacy/redaction | Hostile-input scan | PASS/FAIL/NOT_TESTED |
| Gate 3 integration | Backup/alternate evidence | PASS/FAIL/BLOCKED |
| Full regression | Test output and skip reconciliation | PASS/FAIL |
| Owner sign-off | Project owner / 2026-10-09 | APPROVED |

Overall technical status must be one of:

```text
RESTART_AND_AGENCY_RECOVERY_VALIDATED
RESTART_AND_AGENCY_RECOVERY_PARTIALLY_VALIDATED
RESTART_AND_AGENCY_RECOVERY_BLOCKED
```

Technical status, owner sign-off, and production authorization remain separate.
No status authorizes production deployment.

## 9. Reproducible runbook

1. Create an isolated `SANDY_DATA_DIR` and record configuration, schema,
   runtime ID, provider profile, and host.
2. Run Gate 1/2 diagnostics and confirm essential persistence/Security health.
3. Create known durable memory, preference, calendar, and fake-executor Agency
   records.
4. Capture a before-state digest and action ledger.
5. Terminate at one approved fault boundary.
6. Start a fresh process and record recovery before interaction.
7. Verify durable records, action status, unknown effects, and no replay.
8. Repeat recovery to prove idempotency.
9. Run provider-degraded tests without activating real sensors.
10. Run privacy scans, focused tests, full regression, and skip reconciliation.
11. Record technical results and request separate owner review.

## 10. Risks and closure deliverables

| Risk | Required decision |
| --- | --- |
| External effect occurred without persisted outcome | Preserve `UNKNOWN`; require evidence-based reconciliation |
| Retry could duplicate effect | No automatic retry; new exact plan and approval |
| Crash before commit | Report rollback/absence; never guess success |
| Stale provider observation | Apply freshness policy; do not present as current |
| Recovery itself fails | Enter `DEGRADED`/`BLOCKED`; do not dispatch |
| Missing external dependency | `EXTERNALLY_DEFERRED` or `BLOCKED`, never success |

Required deliverables are the contract/reconciliation report, startup/restart
evidence, interrupted-write and subprocess tests, Agency unknown-effect
report, calendar recovery evidence, provider degraded-state evidence, resource
report, privacy scan, runbook, acceptance matrix, and updated `../../../phases/accepted-local/phase-6/EXIT.MD`.

Gate 4 is ready for implementation planning review only. Separate owner
authorization for Milestone 1 is required before any code changes begin.

---

# Revision 1 — Evidence, Ownership, and Readiness Corrections

This revision supersedes any earlier blanket state-transition language in this
document. The five-milestone structure remains unchanged. The repository
inspection below is evidence about the current code; the implementation items
are proposed Gate 4 work and are not yet complete.

## A. Existing-code ownership and transaction inventory

| Current component | Verified location | Current responsibility | Gate 4 treatment |
| --- | --- | --- | --- |
| Runtime startup | `src/sandy/core/kernel/kernel.py:create_kernel()` | Initializes state/persistence/security, calls `begin_runtime()`, then constructs domain services | Preserve, but add an explicit recovery barrier before mutation/dispatch readiness |
| Kernel startup | `src/sandy/core/kernel/kernel.py:SandyKernel.start()` | Initializes domain services, checks integrity, prints diagnostics, records startup memory | Audit ordering; startup memory and diagnostics must occur only after recovery readiness rules permit them |
| Runtime persistence | `src/sandy/infrastructure/persistence/persistence.py:begin_runtime()` / `end_runtime()` | Marks prior active runtime interrupted, inserts a new active runtime, writes recovery events | Reuse; add exclusive active-runtime ownership and transactional stale-runtime decision |
| SQLite transaction authority | `src/sandy/infrastructure/persistence/state.py:SandyState.transaction()` | `BEGIN`/commit/rollback with foreign keys and busy timeout | Reuse for recovery transitions and idempotency |
| Agency schema/store | `src/sandy/agency/phase6.py:Phase6PlanStore.initialize()` | Durable plans, dispatches, attempts, outcomes, unique plan/idempotency keys | Reuse existing keys; do not create a recovery database |
| Dispatch reservation | `Phase6PlanStore.reserve_dispatch()` | Transactionally reserves `idempotency_key` and creates attempt | Treat reservation as pre-effect evidence, not proof of execution |
| Agency restart scan | `Phase6PlanStore.recover_after_restart()` | Currently scans `dispatch_reserved`, `invoking`, `response_received`, `acknowledged` and transitions them | Replace blanket transitions with the evidence matrix below; make idempotent/concurrent-safe |
| Agency execution | `Phase6ActionService.execute_plan()` | Checks plan hash, approval, capability, Security, reserves, invokes executor, records attempt transitions | Add readiness-barrier enforcement at this entry point |
| Local calendar | `src/sandy/cognition/context/calendar.py` | Durable event primary key and optimistic `version` checks | Reuse event identity/version; add mutation idempotency contract where missing |
| Observability | Kernel `OperationalEventSink`/`ProbeCoordinator` and Persistence events | Sanitized health and lifecycle evidence | Recovery events only; never become authorization or action state |
| Provider wiring | `create_kernel()` and Phase 4 adapters | Constructs providers and context services | Providers must initialize only after safe recovery policy permits it; deferred native providers remain deferred |

### Current transaction boundaries

- `begin_runtime()` currently performs several independent writes rather than
  one exclusive startup-ownership transaction.
- `reserve_dispatch()` already uses `SandyState.transaction()` and has a
  unique `idempotency_key` in `phase6_dispatches`.
- Agency attempt transitions and outcome revisions are persisted separately;
  the crash window between executor effect and outcome persistence is therefore
  an intentional `UNKNOWN` boundary.
- Local calendar create/update/delete currently use durable event identity and
  optimistic version checks, but a caller-level mutation idempotency key must
  be reconciled with Agency dispatch identity before Gate 4 closure.
- `Phase6ActionService.initialize()` currently invokes
  `recover_after_restart()` during service initialization. Gate 4 must make
  this part of one explicit startup barrier, not an accidental duplicate pass.

## B. Startup ordering and readiness barrier

The proposed order is:

```text
1. Open SandyState
2. Initialize/migrate PersistenceService
3. Acquire exclusive active-runtime startup lease
4. Run integrity/schema/publication reconciliation
5. Create new runtime record as RECOVERING
6. Reconcile prior runtime and Agency durable records
7. Commit recovery result and readiness decision
8. Initialize Security and verify essential authorization state
9. Initialize domain stores and local calendar
10. Register providers without activating sensitive acquisition
11. Initialize observability and publish sanitized health
12. Set runtime readiness: READY | DEGRADED | BLOCKED
13. Enable ordinary reads and only then approved mutation/dispatch entry points
```

The exact existing initialization order must be reconciled before coding: the
current `create_kernel()` initializes Security and calls `begin_runtime()`
before all domain services exist, while `SandyKernel.start()` initializes many
services again. Gate 4 must avoid duplicate recovery passes and must not perform
recovery before the tables required for that recovery are available.

### Readiness barrier contract

Every mutation/dispatch entry point must check a trusted runtime readiness
object, not a conversational flag:

```text
RECOVERING → deny mutation and dispatch
BLOCKED    → deny affected mutation and dispatch
DEGRADED   → allow only capability-independent safe reads
READY      → allow normal Security/Agency checks
```

The barrier must be enforced at minimum at:

- `Phase6ActionService.execute_plan()`;
- any direct Agency execution facade;
- calendar Agency executor and calendar mutation entry points;
- background/proactive task entry points;
- provider acquisition/session creation;
- backup/export/restore mutation paths where recovery state matters.

Diagnostics, health probes, model responses, and conversation text must never
be treated as bypasses. A read-only diagnostic may run in `RECOVERING`; it may
not initialize sensors, dispatch Agency actions, create approvals, or mutate
calendar/memory state.

## C. Exclusive active-runtime ownership

### Required behavior

Only one Sandy runtime may hold the active lease for a data directory. A stale
runtime is one whose durable status is `active` but whose lease/heartbeat is
expired or whose process identity is no longer valid under the selected local
coordination mechanism. A cleanly stopped runtime is not stale.

Startup must atomically:

1. inspect active runtime ownership;
2. distinguish current live owner, stale owner, and ambiguous owner;
3. refuse with `BLOCKED` when ownership cannot be safely determined;
4. mark a proven stale runtime interrupted;
5. insert the new runtime as `RECOVERING`/active under the same transaction;
6. publish readiness only after recovery commits.

### Missing architecture decision requiring owner approval

The repository has durable runtime rows and `active_runtime_id`, but no
verified cross-process lease/heartbeat mechanism. Gate 4 must not silently
invent one. Before Milestone 1 implementation, the owner must choose one:

- a local OS advisory lock file bound to the Sandy data root;
- a SQLite lease row with bounded heartbeat and owner/process evidence;
- an explicitly single-process deployment policy that blocks a second startup.

The choice must document crash release, stale detection, concurrent startup,
clock handling, and behavior on unsupported filesystems. No option grants
Security or Agency authority.

## D. Evidence-based Agency interruption matrix

Recovery must not map all nonterminal states to `UNKNOWN`. It must use durable
evidence in this order:

| Durable evidence | Decision | Why |
| --- | --- | --- |
| No dispatch/reservation row | No Agency effect; leave proposal/approval history unchanged | Executor was not reachable through Sandy |
| Reservation exists, executor invocation marker absent | `BLOCKED`/pre-dispatch interrupted; no external effect claim | Reservation is not execution |
| Invocation marker exists and trusted executor record proves pre-effect rejection | `FAILED` | Provider attests effect did not occur |
| Invocation marker exists, timeout/provider unavailable, no authoritative effect evidence | `UNKNOWN` | Absence of result cannot prove failure |
| Provider response is durably recorded and independently verified as success | `SUCCEEDED` | Positive evidence exists |
| Provider response is durably recorded as rejection before effect | `FAILED` | Negative pre-effect evidence exists |
| Provider response exists but verification was interrupted | `UNKNOWN` or `RECONCILING`, never success | Acknowledgement is not verification |
| Existing terminal outcome is immutable and trusted | Preserve terminal outcome | Recovery must be idempotent |
| Approval exists but no reservation | Preserve approval; no execution claim | Approval is not dispatch |

Optional identifiers remain optional. Recovery must not invent missing
approval IDs, attempt IDs, executor IDs, provider references, or correlation
IDs. It may create a new trusted recovery-event ID and a new recovery record
that explicitly references a missing field as `null`/`unavailable`.

## E. Recovery idempotency and concurrency

Use existing durable constraints wherever possible:

- `phase6_dispatches.idempotency_key UNIQUE` for one dispatch reservation;
- `phase6_action_plans.plan_hash UNIQUE` for immutable plan identity;
- primary keys for plans, attempts, approvals, outcomes, and events;
- event/transition expected-state checks to prevent stale writers.

The proposed recovery operation must run in a transaction with:

1. a per-database recovery lock or equivalent startup ownership lease;
2. a stable read of candidate rows;
3. compare-and-set transition from the observed state;
4. append-only outcome/recovery evidence;
5. commit before readiness changes.

If the process crashes during reconciliation, the next process repeats the
same compare-and-set operation. Existing terminal records are preserved and
no duplicate recovery revision is appended. Concurrent startup attempts either
one acquire ownership and the other returns `BLOCKED`, or both are serialized;
the plan must not accept last-writer-wins behavior.

## F. Calendar duplicate-prevention contract

For each Agency calendar mutation, retain:

- `event_id` for the target event;
- calendar ID and provider/source;
- operation (`create`, `update`, `delete`);
- expected event version;
- immutable plan hash and dispatch idempotency key;
- mutation/request ID;
- resulting event version and trusted outcome evidence.

Rules:

- Create uses a deterministic mutation/idempotency key and a durable unique
  relation to the Agency dispatch. A crash after commit before response must
  return the existing event/result, never create a second event.
- Update/delete require the expected version. A version conflict is a safe
  failure requiring refreshed state and a new exact plan.
- A committed calendar mutation is not repeated solely because the response
  was lost.
- A changed event, time, reminder, category, or target requires a new plan
  hash and approval when the policy requires approval.
- Calendar transaction and Agency outcome evidence must be reconciled without
  deleting prior history.

The existing `event_id PRIMARY KEY` and version checks are reusable. Gate 4
must identify and add only the missing durable mutation-key constraint or
mapping; it must not create a second calendar store.

## G. FAILED, UNKNOWN, and SUCCEEDED evidence standard

| Status | Minimum evidence |
| --- | --- |
| `SUCCEEDED` | Trusted provider result plus required postcondition/verification evidence |
| `FAILED` | Trusted pre-effect rejection, validated invariant failure, or confirmed non-effect |
| `UNKNOWN` | Invocation may have begun/effect may have occurred, but no trusted terminal evidence |
| `BLOCKED` | Sandy cannot safely evaluate prerequisites or ownership |

Timeout, process crash, provider unavailability, lost response, or missing
evidence alone must never become `FAILED`. They produce `UNKNOWN` when an
invocation may have crossed the effect boundary, otherwise `BLOCKED` or a
pre-dispatch cancellation when non-effect is proven.

## H. Capability-specific degraded behavior

| Failure | Safe unaffected behavior | Blocked behavior |
| --- | --- | --- |
| Calendar provider unavailable | Memory and ordinary conversation reads | Calendar mutation/query requiring it |
| Screen/audio/location unavailable | Non-sensor reads and local reasoning | Capture-dependent claims/actions |
| Optional model unavailable | Deterministic commands and safe persistence checks | Model-dependent drafting/reasoning |
| Agency executor unavailable | Read plans/outcomes and inspect status | New dispatch and retry |
| Persistence/Security unavailable | Bootstrap failure diagnostics only | All durable mutation and Agency operations |
| Recovery ownership ambiguous | Read-only sanitized diagnostics if safe | All mutations, dispatch, and provider activation |

`DEGRADED` is capability-specific. An optional provider failure must not make
unrelated safe reads unavailable, and must not weaken an essential persistence
or Security failure into a warning.

## I. Subprocess evidence versus simulation

Reports must label these separately:

- `SIMULATED_FAULT`: in-process deterministic exception/fault injector;
- `SUBPROCESS_CRASH`: child process terminated at a named boundary and a fresh
  process inspected the state;
- `LIVE_PROVIDER`: real external/provider evidence, only with explicit
  capability approval.

In-process tests prove state-transition handling. They do not prove process
crash recovery, lock release, file descriptor cleanup, or startup ordering.
Gate 4 closure requires subprocess evidence for every mandatory crash boundary.

## J. Concrete resource and stress budgets

Initial repository-test defaults, subject to owner review:

| Resource | Budget | Acceptance threshold |
| --- | --- | --- |
| Startup recovery deadline | 30 seconds | `READY`/`DEGRADED`/`BLOCKED` decision; no indefinite wait |
| Per-record recovery work | 100 ms target, 1 s hard limit | Slow record is bounded and reported |
| Recovery candidate count | 10,000 records | Above limit fails closed with bounded report |
| Concurrent startup attempts | 8 test processes | One owner, others serialize or `BLOCKED` |
| Repeated restarts | 100 cycles | No duplicate recovery records or unbounded files/descriptors |
| Recovery event size | 64 KiB | Oversized payload rejected/sanitized |
| Recovery event rate | 10 events/sec per transition class | First failure and recovery preserved |
| Temporary artifact budget | 2× configured operation size | Exceeding budget blocks operation |
| Worker/task growth | zero unresolved workers after confirmed termination | Late completion cannot mutate state |

These are testable initial budgets, not production claims. Any change must be
documented with owner approval and resource evidence.

## K. Revised milestone acceptance and proposed files

### Milestone 1 — Contract/startup barrier

Acceptance: ownership decision, initialization order, one recovery pass,
readiness barrier, and deterministic concurrent startup results.

Proposed files:

- `src/sandy/infrastructure/persistence/persistence.py` — only if existing
  runtime transaction boundaries need the approved ownership mechanism;
- `src/sandy/core/kernel/kernel.py` — explicit recovery/readiness ordering;
- `src/sandy/agency/phase6.py` — entry-point barrier and evidence-aware scan;
- `tests/integration/test_gate4_startup_recovery.py`;
- `tests/unit/test_gate4_recovery_contracts.py`;
- `GATE_4_MILESTONE_1_EVIDENCE.MD`.

### Milestone 2 — Local interrupted writes/calendar

Acceptance: subprocess commit boundaries, WAL recovery, calendar uniqueness,
version conflicts, and no duplicate event after lost response.

Proposed files:

- `src/sandy/cognition/context/calendar.py` only for approved missing mutation
  identity/constraint;
- `src/sandy/agency/phase6.py` only for existing dispatch-to-calendar binding;
- `tests/persistence/test_gate4_local_recovery.py`;
- `tests/integration/test_gate4_calendar_restart.py`;
- `GATE_4_MILESTONE_2_EVIDENCE.MD`.

### Milestone 3 — Agency unknown-effect recovery

Acceptance: evidence matrix, append-only revisions, no blind retry/replay,
truthful CLI responses, and subprocess executor crash coverage.

Proposed files:

- `src/sandy/agency/phase6.py`;
- `src/sandy/cognition/context/conversation_service.py` only for truthful
  recovery presentation;
- `tests/unit/test_gate4_agency_recovery.py`;
- `tests/integration/test_gate4_agency_subprocess_crashes.py`;
- `GATE_4_MILESTONE_3_EVIDENCE.MD`.

### Milestone 4 — Provider lifecycle/degraded state

Acceptance: capability-specific degraded behavior, stale evidence invalidation,
and fail-closed deferred native providers.

Proposed files:

- existing Phase 4 context/provider contracts only where integration is
  missing;
- `src/sandy/core/kernel/kernel.py` for provider initialization ordering;
- `tests/integration/test_gate4_provider_recovery.py`;
- `GATE_4_MILESTONE_4_EVIDENCE.MD`.

### Milestone 5 — Stress and closure

Acceptance: budgets, 100-cycle restart test, full regression, skip
reconciliation, runbook, acceptance matrix, and separate owner sign-off.

Proposed files:

- `scripts/gate4_restart_acceptance.py`;
- `tests/integration/test_gate4_stress.py`;
- `GATE_4_RUNBOOK.MD`;
- `GATE_4_ACCEPTANCE.MD`;
- `../../../phases/accepted-local/phase-6/EXIT.MD` (technical result and owner fields only).

## L. Unresolved decisions and external dependencies

Before Milestone 1, owner approval is required for the active-runtime
ownership mechanism: advisory lock, SQLite lease, or strict single-process
policy. The decision must include unsupported filesystem behavior.

The following remain external or deferred:

- Windows/native filesystem crash and directory-durability evidence;
- physical power-loss testing;
- real email, messaging, payment, and external-calendar adapters;
- real screen, microphone, location, vision, audio, and physical providers;
- provider-specific reconciliation APIs and account state;
- packaging/signing/OS permission behavior from deferred Phase 4 work.

Technical status vocabulary is exactly:

```text
PASS | FAIL | BLOCKED | NOT_TESTED | EXTERNALLY_DEFERRED
```

Owner sign-off and production authorization are separate fields. This revised
plan does not authorize implementation, Gate 4 closure, or production.

---

# Revision 2 — Final Milestone 1 Readiness Correction

This revision preserves the five-milestone structure and supersedes earlier
blanket recovery-transition wording. It remains planning-only.

## 1. Verified current-code inventory

| Component | Current code reference | Verified behavior | Gate 4 correction |
| --- | --- | --- | --- |
| Persistence foundation | `src/sandy/core/kernel/kernel.py:create_kernel()` | Creates `SandyState`, initializes `PersistenceService`, loads identity | Keep as first durable foundation |
| Security | `create_kernel()` after persistence/identity | Calls `SecurityService.initialize()` before `begin_runtime()` | Validate essential Security before Agency recovery outcomes |
| Runtime | `persistence.py:begin_runtime()` / `end_runtime()` | Detects latest active runtime, writes interrupted state, inserts new runtime | Add exclusive active-runtime ownership and atomic recovery state |
| Kernel startup | `SandyKernel.start()` | Initializes stores, checks integrity, prints diagnostics, writes startup memory | Make one explicit recovery barrier and avoid duplicate recovery passes |
| Agency stores | `AgencyService.initialize()` / `Phase6PlanStore.initialize()` | Creates Phase 6 tables and invokes restart recovery through the Phase 6 service | Run only after required Security validation and runtime ownership |
| Agency recovery | `Phase6PlanStore.recover_after_restart()` | Currently scans nonterminal attempts and transitions them broadly | Replace with durable-evidence matrix and idempotent CAS |
| Dispatch reservation | `Phase6PlanStore.reserve_dispatch()` | Transactionally writes dispatch and attempt; `idempotency_key` is unique | Reuse key; add separate recovery decision key |
| Invocation path | `Phase6ActionService.execute_plan()` | Commits `invoking` transition before `executor.execute(command)` | Preserve and test as invocation-intent invariant |
| Compensation path | `Phase6ActionService.execute_compensation()` | Commits `invoking` transition before `executor.compensate(...)` | Apply the same invariant and readiness barrier |
| Legacy Agency path | `AgencyService.execute_action()` | Persists `executing` action state before `executor.execute(action)` | Protect as separate invocation boundary or route through common contract |
| Calendar | `cognition/context/calendar.py` | `event_id` primary key and optimistic `version` checks | Bind mutation identity to Agency idempotency |
| Observability | Kernel event sink/probe coordinator and Persistence events | Sanitized operational evidence | Must never grant authority or bypass recovery |

Current `create_kernel()` calls `begin_runtime()` before the Agency service is
constructed. Current `Phase6ActionService.initialize()` invokes recovery as
part of Agency initialization. Gate 4 must ensure exactly one coordinated
recovery pass after required tables and Security state are ready.

## 2. Correct executable startup order

```text
SandyState open
  ↓
Persistence schema/migration/publication reconciliation
  ↓
Security schema and essential Security validation
  ↓
Acquire data-root runtime advisory lock
  ↓
Atomically create runtime in RECOVERING state
  ↓
Initialize Agency stores and recovery tables (no dispatch)
  ↓
Initialize non-mutating domain stores
  ↓
Run exactly one runtime/Agency evidence reconciliation pass
  ↓
Initialize diagnostics and health reporting
  ↓
Register providers/executors without acquisition or invocation
  ↓
Commit recovery decision
  ↓
Publish READY, DEGRADED, or BLOCKED
  ↓
Enable mutation and dispatch entry points
```

Security must be initialized and validated before Agency recovery interprets
approval bindings or writes authoritative recovery outcomes. The runtime lock
must be held before a new active runtime is durable. Provider construction may
not request permissions, activate sensors, or perform external work.

The readiness barrier must be checked at `Phase6ActionService.execute_plan()`,
`execute_compensation()`, legacy `AgencyService.execute_action()`, calendar
Agency execution and direct mutation entry points, background/proactive task
entry points, provider acquisition/session creation, and backup/export paths
where runtime ownership matters. Diagnostics may observe `RECOVERING`, but may
not mutate, dispatch, create approvals, or activate providers.

## 3. Executor invocation boundary

For the main Phase 6 path, the current code proves a durable marker sequence:

1. `reserve_dispatch()` uses `SandyState.transaction()` to commit
   `phase6_dispatches` and `phase6_execution_attempts` as `dispatch_reserved`.
2. `transition_attempt(attempt_id, "invoking", expected_state="dispatch_reserved")`
   uses another committed transaction.
3. Only then does `execute_plan()` call `executor.execute(command)`.

Thus, when this contract is preserved, a reservation with no committed
`invoking` marker is pre-invocation and is not proof of failure; it may be
classified `BLOCKED`/pre-dispatch interrupted. If the marker contract cannot
be proven, recovery must conservatively classify the reservation as `UNKNOWN`.

The same audit is required for `execute_compensation()` and for the legacy
`AgencyService.execute_action()` path, whose persisted `executing` state and
execution-start event precede `executor.execute(action)`. No executor path may
be added without a committed invocation-intent marker.

## 4. Runtime ownership decision

The proposed default is a local OS advisory lock tied to the Sandy data root:

- path: `<SANDY_DATA_DIR>/.sandy-runtime.lock`;
- reject symlinked parents and lock paths; enforce data-root ownership;
- acquire before creating a new active runtime and hold until clean shutdown;
- process crash releases the OS lock, while durable runtime evidence marks the
  old owner stale/interrupted on the next start;
- concurrent startups: one owns the lock, others return `BLOCKED` or a clearly
  retryable startup result without writing active-runtime state;
- unsupported filesystems fail closed, with no unprotected fallback;
- a process-local owner nonce is diagnostic identity only, never authorization.

Every mutating commit must carry a runtime ownership generation/compare-and-set
check so a stale worker cannot write outcomes or calendar mutations after a new
runtime owns the data root.

The following requires owner approval before implementation: the supported
filesystem policy for macOS and Windows, and whether unsupported/network or
removable filesystems are always `BLOCKED` or excluded by deployment policy.

## 5. Evidence-based interruption matrix

| Durable evidence | Decision | Rationale |
| --- | --- | --- |
| No dispatch/reservation row | Preserve proposal/approval only | Executor path not reached |
| Reservation, marker absent, marker contract proven | `BLOCKED` pre-dispatch interruption | Reservation is not invocation |
| Reservation, marker contract not proven | `UNKNOWN` | Missing marker cannot prove non-effect |
| Invocation marker plus trusted pre-effect rejection | `FAILED` | Non-effect is proven |
| Invocation marker plus timeout/unavailable/lost response | `UNKNOWN` | Effect boundary may have been crossed |
| Trusted provider result plus required verification | `SUCCEEDED` | Positive terminal evidence |
| Trusted provider rejection before effect | `FAILED` | Negative terminal evidence |
| Response exists but verification interrupted | `UNKNOWN`/`RECONCILING` | Acknowledgement is not completion |
| Existing trusted terminal outcome | Preserve unchanged | Recovery is idempotent |
| Approval without reservation | Preserve approval only | Approval is not dispatch |

Timeout, process death, and provider unavailability do not become `FAILED`
without trusted pre-effect evidence. Recovery must not invent missing approval,
attempt, executor, provider, or correlation IDs; unavailable fields remain
explicitly null/unavailable.

## 6. Recovery idempotency and concurrency

`phase6_dispatches.idempotency_key UNIQUE` prevents duplicate reservations but
does not guarantee unique recovery revisions. Gate 4 must use an explicit
recovery key in the existing authoritative Agency store, for example:

```text
<prior-runtime-id>:<attempt-id>:<observed-state>:<recovery-version>
```

Recovery must acquire startup ownership, read candidates in one stable
transaction, compare-and-set the observed state, and commit one decision
guarded by that recovery key. A crash before commit is retried safely; a crash
after commit returns the existing decision. Concurrent recoverers either
serialize or observe the changed state/key and append nothing. Existing
terminal outcomes remain immutable.

## 7. Calendar duplicate-prevention contract

Each calendar mutation must bind `event_id`, calendar ID, operation, expected
version, mutation/request ID, immutable plan hash, Agency idempotency key, and
resulting event version. Create must use a durable unique mutation identity so
a crash after commit and before response returns the existing event rather than
creating a second one. Update/delete require the expected version; conflicts
fail safely and require refreshed state plus a new exact plan. A lost response
never justifies repeating a committed mutation.

The existing `event_id PRIMARY KEY` and optimistic version checks are reusable.
Only a narrowly scoped additive mutation-key binding is proposed if the audit
shows it is absent; no second calendar store is permitted.

## 8. Milestone 1 acceptance contract

| Test | Expected result |
| --- | --- |
| Clean restart | New runtime; prior runtime clean; no unnecessary recovery decision |
| Interrupted restart | Prior runtime marked interrupted; barrier enters recovery |
| Two concurrent startups | One owner; second blocked or serialized |
| Eight competing subprocesses | Exactly one active owner; no duplicate active rows |
| Crash during `RECOVERING` | Next start repeats without duplicate decisions |
| Repeated recovery | Same durable result; no duplicate recovery revision |
| Reservation without invocation | `BLOCKED` when marker contract is proven |
| Invocation possible, outcome missing | `UNKNOWN`; no retry/replay |
| Trusted terminal outcome | Preserved exactly once |
| No executor/provider/model activation | Sentinel remains untouched |
| Mutation-barrier bypass | Every listed entry point denies while not READY |
| Security unavailable/invalid | `BLOCKED`; no unauthorized recovery outcome |
| Unsupported lock filesystem | `BLOCKED`; no unprotected fallback |

The eight-process test must use real subprocesses. In-process injected faults
are labeled `SIMULATED_FAULT` and cannot substitute for `SUBPROCESS_CRASH`
evidence.

## 9. Concrete initial budgets

| Resource | Initial budget | Acceptance threshold |
| --- | --- | --- |
| Startup recovery | 30 seconds | Bounded READY/DEGRADED/BLOCKED decision |
| Per-record reconciliation | 1 second hard limit | Slow record reported, no hang |
| Candidate records | 10,000 | Above limit fails closed |
| Concurrent startup test | 8 subprocesses | One owner, no duplicate active rows |
| Repeated restart test | 100 cycles | No duplicate decisions or unbounded resources |
| Recovery event payload | 64 KiB | Oversized payload rejected/sanitized |
| Recovery workers | zero unresolved after confirmed stop | Late completion cannot mutate state |

Budgets are test defaults, not production scalability claims. Changes require
evidence and owner review.

## 10. Implemented files and technical result

Implemented files:

- `src/sandy/core/kernel/kernel.py` — startup ordering and readiness barrier;
- `src/sandy/infrastructure/persistence/persistence.py` — runtime advisory
  lock, atomic ownership transition, and stale fencing;
- `src/sandy/agency/phase6.py` — evidence-aware recovery, recovery key, and
  dispatch-entry barrier;
- `src/sandy/agency/actions/agency.py` — legacy execution boundary protection;
- `src/sandy/cognition/context/calendar.py` — only if mutation-key binding is
  proven missing;
- `tests/integration/test_gate4_restart_agency_recovery.py`;
- `scripts/gate4_restart_acceptance.py`;
- `GATE_4_ACCEPTANCE.MD` and `GATE_4_RUNBOOK.MD`.

Technical result: `READY_FOR_OWNER_REVIEW` based on repository evidence.
Owner sign-off, production authorization, live provider activation, live
database replacement, and Gate 5 authorization remain separate decisions and
are not granted by this implementation report.
