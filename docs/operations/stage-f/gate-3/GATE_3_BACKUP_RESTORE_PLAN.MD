# Project Sandy — Stage F Gate 3
# Backup and Restore Readiness Plan

## 1. Document status and authority

```text
Stage F Gate: 3 — Backup and Restore Readiness
Plan status: READY FOR REVIEW
Implementation status: NOT_STARTED
Gate 1 technical status: PASS; owner sign-off tracked separately
Gate 2 technical status: PASS; owner sign-off tracked separately
Phase 4 native-provider acceptance: EXTERNALLY_DEFERRED
Gate 3 owner approval: APPROVED on 2026-10-09; Gate 4 and production remain unauthorized
```

This document is an implementation-ready plan. It does not authorize code
changes, live external actions, deployment, destructive live restore, or
changes to Phase 4 native providers. Implementation begins only after explicit
Gate 3 approval.

Technical evidence uses only:

```text
PASS | FAIL | BLOCKED | NOT_TESTED | EXTERNALLY_DEFERRED
```

Technical status, owner sign-off, and production authorization remain separate
decisions.

Facts marked as **verified** below are present in the repository today. Items
marked **proposed** are Gate 3 changes and must not be described as existing
behavior before implementation and tests pass.

## 2. Objective

Gate 3 must prove that Sandy can create, verify, inspect, and restore a
transactionally consistent local state backup without corrupting or replacing
the live system accidentally.

The default safe outcome is:

```text
healthy state
  → consistent online snapshot
  → immutable published artifact
  → independent checksum/integrity/schema verification
  → isolated alternate restore
  → read-only application verification
  → evidence report
```

Gate 3 does not implement cloud synchronization, incremental backup, a backup
scheduler, external storage adapters, live database replacement, or automatic
replay of actions.

## 3. Non-negotiable authority boundaries

| Concern | Existing authority | Gate 3 responsibility |
| --- | --- | --- |
| SQLite connection, WAL, transactions | `SandyState` | Reuse connection and online backup behavior. |
| Persistence, schema, integrity, runtime/recovery | `PersistenceService` | Own coordination, validation, metadata, and reports. |
| Authorization | `SecurityService` | Authorize backup/export and any future live replacement. |
| Capabilities, actions, approvals, outcomes | `AgencyService` | Preserve records; never redispatch from restore. |
| Health and diagnostics | Gate 2 observability | Report backup/restore health without becoming authoritative. |
| Identity | Existing identity and runtime records | Preserve identity provenance and distinguish runtime/node/database. |
| Calendar and memory | Existing domain stores | Verify continuity; do not create parallel exports. |

No backup or restore path may grant permission, create an approval, execute an
action, reconcile an unknown external effect, activate a provider, or replace
the Security/Agency authority.

## 3.1 SQLite connection ownership and consistency rules

These rules are **proposed Gate 3 contracts** over the verified `SandyState`
foundation:

- `PersistenceService` owns the source connection lifecycle and invokes the
  SQLite online backup API; callers do not copy the live database file directly.
- The backup connection is distinct from ordinary domain connections and is
  closed before publication validation completes.
- WAL mode may remain enabled. The online backup API is the consistency
  boundary; a manual WAL checkpoint is not required for correctness.
- SQLite busy handling uses the existing bounded busy timeout. A busy timeout
  is reported as a typed backup failure or retryable blocked result, never an
  infinite wait.
- Backup cancellation is cooperative between SQLite backup progress steps and
  must close the backup connection. If cancellation cannot prove termination,
  the operation remains unresolved and its staging artifact is not published.
- A backup includes committed state visible to the snapshot boundary. An
  uncommitted transaction must not appear partially in the artifact.
- Domain writes may continue according to SQLite's locking behavior, but the
  acceptance suite must prove that the resulting artifact is internally
  consistent and that no write is claimed to be included unless committed at
  the snapshot boundary.

## 4. Repository inventory and reuse matrix

### Existing implementation verified from the repository

