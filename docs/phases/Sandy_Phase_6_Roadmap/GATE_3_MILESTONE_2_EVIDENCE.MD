# Sandy Gate 3 — Milestone 2 Evidence

## Scope and decision

Milestone 2, **Consistent Backup and Atomic Publication**, was implemented
under the explicit owner authorization recorded in
`GATE_3_OWNER_APPROVAL.MD`. At the time of this evidence record, Milestones 3
and 4 were not started. No live
database replacement, external provider activation, native Phase 4 work, or
production deployment was performed.

Technical result: `PASS` for the implemented Milestone 2 scope.

This technical result is separate from owner sign-off. Gate 3 final owner
acceptance was subsequently approved on 2026-10-09; this record does not alter
the deferred live-provider requirements or the later Milestone 3–4 evidence.

## Files changed

- `src/sandy/infrastructure/persistence/persistence.py`
  - staged SQLite backup publication;
  - file and directory synchronization;
  - same-filesystem atomic rename;
  - separate `.publication.json` lifecycle state;
  - startup reconciliation of staging and unregistered artifacts;
  - registration-gated restore selection;
  - size-aware free-space budgeting;
  - bounded SQLite backup progress deadline and cancellation boundary;
  - deterministic test-only fault injection hooks.
- `tests/persistence/test_persistence.py`
  - 9 Milestone 2 deterministic scenarios, in addition to the existing
    Milestone 1 persistence coverage.
- This evidence document.

No schema migration was added. `PersistenceService`, `SandyState`, and the
existing Security authorization path remain the authorities.

## Publication protocol

The local backup flow is now:

```text
Security authorize export
        ↓
validate approved destination and size-aware free space
        ↓
create .sandy-staging-<backup-id> in the destination parent
        ↓
SQLite online backup through a separate SandyState connection
        ↓
integrity/schema/identity/checksum validation
        ↓
write immutable manifest and fsync database, manifest, and staging directory
        ↓
write publication state PUBLISHING
        ↓
fsync parent and atomic os.replace(staging, final)
        ↓
fsync final parent and write publication state PUBLISHED
        ↓
register validated artifact in existing backup_records
        ↓
write publication state REGISTERED
```

The immutable `manifest.json` contains artifact facts and verification
evidence only. Mutable lifecycle state is kept in `.publication.json` and is
not used to rewrite the manifest.

The artifact is selectable for restore only when both conditions hold:

1. `.publication.json` says `REGISTERED`; and
2. the existing `backup_records` row is validated with status
   `backup_validated`.

An artifact published before metadata registration is therefore retained as
explicit `UNREGISTERED` evidence, but cannot be restored or silently treated
as a successful backup.

## Durability and platform limits

On the current POSIX host, database and manifest contents are flushed with
`os.fsync`, the staging directory is flushed before rename, and the parent
directory is flushed around the same-filesystem `os.replace`. This provides
atomic publication and the strongest local durability available through these
APIs; it cannot guarantee behavior after storage-device failure or filesystem
hardware corruption.

On Windows, directory handles may not support the same directory-fsync
operation. The implementation keeps atomic same-volume rename and fails or
degrades only at the host capability boundary; it does not claim POSIX-level
directory durability on Windows. Windows-native durability validation remains
an external platform acceptance item.

The final destination must not already exist. This avoids replacing an
operator-owned directory and removes an overwrite race from the publication
path.

## SQLite consistency and lifecycle

- The source connection is owned and closed by `_sqlite_backup_to`.
- The destination connection is created only for the isolated backup and is
  committed and closed before validation/publication.
- SQLite's online backup API is used with a progress callback, so the source
  database remains usable while WAL readers and concurrent transactions exist.
- The callback enforces `BackupLimits.max_duration_seconds` and can terminate
  the operation at a native progress boundary.
- There is no background backup worker. Consequently there is no unresolved
  worker left behind after a timeout/cancellation; ownership remains on the
  calling operation and both connections are closed in `finally` blocks.
