# Sandy Operational Readiness Plan

## Purpose and expected result

This plan validates Sandy before production deployment. It covers repeatable
installation, configuration validation, startup diagnostics, health reporting,
monitoring, SQLite backup/restore, restart recovery, crash recovery, and safe
failure reporting. It does not deploy to production and does not approve
deferred Phase 4 native hardware, email, or external calendar providers.

At completion an operator can install Sandy, detect invalid dependencies,
understand component health, create and verify a backup, restore to an
alternate location, recover after restart or interruption, and diagnose
failures without exposing secrets or private data.

The final status is `OPERATIONAL READINESS VALIDATED`; it is not a claim that
Sandy has already been deployed to production.

## Scope and non-goals

### In scope

- Local deployment and configuration validation.
- Startup/shutdown diagnostics and component health.
- Existing SQLite/WAL persistence backup and restore.
- Schema compatibility and interrupted-write recovery.
- Structured operational failure events.
- Agency unknown-outcome protection.
- Local CLI and operator acceptance workflow.

### Out of scope

- Production deployment itself.
- New email or messaging providers.
- External calendar account integrations.
- Background reminder delivery.
- Deferred macOS/Windows hardware acceptance.
- Autonomous retry of uncertain external actions.
- A second monitoring, authorization, persistence, or executor system.

## Architecture principles

1. `SandyState` and `PersistenceService` remain authoritative for persistence.
2. `SecurityService` remains the authorization authority.
3. `AgencyService` remains the action and outcome authority.
4. Diagnostics observe services; they do not bypass them.
5. Health is reported per component; partial failure is visible.
6. Unknown external effects remain unknown after restart and are never blindly
   retried.
7. Operational logs contain safe metadata, not memories, credentials,
   screenshots, audio, or private calendar content.
8. A copied database is not a valid backup until it opens and passes integrity
   and schema validation.
9. Validation runs in an isolated target environment and never modifies the
   user's real database or configuration implicitly.
10. Health checks and monitoring never trigger external actions.
11. Checksums prove artifact integrity, not authenticity.
12. A new approval does not make an uncertain external action safe by itself;
   reconciliation and duplication-risk assessment are required first.

## Five gates and nine workstreams

| Gate | Workstreams | Required outcome |
| --- | --- | --- |
| 1 | Deployment validation; startup diagnostics | Sandy can be installed and assessed before use. |
| 2 | Health model; monitoring/failure events | Operators can see component state and safe failure details. |
| 3 | Backup; restore/schema validation | Data protection and non-destructive restore are proven. |
| 4 | Restart/crash recovery; Agency reconciliation | Recovery does not lose data or invent completion. |
| 5 | Final acceptance and closure evidence | The entire runbook is repeatable and signed off. |

---

## Gate 1 — Deployment and startup readiness

### Gate 1 approval boundary

Gate 1 identifies the target environment, supported runtime versions, required
and optional dependencies, configured data directory, and operator identity.
The validation command must be non-destructive and must not send messages,
modify calendars, capture sensors, execute Agency actions, or change external
state.

### Workstream 1 — Deployment and configuration validation

#### Objective

Make installation prerequisites deterministic and fail-closed.

#### Required checks

- Python/runtime compatibility and required imports.
- Data-directory existence, scope, and writability.
- SQLite parent-directory access.
- Configuration syntax and allowed values.
- Model provider/name/timeout/token configuration.
- Permission-policy file syntax.
- Database schema compatibility.
- Capability registration consistency.
- Explicitly unavailable or deferred providers.

Every check returns `PASS`, `WARNING`, or `BLOCKED`. A missing provider,
permission, or credential must never become healthy status.

#### Tests and evidence

1. Clean temporary data directory starts.
2. Existing data starts without destructive migration.
3. Missing data directory is created only inside configured scope.
4. Unwritable directory fails with an actionable message.
5. Invalid model provider is reported before normal interaction.
6. Invalid timeout/token configuration is rejected.
7. Deferred screen/audio/location providers remain unavailable or pending.
8. No secret appears in validation output.

Evidence: deployment checklist, clean-start output, invalid-configuration
output, and schema compatibility report.

The validation entry point should be a `doctor`-style command or equivalent.
It may inspect configuration and connectivity, but it must not perform external
side effects.

### Workstream 2 — Startup and shutdown diagnostics