| Area | Existing location | Existing behavior | Gate 3 reuse/decision |
| --- | --- | --- | --- |
| SQLite connection | `src/sandy/infrastructure/persistence/state.py:SandyState` | Per-operation connections, foreign keys, busy timeout, optional WAL | Reuse; add no second database. |
| Online snapshot | `persistence.py:PersistenceService._sqlite_backup_to` | Uses SQLite backup API | Reuse as the snapshot primitive. |
| Backup entry point | `persistence.py:create_backup` | Authorization, backup directory, snapshot, validation, manifest, checksum, record | Harden and test; retain service ownership. |
| Backup validation | `persistence.py:validate_backup` | Read-only open, integrity check, required table, schema upper-bound check | Extend to manifest/checksum/application checks. |
| Restore entry point | `persistence.py:restore_backup` | Alternate restore by default; optional live replacement with safety backup | Gate 3 validates alternate restore; live replacement remains excluded. |
| Backup inspection | `persistence.py:inspect_backup` | Validation and manifest inspection | Use for operator evidence; sanitize output. |
| Integrity | `PersistenceService.check_integrity` | SQLite, FK, schema, infrastructure/domain checks | Reuse as authoritative database health input. |
| Backup metadata | `backup_records` table | ID, path, time, schema, version, checksum, validation, identity | Reuse; additive migration only if evidence proves necessary. |
| Operational events | `infrastructure_events` | Existing persistence lifecycle evidence | Record safe backup/restore transitions; do not delete. |
| Existing tests | `tests/persistence/test_persistence.py` and Stage 9 continuity tests | Create/validate, alternate restore, failure safety, cross-domain continuity | Expand with deterministic fault boundaries. |
| Security | `src/sandy/security/authorization/security.py` | Principal and authorization records | Reuse; backup is not permission. |
| Agency | `src/sandy/agency/actions/agency.py` | Action plans, approvals, dispatch, outcomes, unknown effects | Verify records survive; never replay. |

### Confirmed implementation gaps to resolve in Gate 3

The existing implementation is a foundation, not yet Gate 3 closure evidence.
The implementation review must specifically verify or add:

1. Manifest-to-database checksum comparison during validation.
2. Explicit artifact lifecycle and atomic publication semantics.
3. Safe destination/path and symlink policy.
4. Resource limits and concurrency behavior.
5. Independent logical-state verification after alternate restore.
6. Interrupted backup/publication cleanup and quarantine evidence.
7. Backup retention policy that never deletes authoritative Sandy state.
8. Secret/privacy scans over manifests and failure reports.
9. Agency unknown-outcome and no-redispatch verification.
10. Reproducible Gate 3 runbook and evidence report.

### Repository verification boundary

Verified today:

- `SandyState` enables foreign keys, configures a busy timeout, and can enable
  SQLite WAL mode.
- `_sqlite_backup_to()` uses SQLite's online backup API.
- `create_backup()` snapshots, validates, computes SHA-256, writes a manifest,
  and records backup metadata.
- `validate_backup()` opens the database read-only and runs integrity,
  required-table, and schema checks.
- `restore_backup()` defaults to an alternate target and validates the copied
  target; live replacement is an existing optional path and is excluded from
  Gate 3 acceptance.
- Existing tests cover basic create/validate, corruption rejection, alternate
  restore, failure safety, and cross-domain continuity.

Not yet verified or implemented as Gate 3 behavior:

- crash-durable publication and restart reconciliation;
- immutable separation of artifact facts from publication/registration state;
- complete path-race and symlink defenses;
- bounded backup/restore worker ownership and resource ceilings;
- a side-effect-free alternate verifier independent of `SandyKernel` startup;
- complete recovery coverage outside the SQLite database;
- last-good-artifact retention protection and the expanded fault matrix.

## 5. Gate 3 architecture

### 5.1 Thin coordination boundary

Do not create a new `BackupDatabase`, `RestoreEngine`, scheduler, or recovery
authority. Keep the boundary thin:

```text
operator / approved local maintenance request
              ↓
        PersistenceService
              ↓
          SandyState
              ↓
      SQLite online backup API
              ↓
   staged backup artifact directory
              ↓
       independent verifier
              ↓
   synchronized immutable artifact
              ↓
   separate publication/registration record
```

The coordinator may manage stages, limits, and evidence, but persistence owns
the database operation and the authoritative metadata record.

### 5.2 Backup flow

