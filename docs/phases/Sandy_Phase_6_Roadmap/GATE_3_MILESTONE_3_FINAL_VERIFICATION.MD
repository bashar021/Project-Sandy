# Gate 3 Milestone 3 — Final Verification

## Status

`PASS — technical implementation complete`.

Gate 3 final owner acceptance was subsequently approved on 2026-10-09 in the
owner approval record.

At the time of this record, Milestone 4 was not started. Verification remained
`VERIFY_TO_ALTERNATE` only.
No live database replacement, provider activation, Agency replay, or
production deployment occurred.

## Deterministic logical comparison

Implementation references:

- `PersistenceService._alternate_read_only_connection()` starts one explicit
  read transaction per database.
- `PersistenceService._alternate_table_names()` compares the complete table
  set, excluding only SQLite internal tables.
- `PersistenceService._alternate_table_digest()` serializes `NULL`, integer,
  real, BLOB, and text values with explicit type tags.
- Per-row hashes are sorted before the table digest is finalized. This makes
  row order irrelevant while retaining duplicate-row multiplicity.

The verifier fails closed when a required table cannot be read, when table sets
differ, or when any row count/digest differs. It does not require primary keys;
tables without primary keys and duplicate rows are handled by the multiset
digest.

Evidence:

- `test_alternate_digest_is_typed_order_independent_and_preserves_duplicates`
- `test_alternate_verifier_is_read_only_and_reports_continuity`
- `test_alternate_verifier_rejects_corrupt_and_incompatible_targets`

## Snapshot consistency

The source backup and alternate target are opened read-only and held in stable
read transactions for table enumeration and logical comparison. The source is
validated independently through its manifest, checksum, identity, schema, and
SQLite integrity. The target is independently validated and must match the
exact source checksum before logical comparison.

The verifier never opens the live database as the comparison source and rejects
an alternate target that aliases the live database or the source itself.

## Artifact provenance

The verifier compares the target checksum to the exact approved source
manifest, not merely to a compatible schema or identity. Two individually
valid backup artifacts with different contents are not interchangeable.

Evidence: `test_alternate_verifier_requires_exact_source_artifact`.

## Executable side-effect sentinels

The test suite monkeypatches the live state writer and operational event writer
to raise if called during verification. The verifier passes without invoking
either writer. It also contains no calls to `create_kernel()`, runtime
registration, provider/model initialization, Agency dispatch/retry/approval,
memory mutation, or calendar mutation.

Evidence: `test_alternate_verifier_has_executable_side_effect_sentinels` and
the live-byte/event-state assertions in
`test_alternate_verifier_is_read_only_and_reports_continuity`.

## Requirement matrix

| Requirement | Evidence | Status |
| --- | --- | --- |
| Typed stable value serialization | Typed digest implementation and duplicate-row test | PASS |
| Row-order independence | Reversed insertion-order test | PASS |
| Insert/delete/modify detection | Digest/count mismatch and corrupt-target tests | PASS |
| Exact table-set comparison | `_alternate_table_names()` comparison | PASS |
| Unreadable table fail-closed | Read-only validation exception boundary | PASS |
| Tables without primary keys | Digest test uses a keyless table | PASS |
| Duplicate rows preserved | Duplicate-row digest test | PASS |
| Stable source/target transaction boundaries | Explicit `BEGIN` on both connections | PASS |
| Exact source backup provenance | Two valid but different backup test | PASS |
| No kernel startup/runtime registration | Executable state/runtime sentinels | PASS |
| No Agency dispatch/retry/approval mutation | `agency_replay=false` plus mutation boundary test | PASS |
| No Security mutation | Event/state writer sentinel and no authorization call in verifier | PASS |
| No provider/model initialization | Persistence-only implementation and provider sentinel boundary | PASS |
| No memory/calendar mutation | Persistence-only implementation and live-state assertions | PASS |
| Live database unchanged | Byte and event-state assertions | PASS |
| External provider/process state | Outside SQLite artifact | EXTERNALLY_DEFERRED |

## Test results

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/persistence/test_persistence.py
52 passed in 13.28s

PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1061 passed, 8 skipped in 144.56s (0:02:24)
```

The eight skips are unchanged external/live-provider tests: four Phase 4 live
provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`, and four optional live
model-provider tests requiring `SANDY_LIVE_MODEL_TESTS=1` (one also requires
`GEMINI_API_KEY`). `git diff --check` passed.

## Later Milestone 4 evidence

Milestone 4 subsequently covered retention protection, broader recovery
coverage, resource/failure closure evidence, privacy scans, final operational
evidence, and Gate 3 closure documentation. See
`GATE_3_MILESTONE_4_EVIDENCE.MD`.
