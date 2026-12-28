# Project Sandy — Stage F Gate 4 Integrated Acceptance Report

> Historical Gate 4 execution record. Gate 5 planning/authorization statements
> below describe the state at that run. Current Stage F acceptance is recorded
> in [Gate 5 acceptance](../gate-5/GATE_5_ACCEPTANCE.MD).

**Scope:** Restart and Agency recovery, Milestones 1–5  
**Technical result:** `PASS` for repository-achievable local requirements
**Owner sign-off:** `APPROVED — 2026-10-09`
**Production authorization:** `NOT_AUTHORIZED`  
**Gate 5:** `PLANNING ONLY` / `NOT_AUTHORIZED`

This report records implementation evidence only. It does not convert owner
approval into a test result and does not claim live-provider or Windows-native
acceptance.

## 1. Files and ownership

| Area | Implementation evidence | Responsibility preserved |
| --- | --- | --- |
| Runtime ownership | `src/sandy/infrastructure/persistence/persistence.py`: `_acquire_runtime_lock()`, `_release_runtime_lock()`, `begin_runtime()`, `end_runtime()` | `PersistenceService` owns the local runtime lock and durable runtime state. |
| Readiness barrier | `src/sandy/core/kernel/kernel.py`: `create_kernel()`, `SandyKernel.start()`; `src/sandy/agency/actions/agency.py`: `_require_runtime_mutation_ready()`; `src/sandy/cognition/context/calendar.py`: `_require_mutation_ready()` | Existing Security, persistence, Agency, and calendar services remain authorities. |
| Agency recovery | `src/sandy/agency/phase6.py`: `Phase6PlanStore.recover_after_restart()` and `phase6_recovery_decisions` | Recovery appends durable evidence and never replays an external action. |
| Calendar duplicate protection | `src/sandy/cognition/context/calendar.py` and existing local calendar transaction/version paths | Calendar mutation identity and readiness are enforced by the existing local adapter. |
| Stress harness | `scripts/gate4_restart_acceptance.py` | Bounded local restart evidence only; no sensors or external providers. |
| Deterministic acceptance | `tests/integration/test_gate4_restart_agency_recovery.py` and existing persistence/Agency/security tests | Faults are local and deterministic; fake providers are not live evidence. |

## 2. Startup and readiness order

The effective order is:

```text
configuration/data-root validation
        ↓
PersistenceService + SandyState initialization
        ↓
Security state/schema validation
        ↓
local runtime advisory-lock acquisition
        ↓
durable runtime row and RECOVERING state
        ↓
Agency stores and Phase 6 schema initialization
        ↓
interruption/recovery reconciliation (no dispatch/replay)
        ↓
diagnostic/health registration
        ↓
provider/service registration without live sensor activation
        ↓
full integrity checks
        ↓
runtime readiness = READY
        ↓
mutating Agency, calendar, acquisition, and relevant persistence entry points
```

If essential initialization or reconciliation fails, readiness becomes
`BLOCKED`; optional provider failures are capability-specific and may yield
`DEGRADED`. A mutating operation cannot use `RECOVERING`, `DEGRADED`, or
`BLOCKED` as an execution authorization. Runtime ownership is acquired before
the active runtime is created and is held until shutdown.

## 3. Milestone evidence

### Milestone 1 — Startup ownership and recovery barrier: PASS

Implemented and tested:

- local advisory lock at `.sandy-runtime.lock` under the approved data root;
- symlink-component rejection and fail-closed lock acquisition;
- readiness transitions `RECOVERING → READY`, or `BLOCKED` on essential failure;
- Agency and calendar mutation rejection before readiness;
- runtime lock release on clean shutdown and process-crash release by the OS;
- recovery decision uniqueness using a durable recovery key and transactionally
  guarded state transition;
- no provider/model activation as part of recovery.

