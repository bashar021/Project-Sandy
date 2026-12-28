# Project Sandy — Phase 4, Slice 7
# Final Security Hardening, Cross-Platform Regression, and Acceptance

**Status:** `HARDENING COMPLETE — WINDOWS NATIVE VALIDATION PENDING`  
**Scope:** Final Phase 4 hardening only. No new sensor capability or Phase 6
execution work was introduced.

## Executive result

Slice 7 hardening is complete for the repository and the available macOS
validation environment. The full cross-platform architecture remains truthful:

- Slices 1–4 shared contracts, policy, selection, acquisition, and Current
  Situation integration are implemented and regression-tested.
- Slice 5 macOS native code and helper compile successfully, but live screen,
  microphone, and location permission/provider acceptance remains pending.
- Slice 6 Windows adapter boundary, typed helper client, and failure-safe
  lifecycle are implemented and tested through injected boundaries. A Windows
  native build and Windows hardware host are unavailable here.
- No live sensitive acquisition was initiated by Slice 7.

Phase 4 must not be marked fully accepted until the applicable macOS and
Windows live evidence is recorded. The repository hardening gate passes; the
external-provider gates do not.

## Prerequisite matrix

| Slice | Actual status | Evidence |
|---|---|---|
| 0 | Implemented/audited | `SLICE_0_DEVICE_PERMISSION_ARCHITECTURE_AUDIT.MD` |
| 1 | Implemented/tested | Shared contracts and fake adapter tests |
| 2 | Implemented/tested | Permission settings and precedence tests |
| 3 | Implemented/tested | Discovery, revision, selection, and hot-plug tests |
| 4 | Implemented/hardened | Acquisition, expiry, cancellation, provenance, and Current Situation tests |
| 5 | Implemented; live acceptance pending | macOS adapter tests and Swift compile |
| 6 | Boundary implemented; Windows build pending | Windows adapter/helper tests on macOS |
| 7 | Hardened; external acceptance pending | This report and full regression |

## Hardening changes

### Acquisition trust and lifecycle

The shared `SensorAcquisitionService` now:

- polls adapter session state before accepting an observation, so an expired
  session cannot accept a late callback from an in-memory active snapshot;
- requires observation provenance to carry the exact acquisition session ID;
- enforces a 1 MiB JSON observation payload bound before persistence;
- preserves the actual session's simulated/native classification instead of
  hardcoding every observation as simulated;
- continues rejecting wrong devices, wrong capabilities, duplicates, stale
  timestamps, cancelled sessions, and observations outside the session time
  interval.

### Native IPC hardening

Both macOS and Windows helper clients now:

- reject responses over 1 MiB;
- require a JSON object response;
- validate protocol version and request correlation;
- validate typed status values;
- require session-bound authorization for start/stop/cancel;
- preserve bounded duration and timeout behavior.

### Tests added

`tests/unit/test_phase4_slice7_hardening.py` covers:

- expired-session late callback rejection;
- session-bound provenance enforcement;
- oversized observation rejection before context persistence;
- oversized Windows helper response rejection.

Existing adapter, policy, selection, Current Situation, Phase 5, and Phase 6
isolation tests remain unchanged and continue to run.

## Security assessment

| Boundary | Result |
|---|---|
| Trusted principal | Reuses existing Sandy Security authorization |
| Policy precedence | OS restriction and Security denial cannot be overridden by settings/configuration |
| Device scope | Exact device IDs and inventory revision remain bound; no silent fallback |
| Session scope | Duration, cancellation, expiry, stop confirmation, and uncertain termination are explicit |
| Observation trust | Observations remain untrusted and cannot authorize actions or mutate policy |
| Provenance | Session, adapter, device, timestamps, and trust are retained and validated |
| IPC | Version, correlation, authorization reference, size, timeout, and status are checked |
| Privacy | Raw sensor payloads are not placed in general-purpose logs by the adapters |
| Phase 5 | Existing audio/transcript trust boundary is preserved |
| Phase 6 | No execution authority or Agency behavior was changed |

## Cross-platform matrix

| Capability | Fake adapter | macOS adapter | Windows adapter | Native host | Real hardware |
|---|---|---|---|---|---|
| Discovery/selection | PASS | Implemented; live devices pending | Boundary tested; build pending | Windows pending | Pending |
| Screen | Simulated tests | Implemented; permission/display live pending | Boundary tested; Graphics Capture build pending | macOS compile pass | Pending |
| Microphone | Simulated tests | Implemented; live permission/capture pending | Boundary tested; WASAPI build pending | Windows pending | Pending |
| Location | Contract tests | Implemented; live Core Location pending | Boundary tested; WinRT build pending | Windows pending | Pending |
| Session lifecycle | PASS | Automated boundary pass | Automated boundary pass | Native lifecycle pending | Pending |
| Revocation/hot-plug | Simulated PASS | Live OS/device pending | Simulated boundary PASS | Windows pending | Pending |
| Observation validation | PASS | Shared path | Shared path | N/A | Pending |
| Current Situation | PASS | Shared path | Shared path | N/A | Pending |
| IPC | Fake/helper protocol PASS | Swift helper compile PASS | Client protocol PASS | Windows helper pending | N/A |

## Commands and evidence

Host: macOS 26.5.1 arm64.

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
# 985 passed, 8 skipped in 123.02s
```

Focused Slice 7 and adapter hardening:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_slice7_hardening.py \
  tests/unit/test_phase4_acquisition.py \
  tests/unit/test_phase4_windows_adapter.py \
  tests/unit/test_phase4_macos_adapter.py \
  tests/unit/test_phase4_permission_settings.py \
  tests/unit/test_phase4_device_contracts.py \
  tests/unit/test_phase4_device_discovery.py
# 59 passed
```

macOS helper compile:

```bash
CLANG_MODULE_CACHE_PATH=/private/tmp/sandy-slice7-module-cache \
swiftc native/macos/SandySensorHelper.swift \
  -o /private/tmp/sandy-slice7-build/SandySensorHelper \
  -framework AVFoundation -framework CoreGraphics \
  -framework CoreLocation -framework Foundation
# exit 0
```

Live-provider readiness:

```bash
PYTHONPATH=src:. ./.venv/bin/python scripts/phase4_live_acceptance.py
```

Observed result: screen `ready`; audio, location, vision, and physical are
`external_pending`; recovery is `manual_required`. These are not passes.

## Remaining risks and owners

| Severity | Owner | Required evidence | Blocks full Phase 4? |
|---|---|---|---|
| High | Slice 5 | macOS Screen Recording denial/revocation/display/window, microphone, and one-time location acceptance | Yes for live-provider closure |
| High | Slice 6 | Windows 10/11 native build, packaging/identity, API validation, and approved screen/microphone/location tests | Yes for cross-platform closure |
| Medium | Slice 5/6 | Live provider restart and recovery evidence | Yes where provider applies |
| Low | Phase 4 acceptance | Physical hardware evidence if hardware is claimed as applicable | Only if hardware is required |

## Final recommendation

Accept Slice 7 as repository hardening complete, but hold official Phase 4
closure at:

`HARDENING COMPLETE — WINDOWS NATIVE VALIDATION PENDING`

Do not report `PASS — PHASE 4 ACCEPTED` until the outstanding live evidence is
performed on the relevant hosts with separate explicit approval. Slice 7 is
complete; no further implementation phase was started.
