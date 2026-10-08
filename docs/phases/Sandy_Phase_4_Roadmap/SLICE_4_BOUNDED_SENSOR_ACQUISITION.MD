# Sandy Phase 4 — Slice 4: Bounded Sensor Acquisition and Session Lifecycle

## Status

Implemented with simulated adapters only on 2026-10-08.

This slice adds the shared acquisition gateway required by future platform
adapters. It does not access real hardware, request OS permissions, create a
native provider, add a second Current Situation engine, or modify Phase 6.

## Architecture

```text
trusted acquisition request
        ↓
SecurityService + Slice 2 PermissionPolicyService
        ↓
Slice 3 DeviceInventoryService / inventory revision
        ↓
simulated OS authorization check
        ↓
FakePlatformAdapter.start_capture
        ↓
bounded CaptureSession
        ↓
validated untrusted SensorObservation
        ↓
existing ContextObservationService / CurrentSituationModel
```

The gateway is `SensorAcquisitionService` in
`src/sandy/cognition/context/acquisition.py`. The kernel exposes it as
`kernel.acquisition`; it is wired to a `FakePlatformAdapter` only.

## Request and session scope

`AcquisitionRequest` requires an authenticated principal reference,
conversation reference, capability, purpose, device type, selection policy,
mode, maximum duration, context scope, and freshness limit. Duration is bounded
to one hour at the request contract and cannot exceed the configured capability
policy duration.

The resulting session preserves:

- exact capability;
- exact selected device set;
- purpose and conversation reference;
- policy revision;
- inventory revision;
- mode;
- authorization reference;
- start and expiry timestamps;
- cancellation reference.

No model response, transcript, screen content, device metadata, or sensor value
can authorize an acquisition.

## Authorization sequence

Before the fake adapter starts, the gateway performs:

1. Existing Sandy Security `read context` authorization.
2. Current inventory discovery and `preferred_then_ask` selection.
3. Inventory revision and exact device binding.
4. Capability policy duration validation.
5. Simulated OS authorization check.
6. Slice 2 effective permission evaluation.
7. Final adapter start with the exact selected policy.

`ask` does not start capture. OS denial and Sandy Security denial always block
capture. A device change cannot widen an already-created session.

## Lifecycle and failure truthfulness

The shared `CaptureSessionState` now represents created, authorizing, ready,
starting, active, stopping, stopped, cancelled, expired, interrupted, denied,
failed, and termination-unconfirmed states. The fake adapter supplies active,
interrupted, expired, stopped, and failure outcomes; the gateway preserves the
distinction between confirmed stop and unknown termination.

Cancellation is idempotent at the gateway boundary where the adapter confirms
the stop. A stop acknowledgement failure returns
`TERMINATION_UNCONFIRMED`; Sandy never reports a verified stop without adapter
evidence. Reconnection never restarts a terminated session.

## Observation validation and Current Situation

`ingest()` accepts an observation only when:

- the session is known and active;
- the capability matches;
- the source device belongs to the exact session binding;
- the timestamp falls inside the session interval;
- the observation is fresh;
- the observation has not already been accepted.

Accepted observations are registered through the existing
`ContextObservationService` using a session-scoped source. They retain adapter,
device, session, simulated, and untrusted provenance and receive a bounded
freshness expiry. Current Situation reads the existing observation store; no
parallel context authority is created.

Observations after cancellation, wrong-device observations, stale observations,
duplicates, and out-of-window timestamps are rejected.

## Verification

Focused tests:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_acquisition.py \
  tests/unit/test_phase4_device_contracts.py \
  tests/unit/test_phase4_permission_settings.py \
  tests/unit/test_phase4_device_discovery.py
```

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

The tests cover authorized screen/audio/location-shaped acquisition contracts,
Security and OS denial, ask-without-approval, duration limits, expiry,
cancellation, stop acknowledgement failure, policy revocation, device
disconnect, stale inventory, wrong-device observations, stale/late/duplicate
observations, Current Situation ingestion, exact scope preservation, and
simulated provenance.

All hardware behavior remains simulated. Passing this suite is not real-device
acceptance and does not authorize Slice 5 native implementation by itself.
