# Project Sandy — Gate 5 Operational Acceptance Runbook

**Scope:** isolated local technical acceptance only  
**Technical result:** `PASS` — fresh-root operator rehearsal executed and cleanup verified  
**Owner operational acceptance:** `PENDING`  
**Production authorization:** `NOT_AUTHORIZED`

## Preconditions

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
export SANDY_DATA_DIR="$(mktemp -d /private/tmp/sandy-gate5-run.XXXXXX)"
unset SANDY_LIVE_ACCEPTANCE SANDY_LIVE_MODEL_TESTS SANDY_GATE4_TEST_HOOKS
```

Use a verified local filesystem. Do not use a network, removable, or symlinked
root. Do not use the active development database.

## Integrated runner

```bash
PYTHONPATH=src:. ./.venv/bin/python \
  scripts/gate5_operational_acceptance.py \
  --data-root "$SANDY_DATA_DIR"
```

The runner records `fingerprint.json`, `acceptance-result.json`, and sanitized
evidence under the isolated root. It uses the existing doctor, kernel,
observability, backup, alternate verifier, Gate 4 crash suite, and restart
harness. It does not activate providers or dispatch external actions.

## Independent verification commands

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/integration/test_gate5_operational_acceptance.py \
  tests/unit/test_gate2_observability.py \
  tests/integration/test_gate4_process_crash_boundaries.py

PYTHONPATH=src:. ./.venv/bin/python scripts/gate4_restart_acceptance.py \
  --cycles 100 --crash-check

PYTHONPATH=src:. ./.venv/bin/pytest -q -rs

git diff --check
```

## Operator interpretation

- `PASS` means the named local test/command produced the linked evidence.
- `BLOCKED` means a dependent check could not safely run.
- `NOT_TESTED` means no evidence was produced.
- `EXTERNALLY_DEFERRED` means the requirement needs an unavailable host,
  device, permission, provider, or external account.
- A passing run does not authorize production or owner acceptance.

## Prohibited operations

Do not run live Phase 4 sensor acceptance, activate external providers, replay
Agency actions, call `replace_live=True`, replace the active database, or
interpret a fake executor result as a real external effect.
