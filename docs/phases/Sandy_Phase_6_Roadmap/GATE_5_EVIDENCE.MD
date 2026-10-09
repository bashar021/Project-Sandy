# Project Sandy — Gate 5 Integrated Evidence

**Technical result:** `PASS` — mandatory operator rehearsal and cleanup verified  
**Owner operational acceptance:** `PENDING`  
**Production authorization:** `NOT_AUTHORIZED`

## 1. Evidence identity

| Field | Value |
| --- | --- |
| Evidence root | `/private/tmp/sandy-gate5-final-rehearsal` |
| Fingerprint | `gate5-8bb970abab7c9dd0dd2899d2` |
| Repository commit | `164b309689d103ece57875b095f86fedd32708a4` |
| Worktree | Dirty; 9 changed files at fingerprint creation |
| Runtime | Python 3.14.7; macOS 26.5.1 arm64 |
| Schema | 6 |
| Configuration | Mock/local acceptance profile; live flags unset |

The fingerprint records the changed-file manifest digest, command argv and exit
codes, evidence digests, data root, runtime identity, and schema version.
It also records the frozen thresholds (1-second passive probe, 100 restart
cycles, 300-second backup ceiling, 64 KiB manifest ceiling, 16 MiB free-space
reserve, 1 GiB artifact ceiling, and 1 MiB evidence payload ceiling). The
post-run consistency check reports `consistent=true` for all immutable release,
runtime, schema, configuration, dependency, and threshold fields.

## 2. Runner result

Command:

```bash
PYTHONPATH=src:. ./.venv/bin/python \
  scripts/gate5_operational_acceptance.py \
  --data-root /private/tmp/sandy-gate5-final-rehearsal
```

Result: `PASS`, exit code `0`. The audit confirmed post-run fingerprint
consistency, shutdown evidence, and fixed threshold capture.

Runner checks passed: read-only doctor, isolated startup/READY, bounded passive
probe, local backup/validation, side-effect-free alternate verification,
post-run doctor, focused Gate 2/Gate 4 tests, and the Gate 4 restart harness.

## 3. Focused and regression evidence

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_gate2_observability.py \
  tests/integration/test_gate4_process_crash_boundaries.py
→ 39 passed in 16.80s

PYTHONPATH=src:. ./.venv/bin/python scripts/gate4_restart_acceptance.py \
  --cycles 100 --crash-check
→ status=PASS; cycles=100; elapsed_seconds=29.624;
  runtime_rows=102; recovery_decision_rows=0; crash_release=PASS;
  open_file_descriptors_after_run=238; external_actions=false;
  providers_activated=false

PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
→ 1099 passed, 8 skipped in 166.33s

git diff --check
→ PASS
```

## 4. Exact skips

- Four Phase 4 live-provider tests skipped because
  `SANDY_LIVE_ACCEPTANCE=1` was not set.
- Four optional live model/provider tests skipped because
  `SANDY_LIVE_MODEL_TESTS=1` was not set; Gemini also requires
  `GEMINI_API_KEY`.

These are not technical PASS results. They remain `EXTERNALLY_DEFERRED` or
`NOT_TESTED` according to the acceptance matrix.

## 5. Artifact digests

The runner recorded these SHA-256 digests in `fingerprint.json`:

```text
evidence/alternate-verification.json  33435a860599727d8b4c11a525f34bc9eaabe5255c1a232febdc5b7ea86c1e9a
evidence/backup-result.json           d222876a944196c4fa586ede7381916f29b71dc1f01d9cc8f6ec9c3e51172a06
evidence/cleanup-report.json          3757871f91cc34c7c3d325989be598aa18b1638e7815359ea40e1b7cfe739931
evidence/doctor-after-run.json        8f1a69c4d6c4d9a26628bc3ed349f6b809cc6e3fae0d5dcfadc250c2307911cf
evidence/doctor-before-init.json      f6dd051633a149095fdc5d394e7cc54318e4a720dbd7feafa92f6fef5ae3c2d4
evidence/focused-tests.txt            1c1b9cbc07b618471321ebd2bb294f7e065af593bf49b3a2dc1420272c666bf2
evidence/health-observation.json      02753a2f9778df16fee43bb94e3b2e5382e30b2a12e54d0fa705d75d49afbb05
evidence/restart-harness.txt          3296a2995e3ee4f1e5d889288fd18266a83616418ce78e0debced7cb1b32d878
evidence/runbook-rehearsal.json       b12bf23b83ca29cd649cb8384797d19eeb64074289f4d12bf2dddd8bb2c94442
evidence/shutdown-health.json         7d885e2e9a7c880e0918eb6f6875866574b7ad97bccfae14b88f843af3861731
evidence/startup-health.json          fb5d263e30a45a4364ba91437b6372fea4d00671f48c86c372522a087bbc5110
```

The evidence root is outside the repository and is not a second persistence
authority.

## 6. Scope limitations

The complete operator runbook was rehearsed end-to-end from the fresh root
shown above. Cleanup retained only the intentional evidence directory, removed
all runner-owned temporary state, and confirmed all tracked child processes
were reaped with no unexpected orphans. The cleanup report is linked from the
fingerprint evidence.

This report does not prove Windows-native behavior, physical power-loss
behavior, live Phase 4 sensor/provider acceptance, external account state, or
production deployment safety. Gate 3 remains local `VERIFY_TO_ALTERNATE`; Gate
4 remains bounded local crash/recovery scope. Owner operational acceptance and
production authorization remain separate decisions.
