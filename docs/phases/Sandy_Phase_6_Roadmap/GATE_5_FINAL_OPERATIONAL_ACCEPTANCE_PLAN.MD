# Project Sandy — Stage F Gate 5
# Final Operational Acceptance Plan

**Status:** `PLANNING ONLY — NOT_STARTED`
**Gate 4:** `OFFICIALLY CLOSED — OWNER APPROVED 2026-10-09`
**Gate 5 owner approval:** `PENDING`
**Production authorization:** `NOT_AUTHORIZED`

This document defines the final operational acceptance gate. It does not
deploy Sandy, activate external providers, replace the live database, or grant
Agency execution authority. Technical PASS, operational owner approval, and
production authorization remain separate decisions.

## 1. Objective

Gate 5 must prove that the implemented Sandy release can be operated safely in
an isolated deployment-like environment with repeatable startup, health
diagnostics, backup/restore verification, restart recovery, failure reporting,
privacy protection, and an explicit handoff decision.

At completion, the evidence must answer:

1. Can a clean environment be validated before startup?
2. Does Sandy start only when essential Security and persistence state is valid?
3. Are health and diagnostic results fresh, bounded, sanitized, and actionable?
4. Can local state be backed up and verified to an alternate target?
5. Does restart preserve durable state without replaying unknown Agency work?
6. Are failures classified truthfully as PASS, FAIL, BLOCKED,
   NOT_TESTED, or EXTERNALLY_DEFERRED?
7. Has the owner explicitly approved operational readiness?
8. Has production deployment separately been authorized?

## 2. Preserved architecture

| Concern | Existing authority | Gate 5 responsibility |
| --- | --- | --- |
| Configuration/startup | `SandyConfig`, `SandyKernel`, `sandy_doctor.py` | Validate without bypassing startup guards |
| Persistence | `SandyState`, `PersistenceService` | Integrity, backup, alternate verification, restart evidence |
| Security | `SecurityService` | Remains the sole authorization authority |
| Agency | `AgencyService`, Phase 6 services | No replay or automatic external action |
| Health/diagnostics | Gate 2 observability services | Sanitized operational reporting |
| Calendar | Local Sandy calendar | Durable identity/version checks |
| Phase 4 providers | Existing provider boundaries | Deferred providers remain deferred |
| Evidence | Gate 5 runbook and acceptance matrix | No undocumented PASS claims |

No second persistence store, execution authority, scheduler, provider router,
or production deployment mechanism may be introduced by Gate 5.

## 3. Gate 5 workstreams

### Workstream 1 — Deployment and configuration validation

Validate a clean isolated data root, Python/runtime dependencies, importability,
configuration, permission policy, model profile, filesystem suitability, and
schema compatibility.

Required checks:

- Read-only `sandy_doctor.py` execution.
- Valid writable local data root.
- Symlink/network/removable-root rejection.
- Required module import checks.
- Configuration provenance and secret redaction.
- Explicit distinction between configured, available, deferred, and failed
  providers.
- No initialization side effect from `doctor`.

Evidence: doctor JSON, environment manifest, configuration redaction report,
and failure-path tests.

### Workstream 2 — Startup, shutdown, and readiness

Verify clean start, clean shutdown, interrupted startup, runtime ownership,
Security validation, recovery barrier, and readiness publication.

Acceptance:

- Essential Security or persistence failure blocks mutation.
- `RECOVERING` cannot dispatch or mutate.
- `READY` is published only after required reconciliation.
- Concurrent startup has one owner.
- Shutdown records the correct durable state.
- Process crash releases ownership and next startup recovers safely.

Evidence: startup diagnostics, shutdown diagnostics, subprocess ownership tests,
and Gate 4 recovery references.

### Workstream 3 — Health and observability

Verify operational health independently from technical acceptance status.

Acceptance:

- Health probes are passive or bounded local checks.
- Probe deadlines and cancellation are bounded.
- Hung probes do not accumulate indefinitely.
- Monitoring degradation does not weaken Security or persistence failures.
- Operational events use allowlisted fields and safe reason codes.
- Raw model output, private memory, transcripts, provider payloads, and secrets
  are excluded.
- Correlation IDs are trusted internal identifiers, not authorization tokens.
- Failure, escalation, recovery, and startup transitions remain observable.

Evidence: health matrix, privacy scan, saturation tests, retention checks, and
sanitized event samples.

### Workstream 4 — Backup and alternate recovery

Run the local Gate 3 recovery procedure in an isolated root.

Acceptance:

- Backup artifact is checksum and manifest validated.
- Publication and registration state reconcile safely.
- Corrupt, incompatible, incomplete, or unregistered artifacts are rejected.
- `VERIFY_TO_ALTERNATE` is side-effect-free.
- Required SQLite/domain tables are compared.
- Last-good verified artifact remains selectable.
- Live database replacement is not performed.
- External account, provider, OS permission, and active-session limitations are
  explicitly reported.

Evidence: backup manifest, validation report, alternate verification report,
recovery coverage inventory, and Gate 3 closure references.

### Workstream 5 — Restart and Agency recovery

Re-run the Gate 4 evidence package and verify the release has not regressed.

Acceptance:

- 20 local subprocess crash tests pass.
- 100-cycle restart harness passes with bounded resource measurements.
- Unknown external effects remain `UNKNOWN`.
- No automatic retry, replay, or compensation occurs.
- Calendar event identity remains stable after interruption.
- Runtime-generation fencing rejects stale writes.
- Phase 4 deferred providers do not activate during recovery.

Evidence: Gate 4 acceptance, subprocess node results, harness JSON, and full
regression output.

### Workstream 6 — Failure reporting and privacy

Exercise representative failures without exposing sensitive content.

Required scenarios:

- Missing or invalid configuration.
- Database integrity failure.
- Security initialization failure.
- Lock contention.
- Backup disk-space failure.
- Corrupt backup.
- Provider unavailable/revoked/stale state.
- Model timeout or unavailable provider.
- Unknown Agency outcome.
- Monitoring sink failure.

For each scenario record the status, safe reason code, correlation ID, affected
capability, recovery action, and whether the failure is actionable by an
operator. Never claim external success without authoritative evidence.

### Workstream 7 — Operational runbook rehearsal

Execute the complete runbook from a clean local root:

```text
1. Prepare isolated data root.
2. Run read-only doctor.
3. Start Sandy and capture diagnostics.
4. Run safe memory, calendar, and Agency boundary checks.
5. Create and validate a local backup.
6. Verify to an alternate target.
7. Perform clean shutdown and restart.
8. Run controlled crash/recovery checks.
9. Inspect sanitized failure and health evidence.
10. Reconcile the acceptance matrix.
11. Obtain owner operational sign-off.
12. Treat production authorization as a separate decision.
```

### Workstream 8 — Final acceptance and handoff

Produce the final evidence package, list every deferred dependency, confirm
that Gate 1–4 evidence remains intact, and obtain two separate decisions:

1. Operational acceptance of the tested release.
2. Production deployment authorization.

Neither decision is inferred from test success.

## 4. Implementation sequence

Gate 5 will use four approval checkpoints:

| Checkpoint | Scope | Exit condition |
| --- | --- | --- |
| A | Environment and startup rehearsal | Deployment, configuration, and readiness evidence complete |
| B | Health, diagnostics, and failure reporting | Health/privacy/resource evidence complete |
| C | Backup, restart, and recovery rehearsal | Gate 3/4 non-regression and runbook evidence complete |
| D | Final operational acceptance | Matrix reviewed; owner sign-off recorded separately |

No checkpoint authorizes production by itself.

## 5. Acceptance matrix

| Requirement | Status | Evidence | Owner sign-off |
| --- | --- | --- | --- |
| Deployment/configuration validation | `NOT_TESTED` | Doctor and environment report | `PENDING` |
| Startup/shutdown readiness | `NOT_TESTED` | Startup and shutdown report | `PENDING` |
| Health and observability | `NOT_TESTED` | Health/privacy/resource report | `PENDING` |
| Backup creation and validation | `NOT_TESTED` | Gate 3 rehearsal report | `PENDING` |
| Alternate verification | `NOT_TESTED` | Side-effect-free comparison report | `PENDING` |
| Restart recovery | `NOT_TESTED` | Gate 4 rerun and harness | `PENDING` |
| Agency unknown-outcome handling | `NOT_TESTED` | No-replay evidence | `PENDING` |
| Failure reporting | `NOT_TESTED` | Sanitized failure matrix | `PENDING` |
| Privacy/redaction audit | `NOT_TESTED` | Scan output | `PENDING` |
| Deferred Phase 4 native providers | `EXTERNALLY_DEFERRED` | Existing Phase 4 records | `PENDING` |
| Windows-native validation | `EXTERNALLY_DEFERRED` | No Windows evidence yet | `PENDING` |
| Physical power-loss behavior | `NOT_TESTED` | Hardware test not available | `PENDING` |
| Operational owner acceptance | `NOT_TESTED` | Named approval/date required | `PENDING` |
| Production authorization | `NOT_AUTHORIZED` | Separate explicit decision | `PENDING` |

## 6. Required deliverables

- `GATE_5_RUNBOOK.MD`
- `GATE_5_ACCEPTANCE.MD`
- Deployment/configuration evidence.
- Startup/shutdown evidence.
- Health and observability evidence.
- Backup/alternate verification evidence.
- Restart/Agency recovery evidence.
- Failure-reporting and privacy audit.
- Deferred dependency register.
- Final operational acceptance matrix.
- Updated `EXIT.MD` with separate owner and production decisions.

## 7. Explicit exclusions

Gate 5 does not automatically authorize:

- Production deployment.
- Live database replacement.
- External email, calendar, payment, or messaging actions.
- Live Phase 4 native sensors.
- Windows-native acceptance without Windows-host evidence.
- Physical power-loss claims.
- Agency replay or automatic compensation.

## 8. Definition of done

Gate 5 is technically ready only when every repository-achievable requirement
has a named executed test or evidence artifact, every external dependency is
classified honestly, the complete runbook is reproducible, and no owner or
production decision is inferred.

Final classifications are limited to:

```text
PASS
FAIL
BLOCKED
NOT_TESTED
EXTERNALLY_DEFERRED
```
