# Gate 3 Milestone 4 — Resource, Failure, and Closure Evidence

## Status

`PASS — technical evidence complete; owner sign-off APPROVED on 2026-10-09`.

This milestone did not begin Gate 4, production deployment, live database
replacement, external provider activation, or Phase 4 native validation.

## Implementation evidence

Changed implementation:

- `src/sandy/infrastructure/persistence/persistence.py`
  - `prune_backups()` retains at least one verified artifact and retires only
    registered local backup artifacts;
  - `recovery_coverage_report()` separates recoverable SQLite state from
    external dependencies;
  - `scan_backup_privacy()` scans bounded metadata and diagnostic surfaces
    without returning matched secret content;
  - retention uses a process-level lock, transactional logical retirement, and
    explicit physical-cleanup failure reporting;
  - restore-copy failure cleanup removes only the newly owned alternate target;
  - existing publication lock bounds same-destination concurrent requests.
- `tests/persistence/test_persistence.py`
  - resource, retention, privacy, recovery, cleanup, and concurrency tests.

## Resource and failure matrix

| Requirement | Evidence | Status |
| --- | --- | --- |
| Artifact-size ceiling | `test_backup_artifact_limit_fails_closed` | PASS |
| Manifest-size ceiling | Manifest contract tests | PASS |
| Disk-space reserve/budget | `test_size_aware_free_space_budget_fails_closed` | PASS |
| Backup cancellation/timeout boundary | `test_backup_progress_cancellation_is_bounded_and_cleans_up` | PASS |
| Same-destination concurrency | `test_concurrent_same_destination_is_bounded_to_one_publication` | PASS |
| Interrupted publication cleanup | Publication crash/reconciliation tests | PASS |
| Interrupted restore copy cleanup | `test_restore_copy_failure_cleans_alternate_target` | PASS |
| Provider/executor activation during verification | Side-effect sentinel tests | PASS |
| Last-good-backup protection | `test_last_good_backup_is_protected_by_retention` | PASS |
| Owned artifact retirement | `test_retention_only_retires_owned_verified_artifacts` | PASS |
| SQLite/non-SQLite recovery inventory | `test_recovery_coverage_separates_sqlite_and_external_state` | PASS |
| Metadata privacy scan | `test_backup_privacy_scan_is_bounded_and_does_not_expose_matches` | PASS |
| Incomplete privacy inputs are fail-closed | `test_backup_privacy_scan_reports_incomplete_inputs` | PASS |
| Physical cleanup failure is explicit | `test_retention_reports_physical_cleanup_failure_without_losing_last_good` | PASS |
| Physical power-loss behavior | No destructive/live test authorized | NOT_TESTED |
| Windows filesystem durability | No Windows host in this run | EXTERNALLY_DEFERRED |

## Retention safety

Retention operates only on `backup_records` rows with validated status,
registered publication state, fresh independent artifact validation, and paths
under the approved local `backups` or `exports` roots. A process-level file
lock serializes the validation/decision/metadata-retirement window. It retains
at least one independently verified selectable artifact, so concurrent Sandy
retention callers cannot each remove the last good artifact. External writers
that bypass Sandy's lock are outside this guarantee and are a documented
filesystem limitation.

Dry-run is the default. Explicit retirement updates existing `backup_records`
rows to `retired` and `validated=0` in one transaction before physical
deletion. If metadata update fails, no physical deletion is attempted. If
physical deletion fails, the operation returns `INCOMPLETE`; the artifact is no
longer selectable, while the retained last-good artifact remains protected.
Successful physical deletion reclaims disk space; logical retirement alone
does not. No authoritative Security, Agency, memory, calendar, or live
database state is deleted.

## Recovery coverage

The recovery report covers SQLite tables for identity/runtime/infrastructure,
Security, Agency, memory/graph, preferences, and Sandy calendar. It explicitly
reports these external dependencies as `EXTERNALLY_DEFERRED`:

- OS permissions and native providers;
- process memory and active provider sessions;
- external provider/account state.

Agency action outcomes and unknown external effects remain persisted records;
the report declares `agency_replay=false` and does not retry or redispatch.

## Privacy evidence

The privacy scan checks manifest metadata, publication metadata, serialized
`backup_records`, infrastructure event details, and supplied failure/diagnostic
reports. Each surface is bounded to 64 KiB and the scan is bounded to 256
surfaces/rows. It returns only surface names, counts, coverage, and safe reason
codes, never matching secret values. Results are `PASS`, `FINDINGS`, or
`INCOMPLETE`; `PASS` means only that the bounded pattern scan found no known
patterns in all supplied surfaces, not that all secrets are absent. Missing,
unreadable, malformed, oversized, or truncated inputs produce `INCOMPLETE`.
SQLite database contents, process memory, and external provider/account state
are explicitly excluded and reported as such. The scan performs no state
mutation. Hostile API-key content is detected in the deterministic test and is
not included in the result.

## Reproducible commands and results

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
60 passed in 13.36s

PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1069 passed, 8 skipped in 131.85s (0:02:11)
```

The eight skips are unchanged external/live tests:

- four Phase 4 live-provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`;
- two optional live model-provider tests requiring `SANDY_LIVE_MODEL_TESTS=1`;
- two optional live model-provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1`, one also requiring `GEMINI_API_KEY`.

`git diff --check` passed.

## Final recommendation

Gate 3 Milestone 4 is technically ready for owner review. Gate 3 official
closure remains separate from technical PASS and requires owner sign-off. Gate
4 and production authorization are not implied.

## Closure audit matrix

| Requirement | Evidence | Technical status | Limitation |
| --- | --- | --- | --- |
| Concurrent retention and last-good protection | `prune_backups()` lock plus retention tests | PASS | External writers bypassing Sandy locks are outside the guarantee |
| Invalid/unavailable artifact handling | Path confinement, symlink rejection, publication and independent validation | PASS | Unverified artifacts are never deletion candidates |
| Metadata update failure safety | Transactional retirement before deletion | PASS | Uses deterministic persistence fault boundaries |
| Physical deletion semantics | Cleanup-failure test and `physical_space_reclaimed` result | PASS | Space is reclaimed only after successful physical deletion |
| Bounded privacy scan | 256 surfaces and 64 KiB per surface | PASS | Pattern scan is not proof of absence of all secrets |
| Missing/malformed/oversized inputs | `test_backup_privacy_scan_reports_incomplete_inputs` | PASS | Database/external surfaces remain explicitly excluded |
| Privacy output non-disclosure | `test_backup_privacy_scan_is_bounded_and_does_not_expose_matches` | PASS | No live power-loss output-path test |
| Recovery/runbook coverage | `GATE_3_RUNBOOK.MD`, `recovery_coverage_report()` | PASS | Windows and physical power-loss evidence deferred |
| Gate 3 official closure | Owner approval record and `../../../phases/accepted-local/phase-6/EXIT.MD` | PASS | Limited to documented local recovery guarantees |