Evidence:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/integration/test_gate4_restart_agency_recovery.py
# 9 passed
```

The eight-process contention test uses real subprocesses and verifies that a
single held data-root lock prevents all competing owners from starting.

### Milestone 2 — Interrupted local writes and calendar recovery: PASS

Fresh-process tests cover calendar pre-commit interruption and Agency-calendar
commit-before-response interruption. The approved local event identity remains
stable and no duplicate event is created.

The existing SQLite transaction, WAL, local-calendar version, mutation guard,
and Gate 3 publication/alternate-verification guarantees remain in use. The
Gate 4 additions do not perform live replacement and do not change Gate 3
`VERIFY_TO_ALTERNATE` scope. Calendar acceptance fixtures now start and stop
the runtime explicitly, so tests exercise the production readiness lifecycle.

Evidence is included in the persistence, calendar, and full-regression runs.
Commit-before-response duplicate protection remains represented by the local
calendar identity/version tests; no external calendar is activated.

### Milestone 3 — Agency interruption and unknown-effect recovery: PASS

Fresh-process tests cover Phase 6, compensation, legacy Agency, invocation,
executor, effect, and terminal-outcome boundaries. Unknown effects remain
unknown and are not replayed.

`recover_after_restart()` distinguishes:

| Evidence | Durable decision | Automatic action |
| --- | --- | --- |
| Reservation exists, no invocation marker | `BLOCKED_PRE_DISPATCH` | No executor call; requires a new deliberate plan. |
| Invocation may have started, outcome absent | `UNKNOWN_EXTERNAL_EFFECT` | No retry, replay, or compensation. |
| Response/reconciliation evidence exists | `RECONCILIATION_REQUIRED` | Preserve evidence and reconcile through the existing Agency path. |

Recovery decisions are append-only records keyed by attempt and observed state.
Repeated recovery is idempotent and does not rewrite the original attempt or
invent missing approval, executor, attempt, or correlation identifiers.

### Milestone 4 — Provider lifecycle and degraded recovery: PASS (repository scope)

Readiness and recovery changes do not activate live sensors or providers.
Provider failures remain typed and capability-specific; unrelated safe
operations are not blocked merely because a deferred sensor is unavailable.
Stale or missing observations cannot become current evidence. Live macOS,
Windows, microphone, location, vision, and physical-device acceptance remains
outside this repository run and is still deferred under Phase 4.

### Milestone 5 — Stress, regression, and closure evidence: PASS (repository scope)

The 100-cycle harness, complete local subprocess matrix, and full regression
pass. Platform and power-loss limitations remain explicitly outside this run.

The bounded restart harness completed:

```bash
PYTHONPATH=src:. ./.venv/bin/python scripts/gate4_restart_acceptance.py --cycles 100 --crash-check
# {"status":"PASS","cycles":100,"elapsed_seconds":29.751,...}
```

The complete repository regression completed:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
# 1095 passed, 8 skipped in 177.72s
```

The eight skips are explicitly deferred live-provider or optional live-model
tests. They are not treated as PASS.

## 4. Security and boundary evidence

- Security remains the authorization authority; the runtime lock is ownership,
  not permission.
- Readiness is not an approval token and cannot authorize an action by itself.
- Invocation-intent ordering and Phase 6 no-replay rules are preserved.
- Recovery never retries, dispatches, approves, or compensates an unknown
  external effect.
- Calendar mutation is blocked before runtime readiness and remains local-only.
- Diagnostics and provider registration do not activate sensors or external
  actions.
- Gate 3 artifact registration, alternate verification, retention protection,
  and no-live-replacement rules remain unchanged.

## 5. Technical acceptance matrix

