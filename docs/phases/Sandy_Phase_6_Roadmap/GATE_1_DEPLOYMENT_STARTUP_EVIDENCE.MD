# Stage F — Gate 1 Deployment and Startup Readiness Evidence

## Status

| Requirement | Technical status | Owner sign-off |
| --- | --- | --- |
| Read-only deployment doctor | PASS | PENDING |
| Runtime/import validation | PASS | PENDING |
| Data-directory validation | PASS | PENDING |
| Model configuration validation | PASS | PENDING |
| Permission-policy validation | PASS | PENDING |
| Existing database integrity/schema validation | PASS | PENDING |
| Missing/corrupt database behavior | PASS | PENDING |
| Startup diagnostics | PASS | PENDING |
| Shutdown diagnostics | PASS | PENDING |
| Security/persistence essential-failure blocking | PASS | PENDING |
| Phase 4 native providers | EXTERNALLY_DEFERRED | PENDING |

Technical statuses use the approved vocabulary: `PASS`, `FAIL`, `BLOCKED`,
`NOT_TESTED`, and `EXTERNALLY_DEFERRED`. Owner sign-off is tracked separately
and is not inferred from passing tests.

## Implemented artifacts

- `src/sandy/operations/doctor.py`
  - Read-only `DoctorReport` and `DoctorCheck` contracts.
  - Runtime/import, directory, model, permission-policy, and database checks.
  - Read-only SQLite integrity and required-schema checks.
  - Explicit `EXTERNALLY_DEFERRED` results for live screen, audio, and location.
- `scripts/sandy_doctor.py`
  - JSON report command.
  - Does not create directories, databases, schemas, runtime rows, providers,
    capabilities, or external actions.
- `src/sandy/core/kernel/kernel.py`
  - Safe startup diagnostics for database, recovery, model, calendar, and
    Agency state.
  - Existing persistence integrity failure remains startup-blocking.
  - Existing Security initialization failure remains startup-blocking.
- `src/sandy/interfaces/cli/cli.py`
  - Explicit clean-shutdown diagnostic after the interactive loop.
- `tests/unit/test_operational_doctor.py`
  - Read-only missing-directory behavior.
  - Existing database validation without initialization.
  - Corrupt database detection.
  - Startup diagnostic safety and component scoping.

## Doctor usage

Run from the repository root:

```bash
PYTHONPATH=src:. ./.venv/bin/python scripts/sandy_doctor.py
```

The command exits `0` only when all required checks pass. It exits non-zero for
`FAIL`, `BLOCKED`, or `NOT_TESTED`. Optional deferred capabilities do not turn a
valid local deployment into a failure; they remain explicitly marked
`EXTERNALLY_DEFERRED`.

To validate an isolated directory without initializing it:

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-gate1-doctor.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/python scripts/sandy_doctor.py
```

This reports the missing database as `NOT_TESTED` and does not create one.
Initialization must happen only through an explicitly authorized Sandy startup
operation after the operator has selected the isolated directory.

## Essential failure behavior

The doctor may report optional monitoring/diagnostic degradation, but Sandy
must still block affected operations when essential authorities fail:

- Persistence integrity or schema failure blocks startup.
- Security initialization failure blocks startup.
- Invalid Agency/persistence state cannot be reported as healthy execution.
- Deferred or unavailable providers fail closed and are not represented as live.

Monitoring degradation does not weaken Security or persistence enforcement.

## Commands and results

Focused validation:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_operational_doctor.py \
  tests/integration/test_local_calendar_cli_acceptance.py \
  tests/unit/test_sandy_local_calendar.py \
  tests/unit/test_phase4_calendar.py \
  tests/unit/test_phase4_temporal.py \
  tests/end_to_end/test_regression.py
```

Result:

```text
13 passed
```

Full repository regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Result:

```text
1013 passed, 8 skipped
```

The skipped tests remain the repository's previously identified live-provider
or external acceptance tests; they are not silently counted as passed.

## Gate 1 decision

`Gate 1 — TECHNICAL VALIDATION: PASS`

`Owner sign-off: PENDING`

Gate 2 has not been implemented or accepted. It is ready for explicit review
after Gate 1 approval, but this document does not authorize beginning it.