```text
check persistence health
  → authorize backup/export through existing Security boundary
  → validate destination policy and resource budget
  → create unique staging directory
  → take SQLite online snapshot into temporary database
  → fsync/close snapshot where supported
  → run integrity, foreign-key, schema, manifest, and checksum checks
  → perform logical-state verification
  → synchronize files/directories and atomically publish the artifact directory
  → register publication metadata separately, or reconcile registration later
  → record completion evidence
  → remove staging residue or quarantine it safely
```

The backup is not successful until validation and publication complete. A file
existing on disk is not evidence of a valid backup.

### 5.3 Restore flow

```text
select artifact
  → validate path and manifest
  → verify checksum
  → open source read-only
  → run SQLite integrity/FK/schema checks
  → copy to isolated staging target
  → validate target independently
  → run an isolated read-only database verifier against alternate target
  → compare expected records and identity/schema
  → publish restore report
  → cleanup or quarantine failed target
```

`VERIFY_TO_ALTERNATE` is the only Gate 3 execution mode. `REPLACE_LIVE` must
remain disabled in Gate 3 acceptance and documented as a future separately
authorized workflow.

## 6. Backup artifact contract

### 6.1 Artifact layout

```text
<artifact-root>/
  sandy.db
  manifest.json
  verification.json
```

Staging artifacts must use a clearly non-published name and must never be
treated as selectable backups. Publication should use same-filesystem atomic
rename where possible.

### 6.2 Manifest version

The initial contract is `manifest_version: 1`. Future fields must be additive
and versioned. Unknown required versions are rejected; unknown optional fields
are ignored safely.

Required safe fields:

```json
{
  "manifest_version": 1,
  "artifact_id": "backup-...",
  "created_at": "UTC ISO-8601",
  "verified_at": "UTC ISO-8601",
  "source_identity_id": "sandy-primary",
  "source_node_id": "node-local",
  "source_runtime_id": "runtime-...",
  "schema_version": 6,
  "software_version": "0.1.0",
  "database_filename": "sandy.db",
  "database_size_bytes": 12345,
  "checksum_algorithm": "sha256",
  "checksum": "hex digest",
  "verification_status": "VERIFIED",
  "included_state": ["domain database"],
  "excluded_state": ["process memory", "active provider sessions"]
}
```

The manifest must not contain passwords, API keys, tokens, private message
bodies, model output, screen/audio content, or raw exception text.

The manifest is immutable artifact evidence. It must not contain mutable
publication lifecycle state such as `STAGING`, `PUBLISHED`, `QUARANTINED`, or
registration outcome. Those belong in a separate publication record owned by
`PersistenceService`:

```text
ArtifactIdentity  → immutable manifest facts and checksum
ValidationEvidence → immutable verification results
PublicationState   → local filesystem publication/reconciliation state
Registration       → authoritative backup metadata row
```

If metadata registration fails after a durable artifact publication, the
artifact remains a recoverable but unregistered candidate. Restart
reconciliation must verify it independently before registering it; it must not
rewrite the manifest or claim registration success.

### 6.4 Crash-durable publication protocol

The filesystem publication protocol is **proposed** and must be implemented
without assuming that rename alone implies durability:

1. Create a unique staging directory beneath the approved backup root.
2. Create the database, manifest, and verification evidence using exclusive
   creation; reject symlinked paths.
3. Flush each completed file and close its descriptor where the platform
   supports durable flush.
4. Flush the staging directory after all files are present.
5. Rename the complete staging directory to a unique published directory on
   the same filesystem.
6. Flush the parent backup directory after the rename.
7. Register the published artifact in `backup_records` only after steps 1–6
   succeed.
8. Flush/commit the metadata transaction through `SandyState`.
9. If registration fails, retain the artifact as `PUBLISHED_UNREGISTERED`
   outside the selectable set and record a bounded reconciliation event.

Rename is atomic for namespace visibility on supported local filesystems, but
it does not by itself guarantee persistence across power loss. Cross-device
rename, directory flush failure, filesystem errors, and process interruption
must produce an unresolved publication state. The next startup must scan only
the owned backup root, validate candidates, compare metadata, and either
register a verified artifact or quarantine it. It must never infer success from
the presence of a directory alone.

The protocol must not delete the last verified recoverable artifact while
reconciling incomplete publication. Cleanup is limited to known staging or
failed paths whose ownership is proven.

### 6.3 Checksum and authenticity

