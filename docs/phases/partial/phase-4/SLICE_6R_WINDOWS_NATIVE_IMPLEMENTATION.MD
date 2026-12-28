# Project Sandy — Phase 4, Stage B, Slice 6R
# Windows Native Provider Implementation

**Status:** `IMPLEMENTED — WINDOWS BUILD AND LIVE ACCEPTANCE PENDING`

**Scope:** Stage B / Slice 6R only. Stage C and Slice 7 are not started by
this document.

## Purpose

Slice 6R turns the existing Windows adapter boundary into an actual native
provider implementation while preserving the Phase 4 authority boundaries:

```text
Sandy Identity + Security
        ↓
Slice 2 effective permission policy
        ↓
Slice 3 exact device selection
        ↓
Slice 4 bounded CaptureSession
        ↓
WindowsPlatformAdapter
        ↓
SandySensorHelper.exe
        ↓
Windows native APIs
        ↓
untrusted, provenance-bearing observation
```

The helper is a transport and acquisition boundary. It is not a second
Security service, permission authority, context engine, durable memory store,
or executor.

## Delivered implementation

### Python adapter and lifecycle

- `src/sandy/providers/platforms/windows.py`
  - `WindowsPlatformAdapter` reuses `DeviceDescriptor`,
    `EffectivePermissionDecision`, `DeviceSelectionPolicy`, and
    `CaptureSession`.
  - Exact selected device IDs are passed to the native helper.
  - A helper-backed capture retains one `WindowsHelperOperation` per Sandy
    session.
  - `stop_capture()` cancels and confirms the retained process.
  - session expiry and selected-device disconnection terminate the retained
    operation before recording the terminal state.
  - termination failure becomes `TERMINATION_UNCONFIRMED`.
  - there is no automatic device substitution or automatic restart.

- `src/sandy/providers/platforms/windows_helper.py`
  - `WindowsHelperClient.start_operation()` uses `Popen` with private
    stdin/stdout/stderr pipes and sends one correlated JSON request.
  - `WindowsHelperOperation.poll()` validates protocol version, request ID,
    status, exit code, and maximum response size.
  - `WindowsHelperOperation.cancel()` terminates, then force-kills only if
    the bounded termination wait expires.
  - synchronous health/discovery/permission requests remain available for
    short control operations.

### Native helper

- `native/windows/SandySensorHelper.csproj`
  - `net8.0-windows10.0.19041.0` target;
  - x64 and ARM64 project platforms;
  - WinForms monitor boundary;
  - NAudio for MMDevice/WASAPI;
  - Microsoft Windows SDK projection for geolocation.

- `native/windows/Program.cs`
  - JSON-lines protocol version 1;
  - one operation per helper process;
  - `discover` for displays, active capture endpoints, and the location
    provider;
  - `permission_status` for location and endpoint availability;
  - bounded display capture bound to the exact selected display ID;
  - bounded microphone capture bound to the exact selected endpoint ID;
  - one-time location acquisition with a ten-second cancellation timeout;
  - typed `denied`, `unavailable`, `timeout`, `failed`, and `ok` outcomes;
  - opaque stable IDs based on SHA-256, with deterministic inventory
    revisions;
  - temporary artifact paths and cleanup on microphone failure;
  - no network listener, shell execution, unrestricted file operation, raw
    data logging, or background monitor.

## Display implementation boundary

The current native display path uses Win32 display enumeration through
`System.Windows.Forms.Screen` and bounded GDI `Graphics.CopyFromScreen`.
This is a real native implementation and is intentionally exact-target:
`target.device_id` must equal the single authorized display ID.

Windows Graphics Capture picker/application-identity integration is not
claimed as complete because it depends on the final packaged Windows identity
and UI activation model. This is a Windows build/deployment acceptance item,
not something that can be truthfully verified on the current macOS host.

## Security invariants

Every acquisition must satisfy all of the following:

1. Sandy Security has already authorized the capability.
2. Slice 2 effective policy permits the operation.
3. Slice 3 selected exact device IDs are retained.
4. Slice 4 session authorization and bounded expiry are present.
5. The native helper receives the session authorization reference.
6. The helper does not silently substitute a device.
7. Cancellation, expiry, disconnection, and provider failure are represented
   truthfully.
8. Sensor results remain observations; they cannot approve or execute an
   action.

## Non-sensitive automated validation

Run on the current macOS host:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/unit/test_phase4_windows_adapter.py
PYTHONPATH=src:. ./.venv/bin/python -m py_compile \
  src/sandy/providers/platforms/windows.py \
  src/sandy/providers/platforms/windows_helper.py
git diff --check
```

These tests do not access Windows hardware. They verify protocol correlation,
exact targeting, bounded session creation, process retention/cancellation,
permission denial, disconnect handling, and truthful termination failure.

## Windows-only build validation

On an approved Windows 10/11 build host with the .NET 8 SDK and network access
to restore the declared packages:

```powershell
dotnet restore native\windows\SandySensorHelper.csproj
dotnet build native\windows\SandySensorHelper.csproj -c Release -p:Platform=x64
dotnet build native\windows\SandySensorHelper.csproj -c Release -p:Platform=ARM64
```

The current macOS host has no `dotnet` or MinGW toolchain, so those commands
are not run here and no Windows binary is claimed.

## Separate live acceptance gate

Live tests require explicit approval on a real Windows host. They must record
the Windows build, helper identity, package/manifest identity, selected opaque
device ID, Sandy authorization reference, bounded duration, native status,
artifact provenance, and termination result. Do not record raw audio,
coordinates, or screenshots in general logs.

### Screen

- enumerate displays;
- select one explicit display;
- capture for a short bounded duration;
- verify artifact target and provenance;
- deny/revoke privacy access and verify safe failure;
- disconnect/remove the target and verify interruption without fallback;
- verify cancellation and expiry;
- separately verify whether the packaged deployment uses Windows Graphics
  Capture or the documented GDI path.

### Microphone

- enumerate active capture endpoints;
- select one explicit endpoint;
- capture at most five seconds;
- verify the artifact is bound to that endpoint;
- test denial, endpoint removal, cancellation, expiry, and cleanup;
- verify no silent fallback to the default endpoint.

### Location

- request one approximate position with a ten-second timeout;
- verify Windows Location Services denial/revocation behavior;
- verify timestamp, accuracy, provenance, cancellation, and timeout;
- verify no background tracking and no exact-coordinate general logging.

## Current completion decision

Slice 6R is **implemented at source and shared-boundary level**, but it is
not a Windows acceptance pass. The required remaining evidence is:

- Windows .NET restore/build on a Windows host;
- package/application identity and privacy capability verification;
- real screen, microphone, and location acceptance with explicit approval;
- Windows restart/recovery and device-change evidence.

No live sensitive acquisition was performed during this implementation, and
Stage C / Slice 7 work was not started.
