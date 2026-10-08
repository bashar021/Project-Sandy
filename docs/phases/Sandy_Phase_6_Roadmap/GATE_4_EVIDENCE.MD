# Project Sandy — Stage F Gate 4 Evidence

**Gate:** Restart and Agency Recovery  
**Scope:** Integrated Milestones 1–5  
**Technical status:** `READY_FOR_OWNER_REVIEW_WITH_LIMITATIONS`  
**Owner sign-off:** `PENDING`  
**Gate 5:** `NOT_STARTED / NOT_AUTHORIZED`  
**Production deployment:** `NOT_AUTHORIZED`

This document records repository implementation and test evidence. Passing
technical tests does not constitute owner approval, production authorization,
live-provider validation, or authorization for live database replacement.

## 1. Evidence summary

| Milestone | Scope | Technical result | Evidence |
| --- | --- | --- | --- |
| 1 | Startup ownership, readiness barrier, and recovery contracts | `PASS` | Runtime lock, readiness guards, recovery idempotency tests |
| 2 | Interrupted local writes and calendar recovery | `PASS` | SQLite/WAL, local calendar, mutation lifecycle tests |
| 3 | Agency interruption and unknown-effect recovery | `PASS` | Phase 6 recovery and no-replay tests |
| 4 | Capability-specific degraded recovery | `PASS` — repository scope | Deterministic provider lifecycle tests; live providers deferred |
| 5 | Stress, regression, and closure evidence | `PASS` — repository scope | 100-cycle/crash-release harness and full regression |

## 2. Changed implementation files

| File | Evidence-bearing change |
| --- | --- |
| `src/sandy/infrastructure/persistence/persistence.py` | Local advisory runtime lock, readiness state, lock release, and lifecycle fencing. |
| `src/sandy/core/kernel/kernel.py` | Startup ordering and transition from recovery to ready state. |
| `src/sandy/agency/actions/agency.py` | Readiness enforcement at legacy Agency execution. |
| `src/sandy/agency/phase6.py` | Durable interruption decisions, recovery key, CAS-style reconciliation, and no replay. |
| `src/sandy/cognition/context/calendar.py` | Calendar mutation readiness guard. |
| `tests/integration/test_gate4_restart_agency_recovery.py` | Barrier, eight-process ownership, and recovery idempotency tests. |
| `scripts/gate4_restart_acceptance.py` | Bounded 100-cycle restart stress harness. |
| `tests/integration/test_local_calendar_cli_acceptance.py` | Explicit runtime lifecycle for calendar CLI acceptance. |
| `tests/security/test_security.py` | Explicit clean shutdown before same-process restart checks. |
| `tests/persistence/test_persistence.py` | Runtime lifecycle compatibility and interrupted-shutdown coverage. |

## 3. Startup and readiness evidence

The implemented startup sequence is:

```text
configuration and data-root validation
        ↓
PersistenceService / SandyState initialization
        ↓
Security state and schema validation
        ↓
local advisory-lock acquisition
        ↓
durable runtime creation with RECOVERING state
        ↓
Agency stores and Phase 6 schema initialization
        ↓
interruption reconciliation without replay or dispatch
        ↓
diagnostic and health registration
        ↓
provider registration without live sensor activation
        ↓
integrity validation
        ↓
READY
```

Mutating operations are blocked while runtime readiness is `RECOVERING`,
`DEGRADED`, or `BLOCKED`. Essential startup failure produces `BLOCKED` rather
than allowing a partial runtime to mutate state.

The local ownership lock is stored at:

```text
<approved-data-root>/.sandy-runtime.lock
```

Unsafe symlink components, unsupported lock behavior, and an occupied lock
fail closed. The lock is held for the runtime lifetime and released on clean
shutdown or by the operating system after process termination.

## 4. Agency recovery evidence

Recovery decisions preserve uncertainty instead of inventing outcomes:

| Durable evidence | Decision | Behavior |
| --- | --- | --- |
| Reservation exists, no invocation marker | `BLOCKED_PRE_DISPATCH` | No executor call and no external-effect claim. |
| Invocation may have started, outcome absent | `UNKNOWN_EXTERNAL_EFFECT` | No automatic retry, replay, or compensation. |
| Response/reconciliation evidence exists | `RECONCILIATION_REQUIRED` | Preserve evidence and use the existing Agency reconciliation path. |
| Trusted terminal outcome exists | Preserve terminal outcome | No duplicate recovery outcome is appended. |