SHA-256 proves that the bytes match the recorded digest after creation. It does
not prove who created the artifact or protect against an attacker who can
modify both the database and manifest. Authenticity signing/encryption is
deferred unless a separate security decision approves a key-management design.

## 7. Artifact lifecycle

```text
REQUESTED
  → STAGING
  → SNAPSHOT_CREATED
  → VALIDATING
  → VERIFIED
  → PUBLISHED_UNREGISTERED
  → REGISTERED
  → RETAINED

Failure from any stage:
  → FAILED
  → CLEANED or QUARANTINED
```

Rules:

- Only `REGISTERED` artifacts with immutable `VERIFIED` evidence are selectable
  for restore. A `PUBLISHED_UNREGISTERED` artifact is recoverable evidence but
  is not silently selectable until restart reconciliation registers it.
- Staging and failed artifacts are never silently promoted.
- Publication state is external to the immutable manifest.
- Cleanup is bounded and path-confined to the Gate 3 backup root.
- If cleanup cannot safely complete, the artifact is quarantined and reported.
- Existing published artifacts are never overwritten in place.
- Artifact IDs are unique and immutable.
- A backup record is authoritative only after artifact publication succeeds.
- Retention cleanup must first identify the newest and at least one older
  independently verified recoverable artifact. It must refuse deletion when the
  candidate is the last verified recoverable artifact, when registration is
  unresolved, or when verification metadata cannot be rechecked.

Retention is an explicit future policy, not automatic deletion in the first
Gate 3 implementation. Any cleanup operation must produce a dry-run report
before deletion and must be confined to owned published backup artifacts.

## 8. Restore safety and state machine

### 8.1 Restore states

```text
REQUESTED
  → SOURCE_VALIDATED
  → CHECKSUM_VERIFIED
  → ALTERNATE_STAGED
  → ALTERNATE_VALIDATED
  → LOGICAL_CHECKED
  → RESTORE_VERIFIED
  → REPORT_PUBLISHED

Failure:
  → RESTORE_FAILED
  → TARGET_CLEANED or TARGET_QUARANTINED
```

### 8.2 Restore invariants

- The live database is unchanged in `VERIFY_TO_ALTERNATE`.
- No provider is activated against the restored data.
- No Agency executor is called.
- No action request is replayed.
- No approval is recreated or extended.
- Unknown external effects remain unknown.
- Security, Agency, memory, calendar, identity, and infrastructure records
  are verified as data, not executed as commands.
- A corrupt or incompatible source is rejected before target publication.
- Failed targets are removed only when path ownership is certain; otherwise
  they are quarantined for operator review.

### 8.4 Read-only alternate verifier

The alternate verifier is **proposed** as a narrow persistence inspection
component, not a normal Sandy runtime. It must open the alternate database
read-only and use explicit SQL/schema readers only. It must not call
`create_kernel()`, `SandyKernel.start()`, provider initialization, model
initialization, Agency startup, memory mutation, calendar mutation, Security
mutation, or runtime registration.

Its contract is:

```text
verify_alternate(database_path, expected_manifest)
  → integrity result
  → schema/identity result
  → required-table result
  → logical-record comparison
  → side_effects = NONE
  → verification report
```

The test harness must snapshot Security, Agency, runtime, memory, calendar,
filesystem, and provider-call state before verification and prove they are
unchanged afterward. A read-only SQLite connection is necessary but not alone
sufficient; the verifier must also avoid application constructors with hidden
initialization side effects.

### 8.3 Live replacement exclusion

Gate 3 must not exercise `replace_live=True`. Future live replacement requires:

1. Separate operator authorization.
2. A pre-restore safety backup.
3. Process quiescence and lock policy.
4. Verified temporary target.
5. Atomic replacement/rollback evidence.
6. Restart and post-restore validation.
7. Explicit handling of in-flight Agency attempts and unknown effects.

## 8.5 Recovery coverage map

The SQLite artifact is not the whole Sandy runtime. Gate 3 must classify each
state category explicitly:

