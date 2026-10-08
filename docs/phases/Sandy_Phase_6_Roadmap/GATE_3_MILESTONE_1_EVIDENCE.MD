# Project Sandy — Gate 3 Milestone 1 Evidence
# Contract Reconciliation and Artifact Hardening

## Status

```text
Milestone 1 technical status: PASS
Owner approval: APPROVED separately in the owner authorization message
Milestones 2–4: NOT_STARTED
Live replacement: NOT_EXECUTED
Production deployment: NOT_EXECUTED
```

Owner approval is authorization, not test evidence. This document records
technical results separately from that approval.

## 1. Files changed

- `src/sandy/infrastructure/persistence/persistence.py`
  - Added versioned manifest and bounded `BackupLimits` contract.
  - Added approved-root, symlink, alias, target, and permission checks.
  - Added database snapshot, manifest, checksum, schema, and identity
    compatibility validation.
  - Preserved the existing live-replacement branch without extending or
    invoking it for Milestone 1.
- `tests/persistence/test_persistence.py`
  - Added manifest contract, checksum/version mismatch, identity mismatch,
    unsafe destination, symlink, target, permission, and size-limit tests.
- `docs/phases/Sandy_Phase_6_Roadmap/GATE_3_BACKUP_RESTORE_PLAN.MD`
  - Contains the revised implementation plan, authority boundaries, recovery
    inventory, and Milestone 1 contract.

No native provider, scheduler, second persistence authority, or Agency system
was added.

## 2. Existing functions reused

| Function | Reuse |
| --- | --- |
| `SandyState._connect()` | Existing SQLite/WAL/foreign-key/busy-timeout connection. |
| `PersistenceService._sqlite_backup_to()` | Existing SQLite online snapshot primitive. |
| `PersistenceService.create_backup()` | Existing authorized backup orchestration, hardened in place. |
| `PersistenceService.validate_backup()` | Existing read-only validation, extended with manifest/checksum/identity checks. |
| `PersistenceService.restore_backup()` | Existing restore entry point; alternate target safety hardened. |
| `PersistenceService.record_event()` | Existing infrastructure evidence path. |
| `SecurityService` authorization | Existing export authorization remains required. |

## 3. Implemented artifact contract

The manifest now contains immutable artifact and verification facts:

- `manifest_version: 1`;
- artifact ID;
- creation and verification timestamps;
- source identity and node IDs;
- schema and software versions;
- database filename and byte size;
- SHA-256 checksum algorithm and digest;
- verification status;
- included/excluded state categories.

Mutable publication lifecycle state is not written to the manifest. The
existing `backup_records` row remains the authoritative registration path.
Crash-durable publication/reconciliation and independent read-only restore
verification remain Milestone 2/3 work and were not implemented here.

## 4. Resource limits

`BackupLimits` provides safe ceilings:

| Limit | Default |
| --- | ---: |
| Maximum artifact size | 1 GiB |
| Maximum manifest size | 64 KiB |
| Minimum free destination space | 16 MiB |
| Maximum configured duration | 300 seconds |

Tests may lower limits for isolated deterministic checks, but cannot raise the
compiled safety ceilings. No scheduler or worker pool was introduced.

## 5. Filesystem and security protections

Implemented:

- Backup destinations restricted to Sandy `data/backups` or `data/exports`.
- Alternate restore targets restricted to the Sandy data directory.
- Live database cannot be used as an alternate target.
- Existing target files are not overwritten by alternate restore.
- Symlinked path components and symlinked database/manifest files are rejected.
- Backup directories receive mode `0700`; database and manifest files receive
  mode `0600` where supported.
- Artifact size and manifest size are bounded.
- Manifest checksum, size, schema, filename, verification status, and identity
  are cross-validated.
- Existing Security authorization remains the gate for backup/export/restore.

Not implemented in Milestone 1:

- Crash-durable directory `fsync` and atomic publication protocol.
- TOCTOU-resistant handle-based publication.
- Restart reconciliation of incomplete publication.
- Last-good-artifact retention cleanup.

## 6. Recovery coverage inventory

| State | SQLite backup | Milestone 1 treatment | External dependency |
| --- | --- | --- | --- |
| Domain tables | Included | Artifact validation only | None |
| Identity/security records | Included | Identity compatibility check; no authority grant | None |
| Agency plans/outcomes | Included | Preserved as data; no replay | Existing Agency reconciliation later |
| Memory/graph/preferences/calendar | Included | Included; logical restore verification later | None |
| Runtime/recovery metadata | Included | Preserved as provenance | Fresh runtime after restart |
| Infrastructure events | Included | Preserved; not deleted | None |
| Gate 2 in-memory diagnostics | Excluded | Recreated after restart | None |
| Active provider sessions | Excluded | Not represented as current state | Phase 4 providers deferred |
| Workers/file descriptors/locks | Excluded | Must be reconciled in later milestones | Process recovery |
| Temporary artifacts | Excluded | No publication reconciliation yet | Milestone 2 |
| External Agency effects | Excluded | Never replayed | Agency reconciliation |

## 7. Focused test result

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
```

Result:

```text
29 passed
```

Coverage includes:

- manifest version and immutable-field contract;
- checksum mismatch;
- schema and source-identity mismatch;
- unsafe backup roots;
- symlinked backup destinations;
- symlinked and existing alternate restore targets;
- restrictive permissions;
- bounded artifact-size failure;
- existing authorization boundary;
- existing backup/restore continuity and corruption tests.

## 8. Full regression and skipped tests

Final required command:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

Final result:

```text
1038 passed, 8 skipped in 115.37s
```

The known skip categories are:

- four Phase 4 live native-provider acceptance tests requiring
  `SANDY_LIVE_ACCEPTANCE=1`;
- four optional live model-provider tests requiring live-provider settings.

These remain outside Milestone 1 and are not counted as passed.

## 9. Milestone 1 acceptance matrix

| Requirement | Technical status | Evidence |
| --- | --- | --- |
| Existing persistence authority reused | PASS | Persistence implementation and 29 tests |
| Versioned immutable manifest | PASS | Manifest contract test |
| Manifest/checksum compatibility | PASS | Mismatch tests |
| Source identity compatibility | PASS | Identity mismatch test |
| Approved destination roots | PASS | Unsafe-root test |
| Symlink/alias baseline protection | PASS | Symlink tests |
| Restrictive permissions | PASS | Mode assertions |
| Artifact-size/manifest-size limits | PASS | Size-limit test and `BackupLimits` |
| Separate read-only verifier contract | PASS as design | Plan only; implementation is Milestone 3 |
| Recovery inventory | PASS as documentation | Plan/evidence table |
| Live replacement unchanged and unexecuted | PASS | Existing code preserved; no new execution |
| Crash-durable publication | NOT_TESTED | Milestone 2 |
| Restart reconciliation | NOT_TESTED | Milestone 2 |
| Last-good-backup retention | NOT_TESTED | Milestone 4 |

## 10. Remaining limitations and risks

- Publication is not yet crash-durable; a process crash can leave an artifact
  and registration state requiring future reconciliation.
- `SandyKernel` remains unsuitable for alternate verification until the
  Milestone 3 side-effect-free verifier is implemented.
- Backup encryption and authenticity signing are deferred.
- External/removable/cloud destinations are deferred.
- Live database replacement was not changed or tested for this milestone.
- Gate 2 technical PASS and owner approval do not imply production readiness.

## 11. Recommendation

Milestone 1 is technically ready for owner review after the final full
regression result is recorded. Milestone 2 must not begin without separate
owner approval.