- A callback cancellation or synchronization failure cannot produce a success
  result.

## Restart reconciliation

`PersistenceService.initialize()` scans only the approved local `backups` and
`exports` roots:

- known `.sandy-staging-*` directories are removed as incomplete publication;
- `PUBLISHING` artifacts are changed to `UNREGISTERED` with an explicit
  interruption reason;
- `UNREGISTERED` artifacts remain non-selectable for forensic inspection;
- unrelated files, authoritative Security/Agency records, memory, calendar,
  and live database files are not touched.

This is bounded local reconciliation, not a scheduler or background service.

## Resource and security enforcement

The existing Milestone 1 ceilings remain active:

| Resource | Default/ceiling | Enforcement |
| --- | ---: | --- |
| Database artifact | 1 GiB | post-snapshot and validation |
| Manifest | 64 KiB | before parse and before publication |
| Reserved free space | 16 MiB plus size-aware snapshot budget | destination and staging-parent checks |
| Backup duration | 300 seconds maximum configuration | SQLite progress deadline |

Destination roots, symlink components, live-database aliases, existing
alternate targets, and unsafe source paths continue to fail closed. Fault
injection is only supplied explicitly by tests; production construction leaves
it unset.

## Requirement-to-test matrix

| Requirement | Evidence | Status |
| --- | --- | --- |
| SQLite backup with concurrent WAL transaction | `test_wal_backup_is_consistent_while_transaction_is_open` | PASS |
| Atomic staging and registered publication | `test_backup_publication_is_atomic_and_registered` | PASS |
| Failure before rename removes staging | `test_publication_fault_before_rename_removes_staging` | PASS |
| File/directory synchronization failure fails closed | `test_publication_sync_failure_never_reports_success` | PASS |
| Metadata registration failure produces unregistered artifact | `test_registration_failure_leaves_unselectable_published_artifact` | PASS |
| Unregistered artifact cannot be restored | same registration test | PASS |
| Restart reconciliation of interrupted staging | `test_interrupted_publication_is_reconciled_without_selection` | PASS |
| Restart reconciliation of publishing artifact | `test_restart_reconciles_published_but_unregistered_artifact` | PASS |
| Bounded cancellation at backup progress | `test_backup_progress_cancellation_is_bounded_and_cleans_up` | PASS |
| Size-aware free-space budget | `test_size_aware_free_space_budget_fails_closed` | PASS |
| Existing Security authorization | existing authorization tests plus focused suite | PASS |
| Live database replacement unchanged/not invoked | test scope and implementation review | PASS |
| Actual power-loss crash boundary | no destructive/live test authorized | NOT_TESTED |
| Windows directory durability semantics | no Windows host authorized/available in this run | EXTERNALLY_DEFERRED |
| Independent alternate read-only verification | Milestone 3 | NOT_TESTED |
| Retention protection and recovery coverage outside SQLite | Milestone 4 | NOT_TESTED |

## Test results

Focused persistence suite:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
46 passed in 12.91s
```

Full repository regression:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1055 passed, 8 skipped in 145.73s (0:02:25)
```

The eight skips are unchanged and are not Milestone 2 failures:

- four Phase 4 live-provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`;
- two optional live model-provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1`;
- two optional live model-provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1`, with one also requiring `GEMINI_API_KEY`.

`git diff --check` passed.

The final targeted audit is recorded in
`GATE_3_MILESTONE_2_FINAL_VERIFICATION.MD`. It additionally covers valid
unregistered-artifact repair, invalid-artifact rejection, atomic publication
state replacement, crash-boundary reconciliation, destination race handling,
and end-to-end deadline semantics.

## Remaining work and recommendation

Milestone 2 is technically ready for owner review. Do not begin Milestone 3
without separate approval. The next approved gate would be the independent,
side-effect-free alternate verifier and recovery comparison. Last-good-backup
retention, broader recovery coverage, and closure evidence remain Milestone 4
work. Live Windows durability and deferred Phase 4 native acceptance remain
external dependencies.