| State category | In backup | Recovery treatment |
| --- | --- | --- |
| Domain SQLite tables | Yes | Verify schema, integrity, and logical records. |
| Identity and security records | Yes | Verify as data; never grant new authority. |
| Agency plans, approvals, attempts, outcomes | Yes | Preserve history; never redispatch. |
| Memory, graph, preferences, calendar | Yes | Verify representative records and versions. |
| Runtime instance and recovery rows | Yes | Inspect provenance; create a new runtime on restart. |
| Operational infrastructure events | Yes | Preserve authoritative history; do not treat as live health. |
| Gate 2 in-memory diagnostics | No | Recreated after restart; never treated as durable truth. |
| Active model/provider sessions | No | Reinitialize only through normal authorized startup. |
| Screen/audio/location sessions and artifacts | No by default | Mark unavailable/stale; require fresh provider evidence. |
| Open file descriptors, locks, worker threads | No | Must terminate/reconcile; never serialized as state. |
| Temporary staging/quarantine files | No | Reconciled by publication recovery, not restored as data. |
| External provider state/effects | No | Remains unknown until Agency reconciliation. |

Missing external recovery dependencies must produce `BLOCKED` or
`EXTERNALLY_DEFERRED`, never a fabricated restored-success result.

## 9. Security and confidentiality policy

### 9.1 Authorization separation

Backup/export permission and live replacement permission are distinct. A valid
backup approval cannot authorize restore or live replacement. Restore
verification is read-only and cannot authorize actions stored in the backup.

### 9.2 Path and filesystem safety

The implementation must:

- resolve the configured backup root before use;
- reject traversal outside the approved root;
- reject symlinked artifact roots and unsafe destination components;
- reject source/destination aliasing when it could overwrite the live DB;
- use unique staging names;
- avoid following untrusted symlinks;
- validate path identity immediately before opening and publishing, then use
  directory/file handles where the platform permits instead of re-resolving
  user-controlled strings;
- after validation, re-check device/inode identity before rename or copy to
  detect symlink replacement and time-of-check/time-of-use races;
- reject source/destination aliases, hard-link aliases, and same-file restore
  targets that could overwrite the live database;
- keep the approved root descriptor/identity bound for the complete operation;
- apply restrictive file permissions where the platform supports them;
- avoid exposing absolute private paths in user-facing reports;
- never delete outside the owned staging/quarantine root.

Approved local destinations are limited to a configured Sandy-owned backup root
under the data directory or an explicitly registered operator-selected root.
The default policy prohibits arbitrary home-directory paths, system paths,
provider paths, active database paths, remote shares, removable media, and
cloud destinations until a separate destination-security review approves them.

### 9.3 Confidentiality

The local database contains private memories, conversations, security records,
calendar records, and Agency history. Gate 3 must document:

- local artifacts are sensitive by default;
- encryption at rest is deferred unless a key-management design is approved;
- artifact paths and manifests contain metadata only;
- backup content is not printed, model-summarized, or sent externally;
- diagnostic events contain safe reason codes and IDs only;
- failed artifact reports are sanitized.

## 10. Scalability design

### 10.1 Safe local limits

Initial configurable ceilings should include:

| Resource | Default design constraint |
| --- | --- |
| Concurrent backup jobs | 1 per Sandy data root |
| Concurrent restore verification jobs | 1 per target root |
| Backup duration | finite configured deadline |
| Restore verification duration | finite configured deadline |
| Artifact size | configured free-space and maximum-size check |
| In-memory metadata | bounded manifest/report size |
| Staging artifacts | one active staging artifact per job |
| Retention | explicit operator policy; never delete authoritative DB records |
| Retry | no blind retry after uncertain snapshot/publication state |

If a limit is reached, return a typed blocked/degraded result rather than
creating workers or files without bound.

### 10.3 Timeout and unresolved-worker ownership

Backup and restore operations must have one owner per data root and explicit
operation records. A timeout does not mean the worker stopped. The owner must:

1. signal cooperative cancellation;
2. stop accepting a result from the timed-out worker;
3. retain the staging/target path as unresolved until ownership is reconciled;
4. prevent a second operation from using the same path or replacing the live
   database;
5. close owned connections and file descriptors when termination is confirmed;
6. quarantine residue when termination or cleanup cannot be confirmed; and
7. record `UNKNOWN`/`RECOVERY_REQUIRED` rather than claiming success.

No unbounded executor or detached retry loop is permitted. A process restart
must reconcile unresolved operation records and filesystem artifacts before
allowing publication or restore selection.

