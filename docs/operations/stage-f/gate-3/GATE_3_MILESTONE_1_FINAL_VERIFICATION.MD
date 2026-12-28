# Project Sandy — Gate 3 Milestone 1 Final Verification

## Status

```text
Milestone 1 technical status: PASS
Owner sign-off: APPROVED as part of Gate 3 final owner acceptance on 2026-10-09
Milestones 2–4: NOT_STARTED
```

This is a verification record. It does not authorize Milestone 2, live
database replacement, production deployment, external providers, or Phase 4
native validation.

## 1. BackupLimits audit

| Limit | Definition | Actual enforcement | Milestone 1 status |
| --- | --- | --- | --- |
| 1 GiB maximum artifact | `BACKUP_MAX_ARTIFACT_BYTES` and `BackupLimits.max_artifact_bytes` | Checked after snapshot in `create_backup()` and during `validate_backup()` | PASS |
| 64 KiB maximum manifest | `BACKUP_MAX_MANIFEST_BYTES` and `BackupLimits.max_manifest_bytes` | Checked before manifest write and by `validate_backup()` before JSON parsing | PASS |
| 16 MiB minimum free space | `BACKUP_MIN_FREE_BYTES` and `BackupLimits.min_free_bytes` | Checked with `shutil.disk_usage()` in `_validate_backup_destination()` | PASS |
| 300-second configured duration | `BackupLimits.max_duration_seconds` | Validated as a safe configuration ceiling only; no runtime cancellation/worker deadline yet | PASS as Milestone 1 contract; runtime enforcement NOT_TESTED |

The 1 GiB value is an intentional supported-size ceiling for the current
local-first implementation, with a default initial value of 1 GiB. It is not a
claim that Sandy supports larger databases. Tests may lower limits but cannot
raise the compiled ceiling.

Runtime cancellation, unresolved worker ownership, and active duration
enforcement belong to Milestone 2 and are not claimed here.

References:

- `persistence.py:223-240` — `BackupLimits`.
- `persistence.py:958-978` — destination/free-space checks.
- `persistence.py:1058-1069` — snapshot size enforcement.
- `persistence.py:1198-1205` — artifact/manifest validation limits.

## 2. Manifest validation audit

| Requirement | Enforcement | Deterministic evidence | Status |
| --- | --- | --- | --- |
| Missing manifest | Required for directory artifacts and restore sources | `test_manifest_rejects_malformed_duplicate_oversized_and_missing_checksum`; `test_legacy_bare_database_cannot_bypass_manifest_validation` | PASS |
| Malformed JSON | Safe `ValueError` result | Same manifest contract test | PASS |
| Duplicate critical keys | `object_pairs_hook` rejects duplicates | Same manifest contract test | PASS |
| Oversized manifest before parsing | File size checked before `json.loads()` | Same manifest contract test | PASS |
| Unsupported version | Exact `manifest_version` comparison | `test_backup_rejects_manifest_version_and_checksum_mismatch` | PASS |
| Missing/invalid checksum | Algorithm and checksum fields required | Manifest contract test | PASS |
| Checksum mismatch | SHA-256 compared to database bytes | `test_backup_rejects_manifest_version_and_checksum_mismatch` | PASS |
| Unexpected database filename | Must be `sandy.db` | Manifest validator branch; covered by contract design | PASS |
| Source identity mismatch | Manifest/database identity and expected identity compared | `test_backup_manifest_and_permissions_are_compatible` | PASS |
| Legacy bare-database bypass | Public validation and restore require a manifest for source artifacts | `test_legacy_bare_database_cannot_bypass_manifest_validation` | PASS |

The only internal exception is the pre-manifest validation performed by
`create_backup()` and the copied alternate target validation. Those are
explicit internal stages and are not selectable backup sources.

References:

- `persistence.py:1175-1236` — `validate_backup()`.
- `persistence.py:1070-1113` — manifest creation and post-write validation.
- `persistence.py:1253-1260` — restore source validation before copying.
- `persistence.py:47-58` — duplicate-key parser.

