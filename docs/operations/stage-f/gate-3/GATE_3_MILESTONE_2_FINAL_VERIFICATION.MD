# Gate 3 Milestone 2 — Final Verification

## Scope

This is the final technical audit of Milestone 2 only. At the time of this
record, Milestones 3 and 4 remained unstarted. No live database replacement, external provider, Agency
replay, Phase 4 native work, or production deployment was performed.

Overall technical status: `PASS — IMPLEMENTATION COMPLETE`.
Gate 3 final owner acceptance was subsequently approved on 2026-10-09 in the
owner approval record.

## A. Restart reconciliation

Implementation: `PersistenceService.reconcile_backup_publication()` in
`src/sandy/infrastructure/persistence/persistence.py`.

Reconciliation does not trust `.publication.json` alone. For every candidate
under the approved `backups` and `exports` roots it first runs
`validate_backup()`, which independently checks:

- required manifest and supported manifest version;
- database filename and SHA-256 checksum;
- manifest/database size and schema agreement;
- source identity agreement;
- SQLite integrity and required state;
- artifact size and safe path rules.

Results:

| Scenario | Behavior | Status |
| --- | --- | --- |
| Valid published artifact, missing `backup_records` row, state `UNREGISTERED` | Independently validate, insert the existing authoritative row, atomically write `REGISTERED` | PASS |
| Valid artifact after crash immediately after rename, state `PUBLISHING` | Independently validate and register; no promotion based on state alone | PASS |
| Valid artifact with existing row but missing/corrupt publication state | Validate row and artifact, repair state to `REGISTERED` | PASS |
| Invalid/corrupt artifact with missing metadata registration | Remain `invalid_unregistered`; no row and no restore selection | PASS |
| Incomplete staging directory | Remove only known `.sandy-staging-*` residue | PASS |
| Valid artifact with no state and no metadata row | Remains unregistered; no silent promotion | PASS |

Tests:

- `test_registration_failure_leaves_unselectable_published_artifact`
- `test_crash_after_rename_is_revalidated_and_registered`
- `test_crash_after_registration_reconciles_state_file`
- `test_corrupt_publication_state_never_overrides_invalid_artifact`
- `test_restart_reconciles_published_but_unregistered_artifact`

## B. Publication-state crash consistency

Implementation references:

- `_write_publication_state()` writes a temporary sibling file, applies private
  permissions, fsyncs the temporary file, atomically replaces the state file,
  and fsyncs the containing directory.
- `create_backup()` transitions through `PUBLISHING → PUBLISHED → REGISTERED`.
- `restore_backup()` requires both `REGISTERED` state and a validated
  `backup_records` row.

Crash-boundary matrix:

| Boundary | On-disk state after interruption | Restart result | Status |
| --- | --- | --- | --- |
| Before final rename | Staging directory or no final artifact | Staging residue removed | PASS |
| After rename, before `PUBLISHED` | Final artifact with `PUBLISHING` | Manifest/database independently validated, then registered | PASS |
| After `PUBLISHED`, before metadata insert | Final artifact with `PUBLISHED` | Valid artifact registered | PASS |
| After metadata insert, before `REGISTERED` | Valid row plus `PUBLISHED`/missing state | Row/artifact revalidated, state repaired | PASS |
| During state temp-file replace | Old or new state, temporary residue possible | Temporary file is cleaned; artifact is reconciled | PASS |
| Corrupt/truncated state | Untrusted state | Valid artifact + row may repair; invalid artifact cannot promote | PASS |
| Conflicting state and metadata | State never overrides authoritative row and artifact validation | Restore remains blocked until agreement | PASS |

Tests:

- `test_crash_during_state_publication_leaves_staging_for_reconciliation`
- `test_crash_after_rename_is_revalidated_and_registered`
- `test_crash_after_registration_reconciles_state_file`
- `test_corrupt_publication_state_never_overrides_invalid_artifact`
- `test_publication_sync_failure_never_reports_success`

## C. Destination and filesystem safety

The final destination is rejected if it exists before preparation. A publisher
lock is held across the final existence recheck and `os.replace()` so
cooperating Sandy processes cannot overwrite one another. The destination is
rechecked while the lock is held; a destination appearing during preparation
causes a failed backup and is not modified.

Test: `test_destination_appearing_before_atomic_publish_fails_without_overwrite`.

Remaining platform limitation:

- `os.replace()` is atomic on the same filesystem but has overwrite semantics.
- The publisher lock protects cooperating Sandy publishers, not an unrelated
  process that deliberately writes the destination without using Sandy's lock.
- Python’s portable standard library does not provide a universal directory
  `rename-no-replace` primitive on macOS and Windows.
- If the host cannot provide the lock/synchronization capability, Sandy fails
  closed rather than reporting durable success.
- Symlink components, symlink destinations, live database aliases, and unsafe
  roots are rejected before publication.

This limitation is documented and prevents a false claim of universal
no-overwrite atomic publication. It is not silently treated as stronger than
the host supports.

## D. Deadline semantics

`BackupLimits.max_duration_seconds` is a maximum configuration ceiling of 300
seconds.

The current deadline starts before staging and is checked around:

- size-aware disk validation;
- SQLite online backup progress;
- snapshot completion;
- manifest synchronization;
- validation;
- publication and registration boundaries.

SQLite page-copy cancellation is active through the online-backup progress
callback. If the callback raises, both SQLite connections close in `finally`
blocks and the operation returns failure.

The operation is synchronous and has no background worker. Therefore there is
no unresolved worker to claim as terminated after timeout. A timeout is only
reported after the synchronous operation has returned and its connections have
closed; no asynchronous termination is claimed.

The deadline does not interrupt an individual uninterruptible filesystem or
hashing syscall. Such a host-level delay is reported only after control
returns. This is an explicit limitation, not a false termination guarantee.

## Restore-selection invariants

`restore_backup()` may select a directory artifact only when all are true:

1. source path is inside an approved Sandy root and contains no symlink path
   component;
2. manifest, checksum, identity, schema, filename, size, and SQLite integrity
   validation pass;
3. `.publication.json` is valid and says `REGISTERED`;
4. `backup_records` contains the same path with `validated=1` and status
   `backup_validated`;
5. Security authorization permits the export/restore operation;
6. alternate target validation rejects aliases, symlinks, existing targets,
   and the live database.

No publication state by itself grants restore authority.

## Tests

Focused persistence suite:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
46 passed in 12.91s
```

Full regression:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1055 passed, 8 skipped in 145.73s (0:02:25)
```

The eight skips are unchanged external/live tests:

- four Phase 4 live-provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`;
- two optional live model-provider tests requiring `SANDY_LIVE_MODEL_TESTS=1`;
- two optional live model-provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1`, one also requiring `GEMINI_API_KEY`.

`git diff --check` passed.

## Final determination

Milestone 2 technical status: `PASS`.

Milestone 3 and Milestone 4 required separate authorization at the time of
this record. The documented platform limitation around
external non-Sandy writers and host-level uninterruptible syscalls remains a
known limitation, not an unreported acceptance gap.
