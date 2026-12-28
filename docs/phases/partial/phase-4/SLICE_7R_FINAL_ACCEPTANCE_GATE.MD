# Project Sandy — Phase 4, Stage C, Slice 7R
# Cross-Platform Acceptance and Closure Gate

**Status:** `BLOCKED — EXTERNAL BUILD AND LIVE ACCEPTANCE EVIDENCE PENDING`

**Scope:** Final acceptance only. This document does not add a second
permission authority, provider, context engine, or executor, and it does not
start later-phase work.

## Prerequisite audit

| Prerequisite | Evidence | Result |
|---|---|---|
| Stage A macOS source remediation | `SLICE_5R_MACOS_NATIVE_REMEDIATION.MD`; Swift helper source and adapter lifecycle | Implemented; live acceptance pending |
| Stage B Windows source implementation | `SLICE_6R_WINDOWS_NATIVE_IMPLEMENTATION.MD`; C# helper, project, Python lifecycle | Implemented at source level; Windows build pending |
| macOS native helper compile | `swiftc native/macos/SandySensorHelper.swift ...` with AVFoundation, CoreAudio, CoreGraphics, CoreLocation, Foundation | Passed on current host |
| Windows native helper compile | `dotnet restore/build native/windows/SandySensorHelper.csproj` | Not run: no `dotnet`/Windows SDK on current host |
| Shared regression and security tests | `PYTHONPATH=src:. ./.venv/bin/pytest -q` | `987 passed, 8 skipped` |
| Sensitive acquisition during audit | None performed | Correctly not attempted |

The eight skipped tests are environment/live-provider gates and are not
counted as passes. No Windows result can be inferred from Python boundary
tests or from the presence of a C# project file.

## Automated validation executed

```bash
mkdir -p /private/tmp/sandy-stagec-build /private/tmp/sandy-stagec-module-cache
CLANG_MODULE_CACHE_PATH=/private/tmp/sandy-stagec-module-cache \
  swiftc native/macos/SandySensorHelper.swift \
  -o /private/tmp/sandy-stagec-build/SandySensorHelper \
  -framework AVFoundation -framework CoreAudio -framework CoreGraphics \
  -framework CoreLocation -framework Foundation

PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Results:

```text
Swift helper: passed
987 passed, 8 skipped
```

## Six separate live approval gates

Each gate is independent. Approval for one capability does not authorize any
other capability. Each live run must use the existing Sandy Security decision,
Slice 2 effective policy, Slice 3 exact device selection, and Slice 4 bounded
session. No raw sensitive data belongs in general logs.

### A — macOS Screen Recording

Approval must identify the macOS application/helper identity, exact display or
window target, maximum capture duration, artifact handling, and cleanup plan.
Acceptance must cover granted capture, initial denial, revocation after a
successful capture, target removal, cancellation, expiry, and truthful
termination evidence.

### B — macOS Microphone

Approval must identify the exact microphone endpoint and maximum duration of
the recording. Acceptance must cover permission denial/revocation, endpoint
binding, endpoint removal, cancellation, expiry, temporary-file cleanup, and
no fallback to another endpoint. Raw audio must not be retained in logs.

### C — macOS Location

Approval must identify the application identity, one-time approximate scope,
maximum timeout, and data handling. Acceptance must cover denial, revocation,
timeout, cancellation, timestamp/accuracy/provenance, and no background
tracking or history.

### D — Windows Screen Recording

Approval must identify the Windows host/build, packaged application/helper
identity, exact display target, maximum duration, and artifact cleanup. The
run must first prove the native helper builds, then test target binding,
privacy behavior, cancellation, expiry, display removal, and recovery. The
deployment must explicitly record whether the packaged path is the documented
GDI path or Windows Graphics Capture; neither is inferred from source alone.

### E — Windows Microphone

Approval must identify the Windows host/build, helper identity, exact capture
endpoint, maximum five-second duration, and cleanup. Acceptance must cover
MMDevice/WASAPI endpoint binding, denial/revocation, endpoint removal,
cancellation, expiry, recovery, and no default-device substitution.

### F — Windows Location

Approval must identify the Windows host/build, helper identity, one-time
approximate location scope, ten-second maximum timeout, and data handling.
Acceptance must cover Windows Location Services denial/revocation, timestamp,
accuracy, timeout, cancellation, recovery, and no background tracking.

## Acceptance matrix

| Capability | Shared/native implementation | Automated validation | Host build | Live approval | Live result |
|---|---|---|---|---|---|
| macOS screen | Implemented | Passed | macOS helper compiled | Not granted in this gate | Pending |
| macOS microphone | Implemented | Passed | macOS helper compiled | Not granted in this gate | Pending |
| macOS location | Implemented | Passed | macOS helper compiled | Not granted in this gate | Pending |
| Windows screen | Native source implemented; GDI path documented | Boundary tests passed | Not available here | Not granted in this gate | Pending |
| Windows microphone | Native source implemented with NAudio/WASAPI | Boundary tests passed | Not available here | Not granted in this gate | Pending |
| Windows location | Native source implemented with Windows geolocation | Boundary tests passed | Not available here | Not granted in this gate | Pending |

## Closure rule

Stage C / Slice 7R may be marked `PASS` only after all six capability rows
contain host evidence, an approved bounded run, permission/revocation results,
cleanup evidence, and truthful termination/recovery evidence. Until then the
correct status is:

`BLOCKED — EXTERNAL BUILD AND LIVE ACCEPTANCE EVIDENCE PENDING`

No sensitive capture was performed during this audit. No Windows build or
live provider result is claimed. 
