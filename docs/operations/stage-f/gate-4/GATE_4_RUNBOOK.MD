# Gate 4 Restart and Agency Recovery Runbook

This runbook is for isolated technical verification. It does not authorize
production use, live database replacement, external providers, or Gate 5.

## Preconditions

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
export SANDY_DATA_DIR="$(mktemp -d /private/tmp/sandy-gate4-run.XXXXXX)"
```

Use a verified local filesystem. Do not use a network, removable, or symlinked
data root. Keep Phase 4 live acceptance variables unset.

## Focused recovery checks

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/integration/test_gate4_restart_agency_recovery.py \
  tests/persistence/test_persistence.py \
  tests/integration/test_agency_integration.py
```

Expected result: all selected tests pass. The suite must demonstrate readiness
barrier denial, lock contention, recovery idempotency, WAL/backup continuity,
no-replay recovery, and Gate 3 alternate verification.

## Real subprocess crash matrix

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -vv \
  tests/integration/test_gate4_process_crash_boundaries.py
```

Recorded result: `20 passed in 16.90s`. Each test starts a child with an
isolated data root, waits for a transactional boundary marker, sends `SIGKILL`,
and uses a fresh process to inspect durable state. The callbacks are directly
injected by the test worker and cannot be selected by model, user, provider, or
CLI input.

## Restart stress

```bash
PYTHONPATH=src:. ./.venv/bin/python scripts/gate4_restart_acceptance.py \
  --cycles 100 --crash-check
```

Expected result: JSON `status` is `PASS`, `crash_release` is `PASS`, and the
reported runtime/recovery counts are bounded. Any failure requires preserving
the data root for inspection and classifying the result as `FAIL` or `BLOCKED`,
not retrying silently.

The recorded result was:

```text
cycles=100; elapsed_seconds=29.751; runtime_rows=102;
recovery_decision_rows=0; crash_release=PASS;
external_actions=false; providers_activated=false
```

## Full regression and skip reconciliation

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

Current expected skips:

- four Phase 4 live-provider acceptance tests requiring
  `SANDY_LIVE_ACCEPTANCE=1`;
- four optional live-model/provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1` and, for Gemini, credentials.

These remain `EXTERNALLY_DEFERRED`/`NOT_TESTED`, never PASS.

## Manual evidence boundaries

Do not run `replace_live=True`, do not activate live sensors, and do not
replay Agency actions. A possible external effect remains UNKNOWN until the
existing Agency reconciliation process supplies authoritative evidence.

## Crash-boundary evidence rule

The Gate 4 acceptance matrix distinguishes `PASS — simulated boundary` from a
real fresh-process termination. The deterministic publication fault injector
is not a substitute for a process kill. Exact mid-operation kill boundaries
that are not listed as real subprocess tests remain `NOT_TESTED`.

## Sign-off fields

| Decision | Result | Owner | Date | Evidence |
| --- | --- | --- | --- | --- |
| Milestone 1 technical acceptance | PASS | | | `GATE_4_ACCEPTANCE.MD` |
| Milestone 2 technical acceptance | PASS (repository scope) | | | `GATE_4_ACCEPTANCE.MD` |
| Milestone 3 technical acceptance | PASS (repository scope) | | | `GATE_4_ACCEPTANCE.MD` |
| Milestone 4 technical acceptance | PASS (repository scope) | | | `GATE_4_ACCEPTANCE.MD` |
| Milestone 5 technical acceptance | PASS (repository scope) | | | `GATE_4_ACCEPTANCE.MD` |
| Gate 4 owner sign-off | APPROVED — 2026-10-09 | Project owner | | Official closure recorded |
| Production authorization | NOT_AUTHORIZED | | | Explicit exclusion |