The startup report must include version, runtime ID, environment, data path,
database/schema, persistence, model, local calendar, filesystem, Agency,
deferred-provider status, and previous-run recovery status.

Example:

```text
Database: healthy / schema 6
Model: Ollama llama3:8b / available
Local calendar: available
Agency: enabled
Email: unavailable / fail-closed
Screen: permission pending
Recovery: clean
```

Shutdown records graceful, interrupted, or incomplete status. Tests verify
clean startup, model-only failure, calendar availability when email is absent,
graceful shutdown, interrupted-startup recovery, and no private content in
diagnostics.

---

## Gate 2 — Health and failure observability

### Gate 2 operational limits

Monitoring has bounded event retention, bounded event volume, diagnostic
timeouts, and log rotation. An optional provider cannot fill the data
directory. If monitoring itself fails, Sandy continues with a safe degraded
status and bounded fallback reporting; monitoring failure must not make the
core runtime unavailable.

### Workstream 3 — Component health model

Supported states are:

```text
AVAILABLE | DEGRADED | UNAVAILABLE | PERMISSION_REQUIRED |
RECOVERY_REQUIRED | UNKNOWN
```

Each result contains component, state, checked time, runtime ID, dependency
status, and safe reason. Cover persistence, model, local calendar, filesystem,
Agency/executors, screen, audio, and location. Deferred hardware reports its
actual state and never simulated success.

### Workstream 4 — Structured monitoring and failure events

Every operational event contains event ID, timestamp, runtime ID, component,
event type, severity, status, correlation ID, and safe reason.

Use these categories:

```text
configuration_error
dependency_unavailable
database_error
provider_unavailable
permission_denied
timeout
recovery_required
unknown_external_effect
```

Never log API keys, passwords, full memories, audio, screenshot bytes/OCR,
private calendar details, or sensitive action payloads. User-facing errors are
safe and understandable; technical detail is retrieved by correlation ID.

Tests must cover database failure, model timeout, permission denial versus
provider failure, unknown Agency outcome, secret redaction, and correlation
between a CLI error and its internal event.

Additional tests cover event-volume limits, retention expiry, log rotation,
diagnostic timeout, monitoring-storage failure, and the guarantee that health
checks perform no external actions.

---

## Gate 3 — Backup and restore readiness

### Workstream 5 — Consistent database backup

#### Procedure

```text
check health → create a transactionally consistent backup through the
existing persistence authority → record metadata/checksum
→ open independently → run integrity/schema checks
→ mark VERIFIED or REJECTED
```

Use SQLite's supported online backup mechanism or an equivalent
transactionally consistent snapshot. A successful WAL checkpoint is not a
prerequisite when the selected backup method already guarantees consistency.
Write backup artifacts atomically and reject incomplete artifacts. Require both
`PRAGMA integrity_check` and application schema compatibility. Checksums are
integrity evidence, not proof of authenticity.

Metadata includes backup ID, source database identity, schema version, created
time, size, checksum, verification result, and runtime/tool version.

#### Acceptance

- Healthy database backup succeeds.
- WAL-backed data is present.
- Memory, calendar, preference, and Agency records survive verification.
- Checksum is stable until the backup changes.
- Missing/truncated backup is rejected.
- Backup failure does not corrupt live data.

### Workstream 6 — Restore and schema validation

The required default mode is `VERIFY_TO_ALTERNATE`. `REPLACE_LIVE` is an
explicit operator action only.

```text
select backup → verify checksum → open alternate target
→ validate schema/tables → integrity check → read-only verification kernel
→ compare expected records → report result
```

Acceptance proves valid alternate restore, live-database stability, corrupt
backup rejection, incompatible-schema rejection, restored memory/calendar
readability, and usable live state after restore failure.

Live database replacement is outside the default operational operation. Any
future replacement workflow requires explicit operator authorization, a
pre-restore backup, a verified target, and rollback evidence.

---

## Gate 4 — Restart, crash, and Agency recovery

### Workstream 7 — Restart and interrupted-write recovery

Test graceful restart, termination during ordinary writes, termination during
calendar proposal/mutation, termination during backup, SQLite WAL recovery,
temporary artifact cleanup, and provider unavailable/recovery transitions.

Inject failures at precise boundaries:

