# Layer #14 — Persistence, Distributed Presence & Infrastructure

## Phase 1 Final Foundation Report

### 1. Objective

Provide durable, recoverable, portable, and observable **local** infrastructure underneath Layers 1–13 so Sandy survives restart, can be backed up/restored safely, can evolve schema without silent data loss, and remains one persistent identity while runtime instances change.

### 2. Layer #14 scope

**Implemented (Phase 1 local):**

- Persistence control plane (`PersistenceService`)
- Schema versioning + ordered migrations
- Transaction boundaries on `SandyState`
- SQLite integrity / foreign-key checks
- Backup (validated) + restore foundation
- Export foundation (authorized)
- Runtime lifecycle + crash detection
- Infrastructure health inspection
- Context infrastructure slice
- Single local node abstraction (foundation only)

**Not implemented (deferred):** distributed execution, cloud sync, replication, multi-node orchestration, remote persistence.

### 3. Existing architecture audited

Inspected before changes:

| Area | Finding |
| --- | --- |
| `state.py` | One SQLite file; new connection per call; FK ON; no transactions; no schema version |
| Domain stores | Each owns `CREATE TABLE IF NOT EXISTS`; no central migration |
| Kernel | `start()` only; no shutdown/recovery |
| Security | Survives restart; `export` on `database` is system-gated |
| `data/sandy.db` | Real state present; must be preserved |

**Decision:** extend `SandyState` + add `persistence.py`; do **not** create parallel databases.

### 4. Persistence architecture

```text
SandyState (SQLite access + transactions)
        ↓
PersistenceService (schema / integrity / backup / restore / runtime / node)
        ↓
Domain stores (memory, conversation, security, agency, …)
```

Domain modules keep domain semantics. Persistence owns durability semantics.

### 5. Database architecture

- Single file: `{data_dir}/sandy.db`
- Settings: `foreign_keys=ON`, `busy_timeout=5000ms`, `journal_mode=WAL` (best-effort)
- Infrastructure tables: `schema_migrations`, `runtime_instances`, `infrastructure_nodes`, `infrastructure_events`, `backup_records`
- Existing `system_state` retained for identity keys

### 6. Schema versioning

- `REQUIRED_SCHEMA_VERSION = 1`
- Versions recorded in `schema_migrations` and mirrored in `system_state.schema_version`
- Startup migrates before domain reliance on infra metadata

### 7. Migration system

- Ordered `(version, name, fn)` list
- Applied inside `SandyState.transaction()` (commit/rollback)
- Idempotent re-run applies nothing when current
- Failure returns `MigrationResult(success=False)` and does not claim upgrade
- Migration 1: infrastructure foundation tables only (additive)

### 8. Transaction model

```python
with state.transaction() as tx:
    tx.execute(...)
    # commit on success / rollback on exception
```

Used for migrations; available for future atomic multi-step security/agency work.

### 9. Integrity checking

`check_integrity()` runs:

- database openability
- `PRAGMA integrity_check`
- `PRAGMA foreign_key_check`
- infrastructure table presence
- schema version match
- optional domain table completeness (warn if incomplete)

Statuses: `healthy` | `degraded` | `failed` with structured checks/errors/warnings.

### 10. Runtime lifecycle

Kernel/`create_kernel` order:

```text
load config → initialize state → Persistence.initialize/migrate
→ identity → security → begin_runtime → domain layers → start() integrity
```

`shutdown()` marks clean runtime shutdown (`atexit` registered in `main`).

### 11. Crash/recovery behavior

- Runtime marked `active` on start
- Clean shutdown → `clean_shutdown`
- Next start seeing prior `active` → mark `interrupted`, report recovery, verify integrity, continue if safe
- Does **not** auto-destroy or recreate the database

### 12. Backup architecture

- SQLite online `Connection.backup()` into package directory
- Manifest: backup_id, created_at, schema_version, sandy_version, identity_id, checksum (no secrets)
- Recorded in `backup_records`

### 13. Backup validation

Success requires open + integrity_check + expected tables + schema compatibility. Distinguishes `backup_created` / `backup_validated` / `backup_failed`. Only validated backups are reported successful.

### 14. Restore architecture

- Validate backup first
- Default: restore to alternate path (live untouched)
- `replace_live=True`: safety backup first; failed restore leaves prior DB recoverable
- Invalid backup cannot replace valid state

### 15. Export/import foundation