### 10.2 Destination extension boundary

Future destinations may implement a narrow storage contract such as:

```text
BackupDestination
  validate_target()
  create_staging_area()
  publish_atomically()
  open_read_only()
  cleanup_or_quarantine()
```

The destination moves bytes only. It cannot access SandyState, create
authorizations, dispatch Agency actions, or interpret database contents.

Potential future destinations:

- local filesystem;
- removable encrypted volume;
- operator-managed network share;
- approved remote object storage.

Cloud, remote, encryption, deduplication, incremental snapshots, and
distributed coordination are deferred. They must not leak into the local
PersistenceService authority in Gate 3.

## 11. Four-milestone implementation sequence

### Milestone 1 — Contract reconciliation and artifact hardening

Scope:

- inspect and reuse current backup/restore functions;
- define manifest version and lifecycle states;
- add checksum/manifest cross-validation;
- define path, symlink, permissions, and resource policies;
- confirm Gate 1/2 evidence and owner-sign-off state;
- no live restore and no native-provider changes.

Approval gate: review the manifest/publication split, local confidentiality
policy, approved roots, resource ceilings, and the read-only verifier contract.

Exit evidence:

- contract tests;
- manifest compatibility tests;
- unsafe path/symlink tests;
- documented authority matrix.

### Milestone 2 — Consistent backup and atomic publication

Scope:

- verify SQLite online backup behavior under WAL and concurrent writes;
- stage snapshot artifacts;
- validate integrity, foreign keys, schema, logical state, and checksum;
- publish atomically;
- clean/quarantine interrupted artifacts;
- record safe lifecycle events.

Approval gate: review WAL/transaction evidence, directory/file synchronization,
registration-failure handling, and restart reconciliation before restore work.

Exit evidence:

- valid backup report;
- WAL and uncommitted-write tests;
- interruption and disk/permission failure tests;
- unchanged live database after backup failure.

### Milestone 3 — Alternate restore and recovery verification

Scope:

- enforce `VERIFY_TO_ALTERNATE` default;
- validate source and target independently;
- run the isolated read-only database verifier against the alternate database;
- compare identity, schema, memory, calendar, Security, Agency, and
  infrastructure records;
- verify no provider or executor activation;
- clean or quarantine failed targets.

Approval gate: review side-effect sentinels, Agency no-replay evidence, and
recovery coverage outside SQLite before stress/closure work.

Exit evidence:

- alternate restore report;
- corruption/schema rejection report;
- live-state unchanged report;
- no-redispatch/unknown-outcome tests;
- restored logical-state comparison.

### Milestone 4 — Resource, failure, and closure evidence

Scope:

- enforce concurrency/time/space limits;
- test repeated requests and saturation;
- test crash boundaries and restart inspection;
- run privacy scans over manifests/reports/events;
- produce the Gate 3 acceptance matrix and update `../../../phases/accepted-local/phase-6/EXIT.MD`.

Approval gate: owner reviews the complete evidence matrix. This gate cannot
authorize live replacement, external destinations, or production deployment.

Exit evidence:

- complete deterministic suite;
- full repository regression;
- exact skip reconciliation;
- backup/restore runbook;
- owner sign-off fields, still separate from technical PASS.

## 12. Deterministic test and acceptance matrix

Each test must identify the owner, fixture, fault boundary, expected result, and
evidence artifact. The following matrix is mandatory.

