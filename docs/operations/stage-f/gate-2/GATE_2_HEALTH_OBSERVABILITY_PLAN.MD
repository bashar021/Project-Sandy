# Project Sandy — Stage F Gate 2
# Health and Observability Plan

## Status

```text
Gate 1: TECHNICAL VALIDATION — PASS
Gate 2: PLAN READY FOR REVIEW
Gate 2 implementation: NOT_STARTED
Owner approval: PENDING
```

This document is a plan only. It does not authorize implementation, provider
activation, external actions, or production deployment.

## Objective

Make Sandy's operational state visible, bounded, safe, and actionable without
creating a second persistence, authorization, monitoring, or execution system.

Gate 2 must allow an operator to answer:

- Is Sandy's persistence healthy?
- Is the configured model available or unavailable?
- Which providers are available, degraded, permission-blocked, or deferred?
- Is Sandy recovering from a previous interruption?
- Did an operation fail, and where can its safe diagnostic be correlated?
- Is monitoring itself healthy and within its resource limits?

## Scope

### Included

- Component health contracts.
- Startup and on-demand health reporting.
- Structured operational events.
- Correlation IDs and runtime IDs.
- Severity and failure categories.
- Bounded event retention.
- Event-volume limits.
- Diagnostic timeouts.
- Log rotation/cleanup.
- Sensitive-data redaction.
- Monitoring-storage failure behavior.
- Security and persistence failure boundaries.
- Automated tests and Gate 2 evidence.

### Excluded

- Production deployment.
- External monitoring SaaS or cloud logging.
- New screen, microphone, location, vision, or physical providers.
- Email, messaging, or external calendar integrations.
- Autonomous remediation or retries.
- A second Agency, Security, persistence, or executor authority.

## Existing authority boundaries

The implementation must reuse:

| Concern | Existing authority | Gate 2 use |
| --- | --- | --- |
| Database state | `SandyState` | Store/retrieve bounded operational records only. |
| Persistence/recovery | `PersistenceService` | Runtime, integrity, recovery, and backup facts. |
| Authorization | `SecurityService` | No health event may grant permission. |
| Actions/outcomes | `AgencyService` | Observe action state; never execute from monitoring. |
| Runtime identity | Existing runtime/persistence records | Correlate events to a Sandy process. |
| Provider status | Existing provider/adapters | Report actual state or deferred status. |

Health and observability are read-only with respect to external systems.

## Health model

### Status vocabulary

Every component must use one of these statuses:

```text
AVAILABLE
DEGRADED
UNAVAILABLE
PERMISSION_REQUIRED
RECOVERY_REQUIRED
UNKNOWN
```

The status must not be inferred from the model. It must come from a service,
provider, persistence check, or explicitly recorded lifecycle state.

### Health record

Each health result should contain:

```text
component
status
checked_at
runtime_id
dependency_status
safe_reason
diagnostic_correlation_id
```

The record must not include private message bodies, durable-memory content,
audio, screenshots, OCR text, credentials, or unrestricted action parameters.

### Required components

Gate 2 must report at least:

1. Persistence/database.
2. Schema/migration state.
3. Runtime/recovery state.
4. Model provider.
5. Local calendar.
6. Filesystem capability.
7. Agency and executor registry.
8. Screen provider.
9. Audio provider.
10. Location provider.
11. Monitoring subsystem itself.

Deferred native providers must report `EXTERNALLY_DEFERRED` in acceptance
reports when live acceptance is not available. They must not be reported as
`AVAILABLE` from a fake or boundary-only implementation.

## Essential failure boundaries

Monitoring degradation must not weaken core safety:

- Persistence integrity failure blocks affected persistence-dependent work.
- Schema failure blocks normal startup or affected operations.
- Security initialization failure blocks authorized operations.
- Agency registry inconsistency blocks the affected action capability.
- A monitoring write failure does not grant permission or authorize execution.
- A health check never calls an executor or sends an external request.
- Optional provider failure leaves unrelated local capabilities usable.

The report must distinguish:

```text
core operation blocked
optional provider unavailable
monitoring degraded
external acceptance deferred
```

## Structured operational events

### Event shape

```json
{
  "event_id": "ops-event-...",
  "timestamp": "2026-10-08T12:00:00+00:00",
  "runtime_id": "runtime-...",
  "component": "persistence",
  "event_type": "database_integrity_check",
  "severity": "warning",
  "status": "degraded",
  "correlation_id": "corr-...",
  "safe_reason": "Database integrity check reported a recoverable warning"
}
```