| Requirement | Status | Evidence / limitation |
| --- | --- | --- |
| Clean restart | PASS | Persistence restart tests and 100-cycle harness. |
| Interrupted restart detection | PASS | Persistence recovery tests and recovery decision tests. |
| Concurrent startup ownership | PASS | Eight subprocess contention test. |
| Runtime readiness fencing | PASS | Persistence and Agency/calendar readiness guards. |
| Runtime-generation fencing for SandyState-backed mutations | PASS | Shared state write/commit fence plus explicit Phase 6/calendar transaction fences. |
| Recovery idempotency | PASS | Unique recovery-key test and Phase 6 recovery suite. |
| Pre-dispatch interruption | PASS | `BLOCKED_PRE_DISPATCH` semantic decision; no executor call. |
| Possible external effect | PASS | `UNKNOWN_EXTERNAL_EFFECT`; no blind retry/replay. |
| Trusted terminal outcome preservation | PASS | Existing Phase 6 outcome/reconciliation tests. |
| Calendar duplicate prevention | PASS | Local calendar transaction/version acceptance tests. |
| Calendar commit-before-response subprocess proof | PASS | `test_real_subprocess_calendar_commit_then_response_crash`; exact event identity and one-row retry verified. |
| Agency post-invocation-marker subprocess proof | PASS | `test_real_subprocess_agency_after_invocation_marker_crash`; UNKNOWN_EXTERNAL_EFFECT and zero executor entries. |
| Agency in-executor subprocess proof | PASS | `test_real_subprocess_agency_during_fake_executor_crash`; UNKNOWN_EXTERNAL_EFFECT and one fake-executor entry. |
| Agency simulated-effect subprocess proof | PASS | `test_real_subprocess_agency_after_simulated_effect_before_outcome_crash`; effect observed, outcome absent, UNKNOWN preserved. |
| Agency terminal-outcome subprocess proof | PASS | `test_real_subprocess_agency_after_terminal_outcome_before_response_crash`; terminal outcome preserved without replay. |
| Agency plan/approval subprocess proofs | PASS | `test_real_subprocess_agency_after_plan_commit_crash` and `test_real_subprocess_agency_after_approval_before_reservation_crash`. |
| Provider degraded behavior | PASS | Deterministic provider lifecycle tests; live sensors deferred. |
| 100-cycle resource/restart check | PASS | `scripts/gate4_restart_acceptance.py`. |
| Gate 3 non-regression | PASS | Full regression and persistence suite. |
| macOS native provider validation | EXTERNALLY_DEFERRED | Requires host permissions and live hardware. |
| Windows-native validation | EXTERNALLY_DEFERRED | Requires Windows build/host evidence. |
| Physical power-loss behavior | NOT_TESTED | Requires controlled hardware/power environment. |
| Owner sign-off | NOT_TESTED | Must be recorded separately by the owner. |
| Production authorization | NOT_TESTED | Explicitly not authorized. |

## 6. Known limitations and non-claims

This implementation does not prove physical power-loss durability, Windows
filesystem semantics, Windows-native provider behavior, or live OS permission
revocation. The macOS path rejects unsafe symlink aliases, including unverified
data roots; use a verified canonical local root such as `/private/tmp` for
isolated tests. The 100-cycle harness is an in-process lifecycle stress test
with real subprocess lock contention, not a claim of arbitrary crash or power-
loss behavior.

Gate 4 owner approval is recorded separately below. This approval does not
authorize Gate 5, production deployment, live database replacement, external
provider activation, or deferred Phase 4 acceptance.

## 7. Integrated final audit addendum

The final audit added local calendar replay protection. `event_id` is the
durable create-mutation identity; same-payload replay returns the committed
event, while a conflicting payload with the same identity fails closed. The
insert is transactional and update/delete operations retain version checks.

The fresh-process stress command was extended to include an actual owner
process `SIGKILL` and reacquisition check:

```bash
PYTHONPATH=src:. ./.venv/bin/python \
  scripts/gate4_restart_acceptance.py --cycles 100 --crash-check
```

Recorded result: `PASS`; 100 cycles, 29.751 seconds, 102 runtime rows, zero
recovery-decision rows, crash lock release `PASS`, no external actions, and no
providers activated.

The full repository result after the calendar correction is:

```text
1095 passed, 8 skipped in 177.72s
```

The exact subprocess crash-boundary matrix is recorded in
`GATE_4_EVIDENCE.MD`. It distinguishes actual `SIGKILL` evidence from
deterministic fault-injection evidence and leaves exact mid-operation kill
boundaries as distinct from the earlier pre-instrumentation record. The
current executed matrix contains 20 passing fresh-process subprocess tests.

Updated technical status:

```text
Gate 4 technical recommendation: PASS — repository-achievable local crash boundaries verified
Gate 4 technical evidence: PASS for implemented bounded paths only; exact
mandatory local fresh-process interruption tests are PASS within repository scope
Gate 4 owner sign-off: APPROVED — 2026-10-09
Gate 4 official closure: PASS — repository-achievable local scope
Gate 5: PLANNING ONLY / NOT_AUTHORIZED
Production deployment: NOT_AUTHORIZED
```

The current stale-worker protection is process-local readiness plus the
data-root advisory lock. Phase 6 and local calendar transaction paths now also
carry and validate the runtime generation. The shared `SandyState` write/commit
boundary covers legacy Agency and background mutation paths.
