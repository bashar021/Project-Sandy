# Project Sandy — Stage F Gate 2 Final Evidence Audit

## Audit status

```text
Gate 2 technical status: PASS
Owner sign-off: PENDING
Gate 3: NOT_STARTED
```

This audit covers repository-achievable Gate 2 requirements only. It does not
activate providers, request OS permissions, deploy Sandy, or close deferred
Phase 4 native acceptance.

## 1. Storage, retention, and rotation

### Durable operational records

`PersistenceService.record_event()` stores allowlisted infrastructure events in
the existing SQLite `infrastructure_events` table through `SandyState`. The
write is one SQLite statement and therefore commits atomically through the
existing state connection. Write failure returns `False` and is intentionally
non-fatal to domain operations.

This table is authoritative infrastructure history, not a disposable log
file. It is not rotated or deleted by the Gate 2 diagnostic buffer. That avoids
deleting runtime, recovery, persistence, or other authoritative infrastructure
evidence. It is also isolated from Security, Agency, memory, calendar, and
domain tables; no diagnostic cleanup operation can delete those records.

### Bounded diagnostic records

`OperationalEventSink` provides the bounded, best-effort diagnostic view:

| Limit | Default | Ownership |
| --- | ---: | --- |
| In-memory event count | 500 | `OperationalEventSink` |
| In-memory event age | 86,400 seconds | `OperationalEventSink` |
| In-memory event bytes | 1,000,000 | `OperationalEventSink` |
| Sink-failure fallback count | 10 | `OperationalEventSink` |
| Metadata fields per event | 12 | `OperationalEventSink` |
| Metadata value length | 80 safe characters | `OperationalEventSink` |

There is no operational log file, so file rotation is inapplicable. Equivalent
bounded retention is provided by count, age, byte, metadata, and fallback
limits. Cleanup is protected by the sink lock. SQLite supplies atomic durable
event commits; a process crash can lose only an in-flight diagnostic write, not
partially rotate a file or alter authoritative records.

### Retention evidence

- `test_diagnostic_buffer_has_age_and_size_bounds_and_rejects_untrusted_labels`
- `test_allowlisted_event_schema_redacts_metadata_and_sink_failure_is_bounded`
- Existing persistence and backup/restore tests verify SQLite integrity and
  authoritative-table handling.

## 2. Probe lifecycle and saturation

`ProbeCoordinator` uses a bounded `ThreadPoolExecutor` with a maximum of four
workers, a maximum 30-second duration, per-key overlap protection, and no
background scheduling framework. A timeout sets the cooperative cancellation
event and reports `timed_out`; it never claims that the worker terminated.
Late completion remains outside the accepted result path. Unresolved timed-out
workers continue to occupy their bounded slot, preventing unbounded growth and
preventing a replacement probe from silently overlapping them.

Evidence:

- `test_probe_rejects_active_external_and_limits_overlap`
- `test_probe_saturation_late_completion_and_repeated_hung_attempts_are_bounded`
- `test_probe_success_is_bounded_and_read_only`

These tests use local events only. No sensor, subprocess, network, or external
provider is activated. The caller receives timeout control before the worker
finishes, so the main interaction path remains responsive.

## 3. Monitoring self-health

The sink now tracks whether its durable persistence path is degraded. A failed
`PersistenceService.record_event()` or thrown sink exception marks monitoring
`DEGRADED` and stores only a bounded fallback event. A later successful write
restores monitoring to `AVAILABLE`. The fallback never emits another event
through the failing sink, so failure reporting is non-recursive.

The kernel derives the monitoring observation from this self-health state; it
no longer reports `AVAILABLE` unconditionally. Persistence and Security remain
independent authorities, and sink degradation does not authorize, block, or
modify Agency outcomes.

Evidence:

- `test_monitoring_self_health_degrades_and_recovers_without_recursion`
- `test_allowlisted_event_schema_redacts_metadata_and_sink_failure_is_bounded`
- `test_operational_health_cli_is_read_only`

## 4. Privacy and output-path audit

The event path is allowlisted before persistence or fallback storage:

- event types and reason codes are allowlisted;
- component labels are bounded safe labels;
- caller-supplied correlation IDs are accepted only in the generated
  `corr-<hex>` form; invalid values are replaced with a local ID;
- metadata keys are allowlisted;
- metadata values containing credentials, private text, raw exceptions, model
  output, calendar content, transcript/OCR text, or oversized data are omitted;
- fallback stores the already-sanitized event;
- bootstrap output prints exception type and correlation ID only;
- CLI health output contains status summaries, not provider payloads;
- there is no rotated diagnostic file path.

Hostile-value coverage is parameterized for credentials/API keys, passwords,
private memory, calendar content, audio/transcript content, screen/OCR text,
raw model output, raw exception text, and oversized values.

Evidence:

- `test_hostile_diagnostic_values_never_reach_event_or_fallback`
- `test_diagnostic_buffer_has_age_and_size_bounds_and_rejects_untrusted_labels`
- `test_allowlisted_event_schema_redacts_metadata_and_sink_failure_is_bounded`
- Gate 1 startup-diagnostic tests for sanitized bootstrap failure output.

## 5. Requirement-to-test traceability