### Event categories

Use a bounded category set:

```text
startup
shutdown
health_check
configuration_error
dependency_unavailable
database_error
schema_error
provider_unavailable
permission_denied
timeout
recovery_required
unknown_external_effect
monitoring_error
```

### Severity

```text
INFO | WARNING | ERROR | CRITICAL
```

Severity must describe operational impact, not user importance. A provider
permission denial is normally `WARNING`; database integrity failure may be
`CRITICAL` for persistence-dependent operations.

### Correlation

Every user-visible operational failure must expose a safe correlation ID. The
internal event may contain a component-specific diagnostic reference, but the
CLI must not print stack traces, credentials, or private payloads.

## Monitoring limits and failure behavior

### Retention

Define bounded defaults for:

- Maximum operational events retained.
- Maximum age of events.
- Maximum size of an event payload.
- Maximum size of the operational log file.
- Number of rotated files.

Retention must be deterministic and must never delete authoritative memories,
calendar events, Agency outcomes, or security records. Only operational
diagnostics may be rotated by this subsystem.

### Event volume

Use bounded emission behavior:

- Deduplicate repeated identical health failures within a time window.
- Rate-limit provider and monitoring warnings.
- Preserve the first failure and a bounded recovery event.
- Record dropped-event counters without allowing unbounded growth.

### Diagnostic timeouts

Each health probe has a finite timeout. A hung optional provider becomes
`UNKNOWN`, `UNAVAILABLE`, or `DEGRADED` according to its contract. It must not
block Sandy's main interaction loop indefinitely.

### Monitoring failure

If the event sink or monitoring storage fails:

1. Keep core Sandy running where safe.
2. Mark monitoring as `DEGRADED`.
3. Emit one bounded fallback diagnostic to the local process output.
4. Do not retry without a bounded limit.
5. Do not authorize, execute, or approve any action because monitoring failed.

## Privacy and redaction design

Before an event is persisted or printed, redact:

- API keys and access tokens.
- Passwords and authorization headers.
- Full memory text.
- Full conversation text.
- Audio or transcription payloads.
- Screenshot/image data and OCR text.
- Calendar descriptions, participants, and private locations.
- Full external action parameters when sensitive.

Tests must use deliberately hostile sample values and verify that none appear
in serialized events, rotated logs, CLI diagnostics, or failure reports.

## Health reporting surfaces

Gate 2 should expose two bounded surfaces:

### Startup report

Printed once after essential initialization, containing safe component status,
runtime identity, schema state, recovery state, model configuration status,
local calendar state, Agency state, and deferred provider states.

### On-demand operational report

Available to an operator through a deterministic local command or diagnostic
entry point. It must be read-only and must not initialize missing state or
perform external actions.

## Implementation sequence

### Step 1 — Reconcile contracts

- Inspect existing persistence events and health structures.
- Reuse existing runtime/recovery records.
- Identify duplicate event or health models and avoid adding parallel ones.
- Define the minimal additive fields required.

### Step 2 — Implement health aggregation

- Add component-scoped health collection.
- Add explicit optional/deferred provider status.
- Ensure essential Security/Persistence failures remain blocking.
- Add bounded probe timeouts.

### Step 3 — Implement operational event boundaries

- Normalize event shape and categories.
- Add correlation IDs.
- Apply redaction before persistence/output.
- Add retention and event-volume limits.

### Step 4 — Implement safe reporting

- Add or extend the read-only operational report command.
- Ensure monitoring failure degrades safely.
- Ensure reports never execute actions or request permissions.

### Step 5 — Add focused tests and evidence

- Run unit, integration, security, and CLI health tests.
- Verify redaction and bounded behavior.
- Verify no external action is triggered.
- Produce the Gate 2 evidence report.

## Test matrix