- Export = authorized validated backup package (`export` on `database` via Security)
- Full privileged-state import sanitization remains **Phase 2 / Layer #13 deferred**
- `inspect_backup()` available for validation-only inspection

### 16. Security integration

- Persistence does not authorize actions
- Export/backup/restore call Security when wired
- User cannot export without grant; system can
- Restore does not invent principals outside the restored DB file; runtime Security still gates operations after load
- Documented: restoring a whole DB is a trusted local admin operation, not an untrusted import path

### 17. Runtime identity vs Sandy identity

```text
Sandy identity: sandy-primary (persistent)
Runtime instance: runtime-{uuid} (per process)
Node: node-local (single Phase 1 machine)
```

Restart: identity unchanged, runtime ID changes.

### 18. Node abstraction

`InfrastructureNode` with `node_id=node-local`, `node_type=local-machine`. No heartbeats, discovery, or multi-node behavior.

### 19. Distributed-readiness boundary

**Foundation only.** Interfaces separate identity / node / runtime so future multi-node work is possible without collapsing identities. Distributed execution is deferred.

### 20. Failure behavior

Failed migration/backup/restore/integrity do not claim success. Failures are explicit (`PersistenceError` / structured results / infrastructure events).

### 21. Data-loss protections

No silent recreate/delete/reset of the live DB. Failed restore preserves current bytes. Tests use temp DBs; `data/sandy.db` was not deleted for development.

### 22. Tests added

`tests/test_persistence.py` — 24 tests covering schema/migration, integrity, transactions, runtime/recovery, multi-layer restart continuity, backup/restore/export auth, health/context, kernel lifecycle.

### 23. Full regression results

```bash
.venv/bin/python -m pytest tests -q
```

| Metric | Value |
| --- | --- |
| Baseline before Layer #14 | 321 |
| Final | **345** |
| Passed | **345** |
| Failed | **0** |
| Errors | **0** |

### 24. Restart verification

Two-process continuity test: identity, memory, knowledge, conversation, world entity, goal, plan, personality, action, agent, learning, security principal all survive; runtime ID changes; integrity healthy/degraded; context infrastructure slice present.

### 25. Backup/restore verification

Backup validated → restore to alternate DB → start Kernel on restored copy → identity + memory marker present. Invalid restore leaves live DB unchanged.

### 26. Kernel launch verification

```bash
.venv/bin/python -m src.sandy.kernel
```

```text
Sandy is starting...
Identity ID: sandy-primary
...
Runtime ID: runtime-...
Schema version: 1
```

PASS (including migration of existing `data/sandy.db`).

### 27. Files changed

- `src/sandy/state.py` — transactions, busy timeout, WAL
- `src/sandy/persistence.py` — **new** infrastructure service
- `src/sandy/kernel.py` — persistence-first wiring, shutdown, health
- `src/sandy/context.py` — infrastructure slice fields
- `tests/test_persistence.py` — **new**
- `docs/PERSISTENCE_DISTRIBUTED_INFRASTRUCTURE_REPORT.md` — this report

### 28. Known limitations

- WAL + corrupt main file can still appear healthy if sidecars remain (tests remove sidecars)
- Restore of a full DB is trusted-local, not sanitized untrusted import
- Classification/encryption of backups not implemented
- Busy timeout is local; not a distributed lock

### 29. Deferred Phase 2 infrastructure

Cloud sync, remote DB, consensus, multi-node execution, replication, remote auth, HSM/KMS, encrypted distributed storage, automatic cluster orchestration, privileged-state import sanitizer.

### 30. Remaining risks

1. Offline attacker with filesystem write can alter SQLite (integrity detects many cases; not absolute prevention)
2. Live replace restore is powerful — requires trusted operator
3. Domain stores still open short-lived connections (transactions available but not mandatory everywhere yet)

### 31. Final assessment

```text
Layer #14 — Persistence, Distributed Presence & Infrastructure

Local Persistence: COMPLETE
Schema/Migrations: COMPLETE
Transactions: COMPLETE
Integrity: COMPLETE
Backup: COMPLETE
Restore: COMPLETE
Recovery: COMPLETE
Runtime Lifecycle: COMPLETE
Infrastructure Observability: COMPLETE
Distributed Readiness: FOUNDATION ONLY
Distributed Execution: DEFERRED

Phase 1 Assessment: COMPLETE
```

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 345 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting... Schema version: 1
```