## 3. Authorization and restore safety

### Authorization path

`create_backup()`, `export_state()`, and `restore_backup()` all call
`_authorize_export()` before filesystem or restore work. When a
`SecurityService` is attached, the decision is:

```text
actor principal → SecurityService.authorize(actor, "export", "database")
                 → denied: PersistenceError
                 → allowed: backup/restore may continue
```

`export_state()` delegates to `create_backup()`. No separate backup authority
was introduced.

### Safety results

| Check | Result | Evidence |
| --- | --- | --- |
| Unauthorized backup | Fails closed | `test_backup_and_restore_require_security_authorization` |
| Unauthorized restore | Fails before source work | Same test |
| Live database aliasing | Rejected as backup destination and alternate target | `test_backup_rejects_unsafe_root_and_symlink_destination`; target helper |
| Existing alternate target | Never overwritten | `test_alternate_restore_rejects_symlink_and_existing_target` |
| Symlinked paths | Rejected in path components/files | Same symlink test |
| Source validation before copy | `restore_backup()` validates source before alternate copy | `test_legacy_bare_database_cannot_bypass_manifest_validation` and source path code |
| `replace_live=True` | Not invoked by new audit tests and not modified | Milestone constraint |

References:

- `persistence.py:1253` — authorization before restore validation/copy.
- `persistence.py:958-1001` — approved roots, symlink, alias, and target rules.
- `persistence.py:1549-1558` — Security authorization implementation.

## 4. Requirement-to-test matrix

| Requirement | Status |
| --- | --- |
| BackupLimits artifact ceiling | PASS |
| BackupLimits manifest ceiling | PASS |
| BackupLimits free-space reserve | PASS |
| BackupLimits duration configuration ceiling | PASS |
| Runtime backup timeout/cancellation | NOT_TESTED — Milestone 2 |
| Runtime unresolved-worker ownership | NOT_TESTED — Milestone 2 |
| Manifest missing/malformed/duplicate/oversized handling | PASS |
| Checksum/version/filename validation | PASS |
| Identity compatibility validation | PASS |
| Legacy compatibility bypass prevention | PASS |
| Security authorization boundary | PASS |
| Live database alias protection | PASS |
| Existing-target protection | PASS |
| Symlink/path protection | PASS |
| Source validation before alternate copy | PASS |
| Crash-durable publication | NOT_TESTED — Milestone 2 |
| Restart reconciliation | NOT_TESTED — Milestone 2 |
| Side-effect-free alternate verifier | NOT_TESTED — Milestone 3 |
| Last-good-backup retention | NOT_TESTED — Milestone 4 |

## 5. Test results

Focused persistence suite:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
```

```text
32 passed in 4.42s
```

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

```text
1041 passed, 8 skipped in 115.39s
```

The eight skips are unchanged external/live-provider tests:

- four Phase 4 native-provider acceptance tests requiring
  `SANDY_LIVE_ACCEPTANCE=1`;
- four optional live model-provider tests requiring live-provider settings.

## 6. Files changed by this verification

- `src/sandy/infrastructure/persistence/persistence.py`
  - duplicate manifest-key rejection;
  - mandatory manifest enforcement for source artifacts;
  - explicit internal bare-database validation for copied temporary targets.
- `tests/persistence/test_persistence.py`
  - duplicate/malformed/oversized/missing-checksum coverage;
  - legacy bypass coverage;
  - backup/restore authorization coverage.
- This evidence document.

## 7. Remaining Milestone 2/3 work

- Crash-durable file and directory synchronization.
- Atomic publication and metadata-registration reconciliation.
- Timeout/cancellation and unresolved-worker ownership.
- Symlink replacement race mitigation using stronger handle/inode binding.
- WAL concurrent-transaction acceptance.
- Disk-full and interrupted-publication fault injection.
- Independent side-effect-free alternate verifier.
- Last-good-backup retention protection.
- Recovery validation for state outside SQLite.

## Final determination

Milestone 1: `PASS`.

The implementation is ready for owner review. Milestone 2 must not begin until
separately approved.