| Scenario | Expected technical status |
| --- | --- |
| All local components healthy | PASS |
| Optional screen provider unavailable | PASS with provider `UNAVAILABLE` or `EXTERNALLY_DEFERRED` |
| Model timeout | PASS with model `DEGRADED` and bounded event |
| Database integrity failure | BLOCKED for persistence-dependent work |
| Schema mismatch | BLOCKED for affected startup/operations |
| Security initialization failure | BLOCKED for authorized operations |
| Agency executor missing | BLOCKED for affected capability only |
| Monitoring storage unavailable | PASS/DEGRADED if core remains safe |
| Event payload too large | PASS with redaction/truncation or bounded rejection |
| Event volume limit reached | PASS with bounded drop counter |
| Retention threshold reached | PASS after operational-only rotation |
| Diagnostic probe hangs | PASS with timeout and degraded status |
| Secret/private-data redaction test | PASS only when no secret survives |
| Health report invoked | PASS with no external side effect |
| Repeated identical provider failure | PASS with rate-limited events |

## Acceptance evidence

The Gate 2 evidence report must contain:

- Files changed.
- Health contract and component matrix.
- Event schema and category list.
- Retention/rotation configuration.
- Probe timeout configuration.
- Redaction test output.
- Monitoring-failure output.
- Security/persistence blocking output.
- No-external-action test output.
- Focused test command and exact result.
- Full regression command and exact result.
- Skipped-test reconciliation.

Use only these technical statuses:

```text
PASS
FAIL
BLOCKED
NOT_TESTED
EXTERNALLY_DEFERRED
```

Track owner sign-off in a separate column. Passing tests must not be treated as
owner approval or production authorization.

## Gate 2 completion criteria

Gate 2 can receive technical `PASS` only when:

1. Every required component has a truthful health state.
2. Essential Security and persistence failures block affected work.
3. Optional provider failures remain isolated.
4. Events are structured, correlated, bounded, and redacted.
5. Monitoring failure degrades safely.
6. Diagnostic probes are time-bounded.
7. Retention and rotation cannot delete authoritative data.
8. Health reporting performs no external actions.
9. Focused and full regression tests pass.
10. Evidence is documented for owner review.

After implementation, stop and report Gate 2 evidence. Do not begin Gate 3
without explicit owner approval.

---

## Architecture remediation review

This section incorporates the Stage F Gate 2 architecture review. It is a
design correction, not an implementation report.

### Existing behavior verified from the repository

The following behavior already exists and must be reused:

- `PersistenceService.check_integrity()` performs SQLite integrity checks,
  foreign-key checks, infrastructure-table checks, schema-version checks, and
  records a bounded summary through the existing persistence event path.
- `PersistenceService.record_event()` accepts only the existing infrastructure
  event vocabulary and intentionally swallows event-write failures so an
  operational event cannot crash early initialization or a domain operation.
- `PersistenceService.begin_runtime()` detects a previous active runtime,
  records interruption/recovery state, and creates a new runtime identity.
- `SandyKernel.start()` blocks on failed database integrity and existing
  Security/Persistence initialization exceptions.
- `AgencyService` owns capabilities, approvals, dispatch, outcomes, and
  unknown-effect state. Operational events must not replace those records.
- Existing provider implementations have bounded behavior in selected areas;
  for example, the macOS digital observation subprocess uses a finite timeout.
- The Gate 1 doctor is read-only and reports technical statuses separately from
  operational health and owner sign-off.

The repository does not yet provide a complete Gate 2 health aggregator,
allowlisted operational-event contract, event retention/rotation policy,
generic probe scheduler, trusted operational correlation contract, or
bootstrap-safe diagnostic sink. Those are proposed Gate 2 changes.

## Required corrections and ownership matrix

