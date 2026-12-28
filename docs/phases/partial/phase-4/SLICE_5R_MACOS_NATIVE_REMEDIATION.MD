# Project Sandy — Phase 4 Slice 5R
# macOS Native Provider Remediation

**Status:** `SLICE 5R IMPLEMENTED — MACOS LIVE ACCEPTANCE PENDING`  
**Scope completed:** Stage A of the Native Provider Blocker Resolution package.  
**Stage B:** Implemented separately in `SLICE_6R_WINDOWS_NATIVE_IMPLEMENTATION.MD`;
Windows build and live acceptance remain pending.

## Implemented remediation

### Screen

Updated:

- `src/sandy/cognition/context/screen.py`
- `src/sandy/providers/platforms/macos.py`

The screen path now provides:

- approved display-scope identifiers on `ScreenCaptureRequest`;
- display target validation against the active macOS session inventory;
- rejection of display-set expansion and out-of-session targets;
- explicit approved display scope for window capture;
- a retained `screencapture` process handle;
- bounded 30-second capture timeout;
- active process termination on session stop;
- temporary artifact deletion on capture failure or cancellation.

Current-window discovery remains intentionally unsupported. A window request
must carry an approved window ID and approved display scope; Sandy never
guesses the current window.

### Microphone and location lifecycle

Updated:

- `src/sandy/providers/platforms/macos_helper.py`
- `src/sandy/providers/platforms/macos.py`
- `native/macos/SandySensorHelper.swift`

The helper now uses a retained per-acquisition process. The parent keeps the
operation handle and can terminate that exact process. Stop is confirmed only
after the process exits; otherwise the session remains termination-uncertain.

Microphone acquisition now:

- requires exactly one selected microphone ID;
- resolves the opaque Core Audio device UID;
- sets the native audio unit's current device explicitly;
- rejects unavailable or unbindable endpoints;
- uses a bounded duration;
- uses a parent-created temporary artifact path constrained to `/tmp/sandy-audio-*`;
- removes the temporary path when cancellation terminates the process.

Location acquisition remains one-shot and approximate with a maximum ten-second
duration. Its active helper process can now be terminated through the retained
operation handle; no continuous tracking or history was added.

## Evidence

Swift helper compilation:

```bash
CLANG_MODULE_CACHE_PATH=/private/tmp/sandy-slice5r-module-cache \
swiftc native/macos/SandySensorHelper.swift \
  -o /private/tmp/sandy-slice5r-build/SandySensorHelper \
  -framework AVFoundation -framework CoreAudio \
  -framework CoreGraphics -framework CoreLocation -framework Foundation
```

Result: exit code `0`.

Focused validation:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_screen_capture.py \
  tests/unit/test_phase4_macos_adapter.py \
  tests/unit/test_phase4_slice7_hardening.py \
  tests/unit/test_phase4_cli_routing.py
```

Result: `21 passed`.

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Result: `985 passed, 8 skipped`.

## Live acceptance remains separate

No sensitive acquisition was performed. The following still require explicit
approval and real host evidence:

- Screen Recording permission denial and revocation;
- real display/window capture and display removal;
- real microphone permission, endpoint route, disconnection, and revocation;
- real one-shot location permission, timeout, revocation, and recovery;
- provider restart/recovery on the actual host;
- packaged/signing/Info.plist identity validation for deployment.

Skipped live tests are not counted as passes.

## Stage A result

`SLICE 5R IMPLEMENTED — MACOS LIVE ACCEPTANCE PENDING`

Stage B / Slice 6R Windows native source implementation is present, but its
Windows-only build and live acceptance are not represented as passed here.
