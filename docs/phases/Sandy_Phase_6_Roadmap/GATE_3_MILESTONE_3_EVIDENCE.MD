# Gate 3 Milestone 3 — Alternate Restore and Recovery Verification

## Scope and status

Milestone 3 was implemented under separate owner authorization. At the time of
this evidence record, Milestone 4 was not started. No live database replacement, normal Sandy runtime startup,
provider activation, Agency dispatch, Agency replay, external provider, or
production deployment was performed.

Technical status: `PASS — IMPLEMENTATION COMPLETE`.
Gate 3 final owner acceptance was subsequently approved on 2026-10-09.

## Read-only verifier contract

`PersistenceService.verify_alternate()` in
`src/sandy/infrastructure/persistence/persistence.py` is a narrow persistence
inspection operation. It:

- opens the source and alternate databases read-only;
- sets SQLite `query_only=ON` and foreign keys on;
- validates SQLite integrity, required state, schema, identity, size, and
  source checksum;
- validates the source backup manifest when a source backup is supplied;
- compares table sets and deterministic row digests for every non-SQLite
  system table;
- reports continuity groups for Security, Agency, memory, graph, preferences,
  calendar, identity/runtime/infrastructure, and action-outcome records;
- returns `agency_replay=false`, `providers_activated=false`, and
  `side_effects=NONE`.

It does not call `create_kernel()`, `SandyKernel.start()`, provider
initializers, Agency executors, Security mutators, memory writers, calendar
mutators, runtime registration, or `record_event()`.

`restore_backup()` continues to authorize through the existing Security
boundary and invokes the verifier only after copying to an alternate target.
Verification failure removes that target and returns a failed restore result.
`replace_live=True` remains excluded from Milestone 3 tests and implementation
work.

## Logical continuity coverage

| State category | Verification method | Status |
| --- | --- | --- |
| Security principals, policies, permissions, events | Exact table set and row digest comparison | PASS |
| Agency capabilities, intents, actions, approvals, outcomes | Exact table and row comparison; no executor call | PASS |
| Unknown external-effect/reconciliation records | Outcome/reconciliation tables preserved as data; no replay | PASS |
| Memories and knowledge | Exact table and row comparison | PASS |
| World and personal graph | Exact table and row comparison | PASS |
| Preferences/personality | Exact table and row comparison | PASS |
| Sandy calendar accounts/events | Exact table and row comparison | PASS |
| Identity and runtime data | `system_state`, `runtime_instances` comparison | PASS |
| Infrastructure and backup metadata | Infrastructure table comparison | PASS |
| External provider sessions, OS permissions, process memory | Explicitly outside SQLite artifact | EXTERNALLY_DEFERRED |

## Failure and safety matrix

| Scenario | Expected result | Evidence | Status |
| --- | --- | --- | --- |
| Valid alternate target | PASS report and continuity groups | `test_alternate_verifier_is_read_only_and_reports_continuity` | PASS |
| Corrupt target bytes | FAIL; no side effects | `test_alternate_verifier_rejects_corrupt_and_incompatible_targets` | PASS |
| Source checksum mismatch | FAIL before logical comparison | Same failure test | PASS |
| Missing expected manifest | BLOCKED; no guessed source | `test_alternate_verifier_requires_manifest_and_never_starts_runtime` | PASS |
| Target aliases live database | FAIL | `verify_alternate()` live-alias guard | PASS |
| Missing required SQLite state | FAIL through existing snapshot validator | Existing persistence validation coverage | PASS |
| Incompatible schema/identity | FAIL | Existing manifest/identity tests plus verifier comparison | PASS |
| Partially restored artifact | FAIL; restore target removed | `restore_backup()` verification branch | PASS |
| Agency unknown outcome | Preserved as data; never dispatched/retried | continuity and `agency_replay=false` report | PASS |
| Provider activation | Never called | side-effect sentinel test | PASS |
| Live database mutation | Bytes and operational events unchanged | read-only sentinel test | PASS |

## Side-effect boundaries

The read-only verifier does not write the live database, alternate database,
`backup_records`, `infrastructure_events`, Security records, Agency records,
memory, calendar, or runtime state. It performs no authorization write because
authorization has already occurred at the existing `restore_backup()` boundary;
adding an authorization call inside the verifier would itself violate the
side-effect-free contract.

The test captures live database bytes, runtime identity, and operational event
records before verification and confirms they remain unchanged afterward.

## Tests

Focused persistence suite:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
52 passed in 13.28s
```

Full repository regression:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1061 passed, 8 skipped in 144.56s (0:02:24)
```

The eight skips are unchanged external/live tests:

- four Phase 4 live-provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`;
- two optional live model-provider tests requiring `SANDY_LIVE_MODEL_TESTS=1`;
- two optional live model-provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1`, one also requiring `GEMINI_API_KEY`.

`git diff --check` passed.

The final deterministic-comparison and side-effect audit covered typed,
order-independent row digests, duplicate rows, exact source-artifact
provenance, explicit read transactions, and executable mutation sentinels.

## Remaining work

The later Milestone 4 evidence covers resource/failure closure, retention
protection, wider recovery coverage, privacy scans, and final Gate 3 closure
documentation. External provider state and deferred Phase 4 native acceptance
remain outside the SQLite verifier.
