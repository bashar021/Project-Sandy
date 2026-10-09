# Project Sandy — Phase 4 Deferred Native-Provider Work Register

**Decision:** Continue later phases while deferring the remaining native
provider and live hardware gates.

**Phase 4 status:** `PHASE 4 — IMPLEMENTATION PARTIAL / FINAL ACCEPTANCE DEFERRED`

This register preserves the original Phase 4 acceptance requirements. A
deferred item is not a passed item, and no skipped or simulated test is being
reclassified as live evidence.

## Deferred blockers

| ID | Work item | Acceptance requirement | Dependency | Status |
|---|---|---|---|---|
| P4-NATIVE-01 | Windows Graphics Capture | Implement WGC with exact display/window binding; no silent GDI substitution; bounded capture, cancellation, cleanup, and typed consent failures | Windows build host, SDK, WinRT/Direct3D interop, application identity | Deferred — implementation incomplete |
| P4-NATIVE-02 | Windows native builds | Restore and build x64; build ARM64 if retained in the support matrix | Windows .NET/SDK environment | Deferred — unverified |
| P4-NATIVE-03 | macOS session expiry/revocation | Prove expiry, permission revocation, late-callback rejection, and truthful termination state | macOS native lifecycle test environment | Deferred — verification pending |
| P4-NATIVE-04 | macOS microphone/location lifecycle | Prove native cancellation, crash handling, artifact cleanup, and recovery without real data in ordinary CI | macOS native helper and permission test environment | Deferred — verification pending |
| P4-NATIVE-05 | Six live acceptance gates | Run separate approved macOS/Windows screen, microphone, and location gates | Appropriate hosts, hardware, and explicit approvals | Deferred — not authorized/performed |
| P4-NATIVE-06 | Native recovery evidence | Prove cancellation, provider crash/restart, revocation, and artifact cleanup | Real provider environments | Deferred — evidence pending |
| P4-NATIVE-07 | Formal sign-off | Record final user sign-off after all applicable gates pass | Completed acceptance matrix | Deferred — Phase 4 remains open |

## Preserved evidence

The following remain authoritative and are not deleted or weakened:

- `ACCEPTANCE.MD`
- `EXIT.MD`
- `LIVE_PROVIDER_ACCEPTANCE.MD`
- `SLICE_5R_MACOS_NATIVE_REMEDIATION.MD`
- `SLICE_6R_WINDOWS_NATIVE_IMPLEMENTATION.MD`
- `SLICE_7R_FINAL_ACCEPTANCE_GATE.MD`
- existing provider boundary and security tests

Repository contracts and deterministic tests may support later development,
but they do not satisfy live hardware acceptance.

## Continuation rule

Phase 5 and Phase 6 work may proceed only when it does not require unverified
native capture. Any feature depending on live screen, microphone, location,
or physical observation must remain blocked or use a safe unavailable/unknown
path. No simulated observation may be presented as live evidence.

Phase 6 must continue to use the existing Security and Agency authorities;
this deferral does not authorize a new permission or execution system.

## Reopening Phase 4

Reopen this register only through a separate task explicitly authorizing native
provider remediation or live acceptance. The reopening task must identify the
target host, capability, approval scope, test duration, evidence handling, and
cleanup requirements before any sensitive acquisition occurs.
