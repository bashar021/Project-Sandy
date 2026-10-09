# Stage F — Gate 2 Health and Observability Evidence

## Status

```text
Gate 1 technical acceptance: PASS
Gate 2 technical acceptance: PASS
Gate 2 owner sign-off: PENDING
Gate 3: NOT_STARTED
```

Technical status uses only `PASS`, `FAIL`, `BLOCKED`, `NOT_TESTED`, and
`EXTERNALLY_DEFERRED`. Runtime health uses a separate vocabulary and never
uses `EXTERNALLY_DEFERRED`.

## Files changed

- `src/sandy/operations/observability.py`
- `src/sandy/operations/__init__.py`
- `src/sandy/infrastructure/persistence/persistence.py`
- `src/sandy/core/kernel/kernel.py`
- `src/sandy/interfaces/cli/cli.py`
- `src/sandy/interfaces/cli/phase4.py`
- `scripts/sandy_doctor.py`
- `tests/unit/test_gate2_observability.py`
- `tests/integration/test_local_calendar_cli_acceptance.py`

No Phase 4 native provider was changed. No external provider was activated and
no external action was executed.

## Architecture decisions implemented

### Existing authorities preserved

- `PersistenceService` remains authoritative for durable infrastructure events,
  runtime state, recovery, and database integrity.
- `SecurityService` remains the authorization authority.
- `AgencyService` remains the capability, dispatch, approval, and outcome
  authority.
- The observability layer cannot approve, execute, or modify Agency outcomes.

### Allowlisted operational events

`OperationalEventSink` accepts safe reason codes and a bounded metadata allowlist.
Raw model output, private context, provider payloads, secrets, and raw
exceptions are not accepted as diagnostic metadata. Redaction is secondary to
the allowlist.

Events include a locally generated correlation ID. Correlation IDs are
diagnostic references only and are not principals, approvals, capability IDs,
or authorization tokens.

### Non-recursive persistence failure handling

Operational events are forwarded best-effort to the existing
`PersistenceService.record_event()` path. Sink failures are retained only in a
bounded in-memory fallback and never produce another event through the same
sink. No second operational database was introduced.

### Freshness and provenance

`HealthObservation` stores observed time, source, provenance, reason code, and a
bounded freshness deadline. Expired observations are rendered as `UNKNOWN`, not
current availability.

### Probe lifecycle

`ProbeCoordinator` is intentionally minimal:

- passive and bounded-local probes only;
- active external probes rejected;
- bounded worker count;
- bounded duration;
- cancellation event on timeout;
- no overlapping unresolved probe for the same key;
- timeout reported as timeout, not confirmed termination;
- no background scheduling framework.

### Runtime health and acceptance status

Runtime health values are:

```text
AVAILABLE | DEGRADED | UNAVAILABLE | PERMISSION_REQUIRED |
RECOVERY_REQUIRED | UNKNOWN
```

Acceptance values remain separate. Screen, audio, and location live acceptance
remain `EXTERNALLY_DEFERRED` in technical evidence and are not reported as
operationally available by this layer.

### CLI integration

The deterministic `health`/`diagnostics` CLI request reports the read-only
component snapshot. It does not initialize state, activate sensors, request
permissions, dispatch Agency actions, or make external requests.

### Bootstrap and provider health

Startup failure reporting emits only a sanitized exception type and a trusted
correlation ID. It does not print raw exception text or private configuration.
Startup health records passive `UNKNOWN` observations for the deferred screen,
audio, and location providers, and an `AVAILABLE` monitoring observation. These
values describe runtime health only; they do not claim live-provider acceptance.

## Test evidence

### Focused Gate 2 and related tests

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_gate2_observability.py \
  tests/unit/test_operational_doctor.py \
  tests/integration/test_local_calendar_cli_acceptance.py
```

Result:

```text
13 passed
```

Coverage includes:

- allowlisted event metadata and sink failure fallback;
- rate limiting with severity escalation and recovery preservation;
- stale health becoming `UNKNOWN`;
- active probe rejection;
- timeout and no-overlap behavior;
- bounded successful probe;
- read-only CLI health reporting;
- Gate 1 doctor behavior.

### Security and Agency boundaries

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/security \
  tests/integration/test_agency_integration.py \
  tests/unit/test_controlled_agency_intelligence_stage8.py \
  tests/unit/test_phase6_stages1_2.py \
  tests/unit/test_phase6_stages3_4.py \
  tests/unit/test_phase6_stages5_6.py \
  tests/unit/test_phase6_stages7_8.py
```

Result:

```text
203 passed
```

### Full repository regression

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q -rs
```

Result:

```text
1033 passed, 8 skipped
```

## Skipped-test reconciliation

The full run reported exactly eight skips. None is a Gate 2 health or
observability test:

| Test | Reason | Technical status |
| --- | --- | --- |
| `tests/integration/test_phase4_live_provider_acceptance.py:25` | `SANDY_LIVE_ACCEPTANCE=1` required for real-provider acceptance | `EXTERNALLY_DEFERRED` |
| `tests/integration/test_phase4_live_provider_acceptance.py:38` | `SANDY_LIVE_ACCEPTANCE=1` required for real-provider acceptance | `EXTERNALLY_DEFERRED` |
| `tests/integration/test_phase4_live_provider_acceptance.py:53` | `SANDY_LIVE_ACCEPTANCE=1` required for real-provider acceptance | `EXTERNALLY_DEFERRED` |
| `tests/integration/test_phase4_live_provider_acceptance.py:68` | `SANDY_LIVE_ACCEPTANCE=1` required for real-provider acceptance | `EXTERNALLY_DEFERRED` |
| `tests/unit/test_final_state_identity_and_acceptance.py:268` | `SANDY_LIVE_MODEL_TESTS=1` required | `NOT_TESTED` |
| `tests/unit/test_final_state_identity_and_acceptance.py:314` | Live Gemini requires `SANDY_LIVE_MODEL_TESTS=1` and `GEMINI_API_KEY` | `NOT_TESTED` |
| `tests/unit/test_model_provider_stage1.py:268` | `SANDY_LIVE_MODEL_TESTS=1` required | `NOT_TESTED` |
| `tests/unit/test_model_provider_stage1.py:291` | `SANDY_LIVE_MODEL_TESTS=1` required | `NOT_TESTED` |

The four Phase 4 skips cover mandatory live native-provider acceptance, so they
remain blockers for Phase 4 closure. The four model-provider skips are optional
live-provider checks and are not Gate 2 acceptance requirements. All eight are
excluded from the pass count and are not silently converted to runtime health.

## Remaining blockers

- Owner review and explicit Gate 2 sign-off.
- Live Phase 4 screen, microphone, and location acceptance remains deferred.
- Windows native provider build/hardware validation remains deferred.
- External email/calendar integrations remain deferred.
- Gate 3 backup/restore implementation has not started.
- Full production monitoring integration is intentionally outside this local
  Gate 2 implementation.

## Gate 3 recommendation

Gate 3 is technically eligible for planning review after owner approval of
Gate 2. It must not begin automatically. The next workstream is backup and
restore validation using the existing `PersistenceService`, with non-destructive
alternate restore as the default.