| ID | Scenario / fault boundary | Owner | Expected result |
| --- | --- | --- | --- |
| G3-01 | Healthy WAL database backup | `PersistenceService` | Verified artifact and manifest; live DB unchanged. |
| G3-02 | Concurrent committed writes during online snapshot | `SandyState` + persistence | Snapshot is internally consistent and includes only committed state. |
| G3-03 | Uncommitted transaction during snapshot | `SandyState` | Uncommitted data absent; no partial row. |
| G3-04 | SQLite integrity failure | persistence integrity | Backup blocked; failure event; live state preserved. |
| G3-05 | Missing required table/schema mismatch | validator | Artifact rejected; no restore target published. |
| G3-06 | Manifest checksum mismatch | artifact verifier | Artifact rejected; no trust from checksum metadata alone. |
| G3-07 | Missing/truncated database | artifact verifier | Rejected safely; no exception leak. |
| G3-08 | Interrupted snapshot before publication | staging manager | No partial artifact selectable; residue cleaned/quarantined. |
| G3-09 | Disk-full simulation | destination boundary | Backup fails safely; live DB remains usable. |
| G3-10 | Destination permission denial | destination boundary | Typed failure; no fallback outside approved root. |
| G3-11 | Traversal destination | path policy | Rejected before filesystem mutation. |
| G3-12 | Symlink source/destination | path policy | Rejected or quarantined; no symlink escape. |
| G3-13 | Valid alternate restore | restore verifier | Alternate target passes integrity and logical checks. |
| G3-14 | Failed alternate restore | restore verifier | Live database unchanged; target cleaned/quarantined. |
| G3-15 | Agency action records in backup | Agency boundary | Records readable; no executor dispatch or replay. |
| G3-16 | Unknown external outcome in backup | Agency recovery | Remains unknown; no automatic retry or success claim. |
| G3-17 | Security records in backup | Security boundary | Records preserved; restore cannot create permission. |
| G3-18 | Memory/calendar continuity | domain stores | Expected records readable after alternate restore. |
| G3-19 | Repeated backup request | coordinator | Bounded response; no duplicate uncontrolled workers/artifacts. |
| G3-20 | Restore/backup saturation | coordinator | New work blocked with typed status; existing work remains bounded. |
| G3-21 | Large artifact/resource ceiling | limits | Fails or proceeds within configured space/time/memory budget. |
| G3-22 | Secret in manifest/report/error | privacy boundary | Secret absent from every output surface. |
| G3-23 | Process interruption during publication | artifact lifecycle | Published artifact is complete or absent; no ambiguous selectable state. |
| G3-24 | Restart after backup/restore failure | runtime recovery | Fresh process reports truthful recovery and usable live state. |
| G3-25 | Retention cleanup | ownership boundary | Only explicitly owned backup artifacts affected; authoritative DB/state untouched. |
| G3-26 | Rename followed by failed directory synchronization | publication boundary | Artifact remains unresolved/unselectable until reconciliation; no false registration. |
| G3-27 | Published artifact with failed metadata registration | registration boundary | Artifact retained as unregistered; restart validates and reconciles safely. |
| G3-28 | Alternate verification with side-effect sentinels | read-only verifier | No runtime, Security, Agency, provider, or domain mutation occurs. |
| G3-29 | Timed-out unresolved backup worker | operation owner | Cancellation is signaled; worker/path remains owned and no replacement starts. |
| G3-30 | Symlink substitution after validation | filesystem boundary | Inode/device recheck detects race; operation fails closed. |
| G3-31 | Last-good-backup deletion candidate | retention policy | Cleanup refuses to remove the last verified recoverable artifact. |
| G3-32 | Incompatible source identity | verifier | Restore is rejected with `BLOCKED`/`FAIL`; no target publication. |
| G3-33 | Missing external recovery dependency | recovery map | Result is `EXTERNALLY_DEFERRED` or `BLOCKED`, never restored-success. |
| G3-34 | WAL snapshot under concurrent transactions | `SandyState`/SQLite | Snapshot passes integrity and contains only committed, internally consistent state. |

## 13. Acceptance evidence matrix

### Status normalization

Every row uses exactly one technical status:

- `PASS`: evidence satisfies the requirement in the stated environment.
- `FAIL`: evidence contradicts the requirement or a safety invariant fails.
- `BLOCKED`: required implementation, fixture, or safe test environment is
  missing and repository work is required before validation.
- `NOT_TESTED`: implementation may exist, but required evidence has not run.
- `EXTERNALLY_DEFERRED`: validation requires an external host, provider,
  credential, hardware resource, or owner decision outside this gate.

Overall Gate 3 readiness is normalized to:

```text
READY_FOR_GATE_3_IMPLEMENTATION
BACKUP_AND_RESTORE_READINESS_PARTIALLY_VALIDATED
BACKUP_AND_RESTORE_READINESS_BLOCKED
BACKUP_AND_RESTORE_READINESS_VALIDATED
```