Recovery records use a durable recovery key and transactionally check the
current attempt state before appending a decision. Repeated startup recovery is
therefore idempotent within the implemented local runtime model.

The implementation does not invent missing approval IDs, executor IDs,
correlation IDs, or external outcomes.

## 5. Calendar and mutation-barrier evidence

The local Sandy calendar remains provider-independent and local-only.

Calendar mutations pass through the existing calendar service and are guarded
by runtime readiness. Acceptance tests exercise the actual lifecycle:

```text
kernel.start()
    ↓
calendar proposal
    ↓
exact approval
    ↓
calendar mutation
    ↓
kernel.shutdown()
```

This prevents an unstarted kernel fixture from bypassing the production
readiness contract. External calendars and notifications are not activated.

### Calendar crash/idempotency result

`event_id` is the durable local create-mutation identity. Local creation now
runs in one SQLite transaction. If the same approved create command is replayed
after a commit-before-response interruption, the existing event is returned
when all immutable create fields match. A reused identity with different
parameters fails closed. The database primary key prevents two committed rows
with the same identity, and update/delete operations retain optimistic version
checks.

Evidence:

- `tests/unit/test_sandy_local_calendar.py::test_local_calendar_create_replay_is_idempotent_and_conflicting_identity_fails`
- `tests/unit/test_sandy_local_calendar.py::test_local_calendar_optimistic_versioning_and_soft_delete`
- `src/sandy/cognition/context/calendar.py::LocalCalendarProvider.create_event()`
- `src/sandy/cognition/context/calendar.py::_same_create_identity()`

This proves local database idempotency for a reused mutation identity. It does
not claim exactly-once behavior for an external provider.

## 6. Tests executed

### Focused Gate 4 and regression compatibility

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/integration/test_gate4_restart_agency_recovery.py \
  tests/integration/test_local_calendar_cli_acceptance.py \
  tests/persistence/test_persistence.py::test_alternate_verifier_is_read_only_and_reports_continuity \
  tests/security/test_security.py::test_principal_status_survives_restart \
  tests/security/test_security.py::test_security_events_survive_restart
```

Result:

```text
16 passed
```

### Restart stress

```bash
PYTHONPATH=src:. ./.venv/bin/python \
  scripts/gate4_restart_acceptance.py --cycles 100