| # | Affected plan section | Existing owner | Proposed contract/behavior | Required deterministic tests | Security/compatibility implication |
| --- | --- | --- | --- | --- | --- |
| 1 | Structured events; monitoring failure | `PersistenceService.record_event()` | Add a best-effort operational path that cannot recursively call itself when its sink fails. Use a bounded sanitized process fallback only; never create a second authoritative store. Separate operational writes from Security, Agency, and domain transactions. | Sink unavailable; sink raises while reporting its own failure; database locked; fallback emitted once and bounded; domain transaction still preserves its own authority. | A monitoring failure cannot authorize, roll back, or corrupt an Agency/Security transaction. Existing swallowed-write behavior is preserved and made explicit. |
| 2 | Diagnostic timeouts; implementation sequence | New Gate 2 probe coordinator owned by operations layer, using provider-owned passive checks | Every probe has a deadline, cancellation token, bounded worker slot, and terminal result. A timeout is not treated as confirmed process/provider termination. Do not start a new probe while the prior instance is still unresolved. | Hanging probe; cancellation before start; cancellation during probe; timeout with late completion; repeated scheduling; worker saturation; late result rejected. | Prevents thread/task accumulation and false availability. No probe cancellation may weaken active capture/session cancellation authority. |
| 3 | Privacy/redaction | Operations layer before `PersistenceService.record_event()` | Define an allowlisted event schema and safe reason-code enum. Accept only bounded metadata fields. Raw model output, private context, provider payloads, credentials, and raw exceptions are prohibited; redaction remains defense in depth. | Hostile secrets/private strings in every rejected field; oversized values; raw exception; model output; screenshot/audio/calendar payload; serialized event inspection. | Prevents privacy leakage by construction rather than relying on regex redaction. Existing infrastructure event consumers must receive compatible summaries. |
| 4 | Probe safety; health surfaces | Operations layer plus existing provider/adapters | Classify probes as `PASSIVE`, `BOUNDED_LOCAL`, or `ACTIVE_EXTERNAL`. Gate 2 defaults to passive and safe local checks. No sensors, OS permission prompts, Agency dispatch, or unauthorized external request is allowed. | Probe classification enforcement; active probe rejected by default; no executor invocation; no permission request; no subprocess/network call for passive probes. | Keeps observability from becoming an execution or acquisition authority. |
| 5 | Health record and freshness | Existing provider observations plus operations layer | Every health observation carries observed time, source/provider, provenance, and a freshness deadline. Expired evidence becomes stale/unknown and cannot be reported as current `AVAILABLE`. | Fresh observation accepted; boundary expiry; stale observation; clock skew policy; provider restart requires a new observation. | Prevents stale provider health from authorizing or presenting unavailable capabilities as current. |
| 6 | Health model; acceptance statuses | Operations layer and evidence report | Operational health values remain `AVAILABLE`, `DEGRADED`, `UNAVAILABLE`, `PERMISSION_REQUIRED`, `RECOVERY_REQUIRED`, `UNKNOWN`. `EXTERNALLY_DEFERRED` is only a technical acceptance/evidence status, never a runtime health value. | Serialization rejects `EXTERNALLY_DEFERRED` as an operational health state; evidence matrix can still use it; CLI distinguishes deferred from unavailable. | Prevents deferred validation from being confused with live runtime availability. |
| 7 | Retention, rotation, event integrity | `PersistenceService` for authoritative infrastructure events; operations layer for bounded diagnostics | Preserve first failure, important transitions, recovery, and terminal events despite rate limits. Use atomic append/rotation, concurrent-cleanup locking, bounded retention, and cleanup only for operational diagnostics. Never delete Security, Agency, memory, calendar, or authoritative infrastructure records. | Concurrent writers/cleanup; crash during append; crash during rotation; first-failure preservation; recovery preservation; authoritative-table protection; retention boundary. | Protects audit meaning while preventing diagnostic storage exhaustion. |
| 8 | Startup diagnostics | `SandyKernel.start()`, `PersistenceService`, `SecurityService` | Add a sanitized bootstrap diagnostic path that can report essential initialization failure before normal operational persistence is available. It must be bounded and non-authoritative. | Failure before database schema; failure during persistence initialization; Security initialization failure; bootstrap output redaction; no recursive sink call. | Operators receive actionable failure evidence without pretending the failed runtime is healthy or writing through an unavailable authority. |
| 9 | Correlation | Operations layer and existing runtime/interaction correlation sources | Create correlation IDs using a trusted local runtime generator. Propagate them across startup, probe, failure, and recovery events. Correlation IDs are references only and never tokens, principals, approvals, or capability grants. | Untrusted supplied correlation ignored; propagation across probe lifecycle; uniqueness; restart behavior; attempted authorization using correlation rejected. | Prevents confused-deputy behavior and keeps diagnostic identity separate from Security authority. |
| 10 | Resource limits | Operations layer configuration, bounded probe coordinator, `SandyConfig` | Bound concurrent probes, frequency, duration, event payload size, retained event count, rotated files, and fallback emissions. Configuration has safe ceilings and invalid values fail closed. | Concurrency cap; frequency cap; payload truncation/rejection; retention cap; invalid ceiling; fallback storm suppression; no unbounded worker creation. | Prevents denial of service through health checks or provider failures. |
| 11 | Agency authority | `AgencyService` and existing outcome store | Observability may reference Agency action/outcome state but cannot mutate, replace, approve, execute, or reconcile it. Unknown external effects stay unknown until the existing Agency reconciliation mechanism changes them. | Event sink failure during Agency transaction; observer attempts mutation; unknown outcome remains unchanged; no executor called by health report. | Preserves Agency as the sole action/outcome authority and prevents monitoring from becoming an execution path. |

