# Sandy Phase 4 — Slice 5: macOS Native Adapter

## Status

`IMPLEMENTED — LIVE ACCEPTANCE PENDING` on 2026-10-08.

The adapter boundary, supervised Swift helper, native discovery/authorization/
bounded acquisition paths, and Slice 4 integration are implemented and tested. No screen,
microphone, or location acquisition was initiated during development.
Real-device acceptance requires separate, capability-specific user approval
and actual macOS host evidence.

## Architecture

```text
Sandy Core
  → SecurityService / Slice 2 policy
  → Slice 3 inventory and selection
  → Slice 4 SensorAcquisitionService
  → MacOSPlatformAdapter
  → public macOS APIs / supported utilities
```

`src/sandy/providers/platforms/macos.py` and
`src/sandy/providers/platforms/macos_helper.py` are the Python-side boundary.
`native/macos/SandySensorHelper.swift` is a narrow child-process helper using
public Apple frameworks. Sandy Core contracts do not import Quartz,
AVFoundation, CoreLocation, or other native frameworks.

The helper uses versioned JSON-lines over supervised stdin/stdout pipes. It has
no network listener and requires session-bound authorization references for
acquisition operations. Packaging identity and privacy usage descriptions are
documented in `native/macos/README.md` and templated in
`native/macos/Info.plist.template`; release signing remains deployment work.

## Implemented capabilities

### Display discovery

When Quartz/PyObjC is available, the adapter uses Core Graphics display IDs and
returns opaque display descriptors with screen-capture capability metadata.
Missing bindings return typed `UNAVAILABLE`; no display is invented. The Swift
helper provides the native Core Graphics path when configured.

### Audio discovery and authorization

The adapter performs non-capturing audio inventory through the supported
`system_profiler` interface when available. Device identifiers are opaque
hashes; raw native identifiers are not exposed in general results. Inventory
failure is typed and fail-closed. The Swift helper provides AVFoundation
authorization and bounded session-bound microphone requests when configured.

### Location authorization and acquisition

The Swift helper provides Core Location authorization and a bounded one-time
approximate location operation with timeout-bounded execution. The development
flow does not invoke it, and exact coordinates are not logged or retained by
the helper.

### Authorization checks

The adapter independently reports capability-specific OS authorization:

- Screen Recording through non-prompting Core Graphics preflight when bindings
  are available.
- Microphone status through AVFoundation when bindings are available.
- Location status through Core Location when bindings are available.

Unknown or unavailable bindings never become `GRANTED`. Sandy Security remains
an independent mandatory gate.

### Bounded screen, microphone, and location session hooks

`capture_screen()` uses the existing `ScreenCaptureService` and
`MacOSScreenProvider` only after a caller has created an authorized Slice 4
session. It preserves the existing artifact validation and containment rules.
The method is explicit and is not called during kernel initialization.
Microphone and location calls use the same supervised helper and existing
Slice 4 session authorization. Microphone capture is bounded through
AVAudioEngine and returns a helper-owned temporary artifact reference; Sandy
must apply its existing retention policy before downstream use.

### Session and security boundary

`start_capture()` validates the effective decision, resolves the exact selected
device set, rechecks the macOS authorization state, and creates a bounded
non-simulated session. `stop_capture()` reports confirmed termination only when
the adapter has actually transitioned the session. The adapter does not create
a second session registry or permission authority.

## Security limitations

- No privacy database modification or consent bypass exists.
- No automatic fallback to another display or microphone exists.
- No raw screenshots, audio, or precise location values are logged.
- Device metadata cannot authorize capture or actions.
- The helper has no public IPC endpoint, command execution, or background
  monitoring.
- Native bindings absent from the Python environment produce typed failure;
  the Swift helper is the supported fallback.

## Verification

Focused validation:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_macos_adapter.py \
  tests/unit/test_phase4_acquisition.py \
  tests/unit/test_phase4_device_contracts.py \
  tests/unit/test_phase4_device_discovery.py \
  tests/unit/test_phase4_permission_settings.py
```

Expected result for this implementation: all focused tests pass.

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Live acceptance procedure

Live tests must be run separately after explicit approval for each capability.
Each test record must identify the capability, requesting process, selected
target, duration, observed data, storage/deletion plan, permission result,
session result, and PASS/FAIL/NOT_TESTED status.

Required live gates:

1. Screen Recording permission status, single display, exact display target,
   cancellation, revocation, and display removal.
2. Built-in/USB/Bluetooth microphone where available, exact endpoint binding,
   bounded recording, cancellation, disconnection, and revocation.
3. One-time location permission, accuracy/freshness, timeout, cancellation,
   and revocation.

Unavailable hardware or missing native bindings must be recorded as
`NOT_TESTED` or `NOT_APPLICABLE`, never as PASS.

## Slice 6 readiness

The cross-platform adapter boundary is ready for future platform work. Slice 6
must still be implemented and tested independently on a real Windows
environment; macOS results cannot be used as Windows evidence.
