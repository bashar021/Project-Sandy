# Project Sandy — Phase 4, Slice 6
# Windows Native Adapter, Security Integration, and Acceptance

**Status:** `IMPLEMENTED — WINDOWS BUILD AND LIVE ACCEPTANCE PENDING`  
**Scope:** Windows adapter boundary only; Slice 7 is not started.  
**Reference platform:** Windows 10/11, with the minimum build and packaging
requirements recorded by the eventual Windows build environment.

## What was implemented

The repository now contains a platform-isolated `WindowsPlatformAdapter` seam
and an optional supervised `WindowsHelperClient`:

- `src/sandy/providers/platforms/windows.py`
- `src/sandy/providers/platforms/windows_helper.py`
- `tests/unit/test_phase4_windows_adapter.py`

The adapter reuses the existing Phase 4 contracts. It does not add a Windows
Security service, permission-policy authority, session state machine, context
store, or executor. It is deliberately fail-closed on non-Windows hosts.

## Ownership and flow

```text
Identity / trusted principal
        ↓
existing Sandy Security
        ↓
Slice 2 effective permission policy
        ↓
Slice 3 exact device selection and inventory revision
        ↓
Slice 4 bounded acquisition session
        ↓
WindowsPlatformAdapter
        ↓
Win32 / Windows Runtime API or local native helper
        ↓
existing observation validation and Current Situation
```

Sandy remains the authority for authorization. Windows only reports native
availability, privacy outcomes, capture results, and termination evidence.
Sensor results remain untrusted observations and cannot approve or execute an
action.

## Native strategy

The adapter exposes a small `WindowsNativeBridge` boundary. A future Windows
implementation may provide this boundary in-process or through a standard
user-level helper. The optional `WindowsHelperClient` uses one-shot local
JSON-lines IPC over child-process stdin/stdout; it does not open a network
listener or execute arbitrary commands.

The helper protocol requires:

- protocol version and request correlation;
- capability on every request;
- session-bound authorization reference for start/stop/cancel;
- exact opaque device IDs;
- bounded duration from 1 to 3600 seconds;
- typed statuses rather than guessed permission grants;
- timeout, malformed response, exit failure, and unknown status rejection.

The native Windows implementation is now present under `native/windows/` as a
standard-user .NET helper. It uses Win32/Windows Forms display enumeration and
bounded GDI capture, NAudio MMDevice/WASAPI capture for microphones, and
Windows.Devices.Geolocation for one-time location. The Python client retains
the helper process for the duration of one bounded session, so cancellation
and expiry can terminate that exact process rather than launching a second
unrelated request.

Windows Graphics Capture picker/application-identity integration is not
claimed here: the current display implementation uses the supported GDI
fallback and must be validated against the deployment packaging decision on a
Windows host. Packaging, application identity, manifest capabilities,
signing, x64/ARM64 support, and minimum Windows build must be verified on a
Windows environment; they are not inferred from this macOS checkout.

## Security and lifecycle behavior

- Non-Windows hosts return `UNSUPPORTED` without importing Windows APIs.
- Missing native bridge on Windows returns `UNAVAILABLE`.
- Sandy authorization must already be `allow`; OS authorization must be
  `GRANTED`; all other states deny or remain unavailable.
- Discovery does not imply capture authorization.
- Exact requested/preferred device IDs are retained in the session.
- A native start failure creates no Sandy session.
- A native stop failure produces
  `TERMINATION_UNCONFIRMED`, never a false success.
- Session expiry is terminal and is not automatically restarted.
- A disconnected selected device interrupts only sessions bound to it.
- Reconnection does not silently substitute a new device or restart capture.
- Device events are forwarded through the existing inventory listeners.
- Raw screenshots, audio, coordinates, credentials, and private sensor data
  are not written to general-purpose logs by this adapter.

## Automated validation completed on this host

The tests cover:

1. Non-Windows fail-closed behavior and core import isolation.
2. Exact display selection, Sandy authorization, OS authorization, and
   bounded session creation.
3. Denied privacy state and native start failure with no session creation.
4. Stop failure and truthful termination uncertainty.
5. Display disconnection with no silent fallback.
6. Correlated typed helper responses and bounded helper authorization.

These tests use an injected native boundary. They are not Windows hardware
evidence and do not grant live-provider status.

## Acceptance matrix

| Area | Repository implementation | Acceptance status |
|---|---|---|
| Shared adapter boundary | Complete | Automated pass |
| Display/microphone/location typed bridge | Complete boundary | Automated pass with injected bridge |
| Sandy Security and Slice 2/3/4 integration | Reused by adapter contract | Automated contract coverage |
| Hot-plug/revocation lifecycle | Interrupt and fail-closed paths | Automated simulated coverage |
| Windows native build | Source and project present; no Windows SDK/.NET toolchain on current host | Windows build pending |
| Display capture on Windows | Native Win32/GDI bounded capture source present | Windows build/live acceptance pending; WGC packaging decision remains |
| Microphone capture on Windows | NAudio MMDevice/WASAPI bounded capture source present | Windows build/live acceptance pending |
| One-time location on Windows | Windows.Devices.Geolocation one-shot source present | Windows build/live acceptance pending |
| Windows privacy prompts/revocation | No live Windows host | Pending explicit acceptance |
| Packaging, identity, manifest, signing | Must be decided on Windows | Pending deployment validation |

## Separate live acceptance requests

No sensitive Windows capture was initiated. Each capability requires explicit
approval on a Windows host.

### Screen

Select one explicitly identified display or window. Capture for a bounded
duration into a temporary artifact, verify the exact target and permission
outcome, test cancellation and target removal, then delete the artifact.
Record Windows build, application/helper identity, Security decision, target,
duration, start/stop outcome, and sanitized evidence only.

### Microphone

Select one explicitly identified endpoint. Record at most five seconds into a
temporary file, verify exact endpoint binding, cancellation, disconnection,
privacy denial, and cleanup. Do not log raw audio or automatically fall back to
another endpoint.

### Location

Request one approximate location with a ten-second timeout. Verify Windows
privacy state, Sandy authorization, timestamp, accuracy, freshness, cancel and
timeout paths, and cleanup. Do not enable tracking or persist exact
coordinates in general logs.

## Remaining blockers and Slice 7 readiness

The current blocker is external to this macOS host: a Windows 10/11
build/test environment is required to compile and verify the helper, then
verify packaging/application identity and separately approved real-device
tests. The macOS Slice 5 live acceptance remains a separate pending item and
is not represented as passed here.

Slice 7 must not begin automatically. It should start only after this Slice 6
implementation is reviewed and the Windows live-acceptance plan is approved.