## Revised Gate 2 implementation sequence

1. **Contract reconciliation:** inspect existing infrastructure events,
   runtime/recovery records, Security events, and Agency outcomes; define
   additive contracts only.
2. **Allowlisted event contract:** add safe reason codes, bounded metadata,
   schema validation, redaction defense, and trusted correlation creation.
3. **Failure-safe event sink:** isolate best-effort operational diagnostics,
   prevent recursive fallback, and add bootstrap diagnostics.
4. **Probe coordinator:** add passive/bounded-local classification, deadlines,
   cancellation, freshness, worker caps, and no-overlap behavior.
5. **Health aggregation:** collect component health without executing actions or
   activating sensors; keep operational status separate from acceptance status.
6. **Retention and integrity:** implement atomic append/rotation, bounded
   cleanup, transition preservation, and concurrent cleanup protection.
7. **Deterministic tests:** run the matrix below, focused security tests, and
   full regression.
8. **Evidence report:** document files, results, skipped tests, external
   dependencies, and owner sign-off as a separate pending field.

## Revised deterministic test matrix

### Persistence and sink isolation

- Operational sink unavailable during normal domain write.
- Sink unavailable while reporting sink failure.
- Database lock during diagnostic write.
- Bootstrap failure before infrastructure tables exist.
- Security initialization failure with sanitized output.
- Agency outcome remains unchanged when diagnostics fail.

### Probe lifecycle

- Passive probe succeeds within deadline.
- Bounded-local probe times out.
- Cancellation before start and during execution.
- Late completion after timeout is ignored.
- Repeated scheduling does not overlap unresolved probes.
- Worker/concurrency ceiling is enforced.
- Timeout is reported as timeout, not confirmed termination.

### Privacy and correlation

- Raw model output rejected.
- Private memory/context rejected.
- Provider payload and credentials rejected.
- Oversized field rejected or bounded safely.
- Correlation IDs are generated locally and propagated.
- Caller-provided correlation cannot authorize anything.

### Freshness and status separation

- Fresh provider observation reports current availability.
- Expired observation becomes stale/unknown.
- `EXTERNALLY_DEFERRED` is accepted in evidence only.
- Deferred provider is not operationally `AVAILABLE`.

### Retention and resource limits

- First failure and recovery transition survive rate limiting.
- Concurrent append/rotation remains valid JSON/records.
- Crash during rotation leaves either old or new complete artifact.
- Authoritative Security, Agency, memory, calendar, and infrastructure records
  are never removed by diagnostic cleanup.
- Event count, payload size, worker count, and fallback output remain bounded.

## Status and evidence rules

Technical acceptance uses only:

```text
PASS | FAIL | BLOCKED | NOT_TESTED | EXTERNALLY_DEFERRED
```

Operational health uses only the runtime health vocabulary defined above.
`EXTERNALLY_DEFERRED` must never be serialized as operational health.
Owner sign-off and production authorization remain separate fields and are not
inferred from passing tests.

## External dependencies still deferred

The following remain outside Gate 2 repository validation:

- Live macOS screen permission/revocation acceptance.
- Live microphone and location acceptance.
- Windows native provider build and hardware validation.
- External email/calendar account integrations.
- Cloud monitoring or notification services.

No Gate 2 implementation may mark those requirements as passed.

## Architectural decision summary

The recommended design is additive and preserves Sandy's authority model:

- `PersistenceService` remains authoritative for infrastructure state and
  important lifecycle events.
- A bounded operations layer owns health aggregation, probe scheduling, safe
  event shaping, freshness, and diagnostic retention.
- `SecurityService` remains the only authorization authority.
- `AgencyService` remains the only action/outcome authority.
- Best-effort diagnostics may fail without recursively logging or changing
  domain outcomes.
- Privacy is enforced first through an allowlist and safe reason codes, with
  redaction as a secondary safeguard.
- Probe execution is passive by default and never activates sensors or
  dispatches actions.
- Technical status, runtime health, owner sign-off, and production
  authorization remain distinct.

Gate 2 remains `PLAN REVISED — IMPLEMENTATION NOT_STARTED`. Stop for explicit
approval before implementing it. Gate 3 must not begin automatically.
