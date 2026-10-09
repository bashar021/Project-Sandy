# Sandy Gate 3 Backup and Restore Runbook

This runbook is local-first and safe by default. It uses isolated temporary
roots, verifies to an alternate database, and never authorizes live database
replacement.

## Preconditions

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-gate3-runbook.XXXXXX)"
```

Use the existing Sandy Security principal required by the test fixture. Do not
use a production data directory. Do not set `replace_live=True`.

## Focused evidence

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
```

This suite covers WAL consistency, concurrent publication, resource limits,
manifest/checksum validation, alternate verification, Agency no-replay,
retention protection, privacy scanning, and restart/fault cleanup.

## Full regression

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

Record every skip. Live Phase 4 providers and optional live model providers
remain external acceptance gates and must not be relabeled as repository PASS.

## Safe backup and alternate verification flow

1. Request an authorized backup through `PersistenceService.create_backup()`.
2. Confirm the destination is under the isolated `backups` or `exports` root.
3. Confirm the result is `backup_validated` and publication state is
   `REGISTERED`.
4. Call `restore_backup(..., replace_live=False, target_database=<new path>)`.
5. Confirm `verify_alternate()` reports `PASS`, `side_effects=NONE`,
   `agency_replay=false`, and `providers_activated=false`.
6. Confirm the live database bytes and operational event state remain unchanged.

## Retention flow

Preview first:

```python
report = persistence.prune_backups(keep_last=1, dry_run=True)
```

The last independently validated and registered artifact must remain in
`retained`. Explicit retirement is only for older owned verified artifacts:

```python
report = persistence.prune_backups(keep_last=1, dry_run=False)
```

Retirement is serialized by Sandy's retention lock. It marks the existing
`backup_records` rows `retired` and `validated=0` in one transaction before
physical cleanup; it does not delete Security, Agency, memory, calendar, or
live database state. Successful physical cleanup reclaims disk space. A
cleanup failure returns `INCOMPLETE` and is not reported as a fully successful
retention operation. If no verified artifact remains to protect, the operation
fails closed by requiring `keep_last >= 1`.

## Recovery coverage and privacy flow

```python
coverage = persistence.recovery_coverage_report()
privacy = persistence.scan_backup_privacy(backup_path=backup_path)
```

The coverage report distinguishes SQLite records from OS permissions,
provider/account state, process memory, and active sessions, which remain
`EXTERNALLY_DEFERRED`. The privacy report checks manifests, publication state,
backup metadata, infrastructure event details, and supplied diagnostic reports
with bounded input sizes. It returns `PASS`, `FINDINGS`, or `INCOMPLETE`, never
secret values; a `PASS` is not proof that all secrets are absent.

## Fault and restart evidence

Use `BackupFaultInjector` only with isolated test roots. Required boundaries:

- `backup_progress` — bounded SQLite cancellation;
- `before_publication` / `after_publication` — atomic publication boundary;
- `before_publication_state_replace` / `after_publication_state_replace` —
  publication-state crash boundary;
- `before_registration` / `after_registration` — metadata registration gap;
- `before_restore_copy` / `after_restore_copy` — alternate-target cleanup.

After an interrupted operation, create a fresh `PersistenceService` against the
same isolated root and run startup reconciliation. Never manually promote an
artifact based only on `.publication.json`; the manifest, checksum, identity,
schema, and SQLite integrity must independently validate first.

## Forbidden operations in Gate 3

- `replace_live=True`;
- provider or sensor activation;
- cloud/remote destinations;
- automatic Agency replay or retry;
- production deployment;
- treating external dependencies as technical PASS.