| ID | Requirement | Implementation | Evidence | Status | Limitation |
| --- | --- | --- | --- | --- | --- |
| G2-01 | Structured allowlisted events | `operations/observability.py`, `PersistenceService.record_event` | allowlist and persistence tests | PASS | Durable history is intentionally not rotated. |
| G2-02 | Non-recursive sink failure | `OperationalEventSink._persist_best_effort` | fallback/self-health tests | PASS | Fallback is process-local and bounded. |
| G2-03 | Freshness and provenance | `HealthObservation`, `HealthRegistry` | stale observation test | PASS | Clock source is the local trusted process clock. |
| G2-04 | Probe deadline/cancellation/no overlap | `ProbeCoordinator` | timeout, saturation, late-completion tests | PASS | Cooperative cancellation cannot prove hostile worker termination. |
| G2-05 | Probe safety | `ProbeKind`, coordinator rejection | active-external rejection test | PASS | Real provider acceptance remains outside Gate 2. |
| G2-06 | Monitoring self-health | sink health plus kernel health projection | degradation/recovery test | PASS | Recovery requires a subsequent successful diagnostic write. |
| G2-07 | Retention/resource bounds | sink count/age/byte/fallback limits | bounds and saturation tests | PASS | SQLite authoritative infrastructure history is preserved. |
| G2-08 | Privacy by construction | metadata/event/correlation validation | hostile-input matrix | PASS | Redaction is omission, not content recovery. |
| G2-09 | Correlation is not authority | local correlation generator and validation | correlation test plus Agency suite | PASS | Correlation remains diagnostic only. |
| G2-10 | Read-only health reporting | CLI phase4 health route and kernel snapshot | CLI health test | PASS | It reports local state and does not initialize missing state. |
| G2-11 | Security/Agency isolation | existing Security/Agency authorities unchanged | 203 boundary tests | PASS | External unknown effects remain governed by Agency reconciliation. |
| G2-12 | Bootstrap diagnostics | CLI startup guard and Gate 1 diagnostics | operational doctor/startup tests | PASS | It is non-authoritative when persistence is unavailable. |
| G2-13 | Acceptance-status separation | runtime enum versus evidence statuses | health/evidence inspection | PASS | Phase 4 live statuses remain externally deferred. |

## 6. Test results

### Final architectural checks

#### Durable event growth — PASS

Gate 2 health events enter the durable path only through
`OperationalEventSink._persist_best_effort()` → `PersistenceService.record_event()`.
The two Gate 2 producers are `HealthRegistry.observe()` during kernel startup
health collection and `ProbeCoordinator.run()` for bounded local/passive
probes. Stable repeated `health_check` events remain in the bounded diagnostic
buffer but only the first observation and state/severity transitions are
written to authoritative `infrastructure_events`. Startup, recovery, backup,
restore, and integrity events are explicit lifecycle events owned by
`PersistenceService`, not routine probes.

The authoritative table is preserved and never destructively rotated by Gate 2.
The capacity safeguard is at the emission boundary: routine stable probes do
not create repeated durable rows, while first failures and transitions remain
recorded. The bounded in-memory diagnostic limits are documented above.

Evidence: `test_routine_health_checks_persist_first_state_and_transitions_only`.

#### Correlation ID provenance — PASS

`OperationalEventSink.issue_correlation_id()` is the trusted issuance point.
Issued IDs are retained in a bounded internal registry for propagation.
`emit()` rejects caller-provided values unless the ID was issued by that sink;
matching `corr-<hex>` syntax alone is insufficient. `HealthRegistry` propagates
only an issued ID or obtains a new one. Correlation IDs remain diagnostic
references and are not Security principals, approvals, capability IDs, or
authorization tokens.

Evidence: `test_matching_but_unissued_correlation_cannot_impersonate_internal_id`.

Focused Gate 2, Gate 1, and CLI health tests:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_gate2_observability.py \
  tests/unit/test_operational_doctor.py \
  tests/integration/test_local_calendar_cli_acceptance.py
27 passed
```

Security and Agency boundary suite:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/security \
  tests/integration/test_agency_integration.py \
  tests/unit/test_controlled_agency_intelligence_stage8.py \
  tests/unit/test_phase6_stages1_2.py \
  tests/unit/test_phase6_stages3_4.py \
  tests/unit/test_phase6_stages5_6.py \
  tests/unit/test_phase6_stages7_8.py
203 passed
```

Final post-fix full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
1033 passed, 8 skipped in 114.85s
```

## 7. Skipped tests and remaining blockers

The repository's eight skips remain outside Gate 2:

- Four Phase 4 live native-provider tests require `SANDY_LIVE_ACCEPTANCE=1`.
- Two live model tests require `SANDY_LIVE_MODEL_TESTS=1`.
- One live Gemini test additionally requires `GEMINI_API_KEY`.
- One further live model test requires `SANDY_LIVE_MODEL_TESTS=1`.

They are not counted as passed. Phase 4 screen, microphone, location, and
Windows native acceptance remain `EXTERNALLY_DEFERRED`; they are not Gate 2
health failures.

## 8. Recommendation

Gate 2 is technically ready for owner sign-off. Do not begin Gate 3 or infer production
readiness from this audit. Owner approval, deployment review, and the deferred
Phase 4 hardware evidence remain separate decisions.