`BACKUP_AND_RESTORE_READINESS_VALIDATED` requires all mandatory repository
requirements to be `PASS`; it does not imply owner sign-off or production
authorization. A single mandatory `FAIL` or unresolved safety invariant makes
the overall result `BACKUP_AND_RESTORE_READINESS_BLOCKED`.

| Requirement | Evidence required | Status before implementation |
| --- | --- | --- |
| Existing backup authority reused | File/function inspection | PASS foundation; Gate 3 validation pending |
| WAL-consistent snapshot | Deterministic concurrent-write test | NOT_TESTED for Gate 3 |
| Versioned immutable artifact | Manifest/lifecycle tests | NOT_TESTED |
| Integrity/FK/schema/logical validation | Independent verifier report | PARTIAL foundation; NOT_TESTED as Gate 3 |
| Alternate restore default | Restore mode test | PASS foundation; Gate 3 evidence pending |
| Live replacement separated | Negative test and documentation | PASS design; implementation audit pending |
| Path/symlink safety | Traversal/symlink matrix | NOT_TESTED |
| Resource/concurrency bounds | Saturation/ceiling tests | NOT_TESTED |
| Interrupted artifact safety | Fault injection report | NOT_TESTED |
| Agency no-replay preservation | Agency boundary tests | PASS existing foundation; Gate 3 restore evidence pending |
| Privacy/confidentiality | Manifest/report/event scan | NOT_TESTED |
| Full runbook | Reproducible isolated command trail | NOT_TESTED |

## 14. Risks, dependencies, and deferred work

### Risks

- Database size may exceed available local storage during staging.
- Filesystem semantics differ across macOS, Windows, removable volumes, and
  network shares.
- A process crash can leave residue requiring quarantine rather than deletion.
- Checksum validation does not provide authenticity.
- Restored Agency records may describe unknown external effects and must not be
  interpreted as executable work.
- Existing `replace_live=True` behavior needs careful exclusion from Gate 3
  acceptance so a test cannot modify the active database accidentally.

### Dependencies

- Gate 2 owner sign-off must be independently verified before Gate 3 code work.
- Existing PersistenceService and SandyState remain available.
- Test fixtures must use isolated temporary data roots.
- No Phase 4 native-provider validation is required for Gate 3.

### Deferred

- Encrypted backup/key management.
- Cloud, NAS, SFTP, Google Drive, OneDrive, Dropbox, and remote destinations.
- Incremental/deduplicated backups.
- Automated backup scheduling and notification.
- Cross-device/distributed restore coordination.
- Default live database replacement.
- Automatic replay or reconciliation of external Agency effects.

## 15. Definition of done

Gate 3 may receive technical `PASS` only when:

1. The existing persistence authority creates a consistent snapshot.
2. Artifact publication is versioned, immutable, atomic, and path-safe.
3. Manifest, checksum, integrity, FK, schema, and logical checks all pass.
4. Invalid, corrupt, incomplete, incompatible, or unsafe artifacts fail closed.
5. Alternate restore succeeds without changing live state.
6. Memory, calendar, Security, Agency, identity, and infrastructure continuity
   is verified as data.
7. No provider activation, Agency dispatch, approval creation, or replay occurs.
8. Resource, concurrency, disk, timeout, crash, and cleanup behavior is bounded.
9. Sensitive data is absent from manifests, diagnostics, and reports.
10. Focused tests and full regression pass, with every skip reconciled.
11. Evidence is recorded in a Gate 3 report.
12. Gate 3 owner sign-off is APPROVED on 2026-10-09; Gate 4 and production
    authorization remain NOT_AUTHORIZED.

Final technical statuses:

```text
BACKUP_AND_RESTORE_READINESS_VALIDATED
BACKUP_AND_RESTORE_READINESS_BLOCKED
BACKUP_AND_RESTORE_READINESS_PARTIALLY_VALIDATED
```

No status authorizes production deployment.

## 16. Proposed implementation handoff

Before implementation, the owner should approve:

1. This plan and the four-milestone sequence.
2. The artifact manifest version and local confidentiality policy.
3. The decision to keep `VERIFY_TO_ALTERNATE` as the only Gate 3 execution
   mode.
4. The resource ceilings and destination-root policy.
5. The explicit exclusion of live replacement, cloud destinations, encryption,
   and scheduling.

After approval, begin Milestone 1 only and stop for review before Milestone 2.