1. Before database commit.
2. Immediately after database commit.
3. After durable dispatch reservation.
4. During executor invocation.
5. After an external effect but before evidence persistence.
6. During backup creation.
7. During alternate restore verification.

Each scenario must terminate the process, or use an equivalent process-level
fault, and inspect persisted state from a fresh process. In-process exception
tests alone do not prove crash recovery.

Invariants:

- Committed records remain present.
- Partial transactions do not appear committed.
- Pending and cancelled changes remain truthful.
- Restart does not duplicate calendar events.
- Old screen/audio artifacts are not presented as current.
- Recovery status is recorded.

### Workstream 8 — Agency uncertainty reconciliation

An interrupted external action becomes `unknown`, never automatically
`failed` or `succeeded`. Unknown actions are not blindly retried. Restart
preserves unknown status and the user receives a safe reconciliation message.
Before a retry, Sandy must reconcile the previous effect where possible and
assess duplication risk. Safe repetition requires a new exact plan and
approval; otherwise the action remains blocked or requires a separately
authorized recovery procedure.

Acceptance includes executor crash before outcome, restart without a false
completion claim, no automatic retry, separately approved retry/compensation,
and idempotent local-calendar action/version checks.

---

## Gate 5 — Final operational acceptance

### Sign-off distinction

The final report separates:

1. **Technical validation** — mandatory local checks and tests passed.
2. **Operational sign-off** — the owner reviewed and approved the evidence.
3. **Production authorization** — a separate decision to deploy to production.

Codex may report technical validation without claiming owner sign-off or
production authorization.

### Workstream 9 — Runbook, evidence, and closure

Run the following in an isolated test data directory:

```text
1. Validate configuration and dependencies.
2. Start Sandy and record startup health.
3. Run memory/calendar/Agency smoke checks.
4. Create and verify a database backup.
5. Restore it to an alternate target.
6. Restart Sandy and verify persistence.
7. Run controlled failure/recovery tests.
8. Inspect failure reports and redaction results.
9. Reconcile PASS/BLOCKED/NOT_TESTED results.
10. Obtain explicit operational sign-off.
```

Final acceptance matrix:

| Requirement | Evidence | Status |
| --- | --- | --- |
| Deployment validation | Command and clean-start report | PASS/BLOCKED |
| Startup health | Diagnostics | PASS/BLOCKED |
| Component health | Health matrix | PASS/BLOCKED |
| Failure reporting | Structured event samples | PASS/BLOCKED |
| Backup | Verified metadata/checksum | PASS/BLOCKED |
| Alternate restore | Restore report/comparison | PASS/BLOCKED |
| Restart recovery | Before/after comparison | PASS/BLOCKED |
| Interrupted-write recovery | Recovery output | PASS/BLOCKED |
| Agency unknown outcome | Reconciliation evidence | PASS/BLOCKED |
| Sensitive-log audit | Redaction scan | PASS/BLOCKED |
| Full runbook | Reproducible command trail | PASS/BLOCKED |
| User sign-off | Named approval/date | PENDING/PASS |

## Required deliverables

- Operational validation command or script.
- Startup health report format.
- Component health matrix.
- Structured failure-event contract.
- Backup verification report.
- Alternate restore report.
- Restart/crash recovery report.
- Agency uncertainty reconciliation report.
- Sensitive-log audit output.
- Final operational acceptance matrix.
- Updated `../../phases/accepted-local/phase-6/EXIT.MD` with explicit sign-off fields.

## Definition of done

Operational readiness is complete only when all five gates have evidence, all
repository-achievable tests pass, no requirement is silently skipped, deferred
providers remain clearly marked, backup and restore are verified, restart and
interrupted-write behavior is tested, unknown Agency outcomes remain truthful,
logs pass redaction review, and the runbook can be repeated in an isolated data
directory.

The final status must be one of:

```text
OPERATIONAL READINESS VALIDATED
OPERATIONAL READINESS BLOCKED
OPERATIONAL READINESS PARTIALLY VALIDATED
```

No status implies that Sandy has been deployed to production or that deferred
Phase 4 native-provider requirements have passed.

## Approval-driven execution rule

Implementation proceeds one gate at a time:

```text
Gate 1 evidence → owner review → explicit approval
→ Gate 2 evidence → owner review → explicit approval
→ Gate 3 → Gate 4 → Gate 5
```

The next gate must not begin automatically after reporting the current gate.
