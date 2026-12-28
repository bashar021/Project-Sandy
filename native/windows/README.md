# Sandy Windows Native Boundary

This directory contains the Windows helper source for Phase 4 Slice 6R. No
Windows binary is committed from the macOS development host.

The Python adapter in
`src/sandy/providers/platforms/windows.py` accepts a typed
`WindowsNativeBridge`. `SandySensorHelper.csproj` and `Program.cs` provide a
standard-user helper implementation while preserving the existing Slice 2–4
lifecycle.

## Required native mapping

- Displays and topology: Win32 display enumeration through the Windows Forms
  monitor boundary, with exact display IDs and bounded capture. The current
  source uses the Win32/GDI capture path; Windows Graphics Capture picker
  integration remains dependent on the final packaged application identity
  and UI activation model and is not claimed as validated here.
- Audio endpoints: MMDevice/Core Audio enumeration and WASAPI bounded input.
- Location: Windows.Devices.Geolocation one-time acquisition.
- Device changes: supported display/audio notifications; no pairing or
  unrestricted Bluetooth scanning.

## Build/deployment decisions required on Windows

Before native acceptance, record the actual Windows build number, Python
runtime, x64/ARM64 target, application identity, package/manifest capability
requirements, helper identity if used, signing requirements, and minimum OS
build. Those decisions are deployment-sensitive and are intentionally not
invented on macOS.

## Security invariants

The native implementation must:

1. Require the authorization reference issued by Slice 4 for every start,
   stop, and cancel operation.
2. Bind capture to the exact opaque device/target identifiers selected by
   Sandy; never fall back silently after a device change.
3. Enforce bounded duration and cancellation in the native layer.
4. Return typed denial, unavailable, timeout, failure, and termination-
   uncertain outcomes.
5. Avoid public listeners, arbitrary command execution, raw-data logging, and
   automatic restart.
6. Emit only untrusted, provenance-bearing observations through Sandy's
   existing Current Situation ingestion.

## Acceptance gate

Build and hardware acceptance must run on an actual Windows 10/11 host with
separate approval for screen, microphone, and location. Until that evidence
exists, Slice 6 is `BLOCKED — WINDOWS NATIVE BUILD PENDING`; macOS-hosted
injected-bridge tests are regression evidence only.