```

Result:

```json
{"status":"PASS","cycles":100}
```

The harness uses isolated local state and does not activate sensors, providers,
external actions, or live database replacement.

### Full repository regression

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

Result:

```text
1075 passed, 8 skipped in 130.75s
```

## 7. Skipped and deferred tests

The eight skipped tests are not counted as passes:

| Group | Count | Status | Reason |
| --- | ---: | --- | --- |
| Phase 4 live-provider acceptance | 4 | `EXTERNALLY_DEFERRED` | Requires `SANDY_LIVE_ACCEPTANCE=1`, host permissions, and real providers. |
| Optional live model/provider tests | 4 | `EXTERNALLY_DEFERRED` | Requires `SANDY_LIVE_MODEL_TESTS=1`; one path also requires Gemini credentials. |

Additional limitations:

- Windows-native build and filesystem durability are not verified on Windows.
- Physical power-loss behavior is `NOT_TESTED`.
- Live microphone, location, screen, vision, and physical-device acceptance is
  unchanged and remains deferred under Phase 4.
- Gate 3 remains limited to local backup, validation, reconciliation,
  retention, and `VERIFY_TO_ALTERNATE`; live replacement is not authorized.

## 8. Gate 3 non-regression

The full regression and persistence tests preserve the following Gate 3
invariants:

- no live database replacement;
- alternate verification remains side-effect-free;
- backup manifests and checksums remain validated;
- incomplete/unregistered artifacts are not silently selectable;
- last-good-backup protection remains intact;
- Agency unknown external effects are not replayed;
- no second persistence or execution authority is introduced.

## 9. Requirement-to-evidence matrix

| Requirement | Status | Evidence |
| --- | --- | --- |
| Correct startup ordering | `PASS` | `create_kernel()`, `SandyKernel.start()`, focused regression |
| Runtime ownership | `PASS` | Advisory lock and eight-process contention test |
| Readiness barrier | `PASS` | Agency, calendar, and Gate 4 barrier test |
| Runtime-generation fencing for SandyState-backed mutations | `PASS` | Shared state write/commit fence plus explicit Phase 6/calendar transaction fences. |
| Durable invocation ordering | `PASS` | Existing Phase 6 execution tests and recovery integration |
| Pre-dispatch recovery | `PASS` | `BLOCKED_PRE_DISPATCH` recovery test |
| Unknown external-effect recovery | `PASS` | Phase 6 recovery/no-replay tests |
| Recovery idempotency | `PASS` | Unique recovery decision test |
| Calendar mutation lifecycle | `PASS` | Local calendar CLI acceptance |
| Provider degraded behavior | `PASS` — repository scope | Deterministic provider tests; live providers deferred |
| Restart resource behavior | `PASS` — bounded scope | 100-cycle harness |
| Gate 3 preservation | `PASS` | Persistence suite and full regression |
| Windows-native validation | `EXTERNALLY_DEFERRED` | Windows host/build evidence unavailable |
| Physical power-loss validation | `NOT_TESTED` | Requires controlled hardware test environment |
| Owner sign-off | `NOT_TESTED` | Separate owner decision required |
| Production authorization | `NOT_TESTED` | Explicitly not authorized |

## 10. Mandatory subprocess crash matrix

This matrix deliberately separates real process termination from deterministic
in-process fault injection. `NOT_TESTED` means no claim is made.

| Boundary | Evidence type | Result | Evidence / limitation |
| --- | --- | --- | --- |
| Before plan commit | Deterministic lifecycle tests | `NOT_TESTED` | No fresh-process kill at this exact boundary. |
| After approval before reservation | Deterministic Agency tests | `NOT_TESTED` | No fresh-process kill at this exact boundary. |
| After reservation before invocation | Deterministic recovery test | `PASS` — simulated boundary | Recovery key/CAS test; not a process-kill result. |
| During executor invocation | Fake executor tests | `NOT_TESTED` | No external executor activated and no kill during invocation. |
| After simulated effect before outcome persistence | Deterministic unknown-effect tests | `PASS` — simulated boundary | UNKNOWN/no-replay behavior; not live external-effect evidence. |
| After outcome commit before response | Existing outcome/idempotency tests | `NOT_TESTED` | No fresh-process kill at response boundary. |
| During calendar commit | Transaction tests | `NOT_TESTED` | No subprocess kill injected inside SQLite commit. |
| After calendar commit before response | Calendar replay test | `PASS` — deterministic replay | Same identity returns the committed event; no subprocess kill. |
| During backup publication | Fault-injection tests | `PASS` — simulated boundary | Gate 3 fault injector covers publication transitions. |
| During alternate verification | Read-only verifier tests | `NOT_TESTED` | No subprocess kill during verifier execution. |
| During startup reconciliation | Recovery idempotency tests | `PASS` — fresh restart path | Repeated startup/recovery path; no kill mid-reconciliation. |
| Runtime owner process crash | Real subprocess `SIGKILL` | `PASS` | Owner was killed and a fresh process reacquired the lock. |

The repository therefore does not overstate crash coverage: simulated
publication and recovery faults are not represented as real process-crash
passes.

### Stale-worker limitation

The current implementation prevents stale mutation for Phase 6 dispatch,
attempt, outcome, reconciliation, and local calendar create/update/delete
commits by checking the owning runtime generation inside the same SQLite
transaction. The shared `SandyState` write/commit boundary covers legacy
Agency, background, memory, security, and application mutation paths.

## 11. Acceptance decision

```text
Gate 4 technical recommendation: READY_FOR_OWNER_REVIEW_WITH_LIMITATIONS
Gate 4 technical evidence: PASS for implemented bounded paths; explicit
NOT_TESTED items remain for exact mid-operation process crashes
Gate 4 owner sign-off: PENDING
Gate 5: NOT_STARTED / NOT_AUTHORIZED
Production deployment: NOT_AUTHORIZED
Live database replacement: NOT_AUTHORIZED
```

The evidence supports review of the implemented local restart and Agency
recovery behavior. It does not close deferred Phase 4 native acceptance,
Windows validation, physical power-loss testing, or production readiness.

## 12. Owner sign-off fields

| Decision | Owner | Date | Result | Notes |
| --- | --- | --- | --- | --- |
| Milestone 1 technical evidence reviewed | | | PENDING | |
| Milestone 2 technical evidence reviewed | | | PENDING | |
| Milestone 3 technical evidence reviewed | | | PENDING | |
| Milestone 4 technical evidence reviewed | | | PENDING | Repository scope only |
| Milestone 5 technical evidence reviewed | | | PENDING | Repository scope only |
| Gate 4 owner sign-off | | | PENDING | Separate explicit approval required |
| Gate 5 authorization | | | NOT_AUTHORIZED | |
| Production deployment authorization | | | NOT_AUTHORIZED | |
