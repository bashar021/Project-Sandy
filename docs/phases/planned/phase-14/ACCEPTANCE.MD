# Phase 14 — Acceptance

**Status:** Planning only; no Phase 14 implementation or live acceptance has
been performed.

## Technical acceptance matrix

| Requirement | Status | Required evidence |
|---|---|---|
| Stable macOS application identity | NOT_TESTED | Bundle/build inspection |
| Usage descriptions present | NOT_TESTED | `Info.plist` inspection |
| Undetermined permission creates a proposal | NOT_TESTED | Deterministic CLI test |
| No prompt without explicit approval | NOT_TESTED | Consent-boundary test |
| User decline/cancel is fail-closed | NOT_TESTED | CLI and service tests |
| OS grant is target-bound | NOT_TESTED | Native adapter test |
| Location one-shot acquisition | NOT_TESTED | Authorized macOS live test |
| Revocation invalidates access | NOT_TESTED | Live permission test |
| Timeout/restart recovery | NOT_TESTED | Lifecycle tests |
| Screen consent reuse | NOT_TESTED | Screen adapter tests |
| Microphone consent reuse | NOT_TESTED | Phase 6A integration tests |
| Hostile input cannot request permission | NOT_TESTED | Security/ingress tests |
| No sensitive diagnostic leakage | NOT_TESTED | Privacy scan |
| No new authority or persistence store | NOT_TESTED | Architecture audit |

## Live acceptance authorization

Each capability requires separate owner authorization identifying the target,
maximum duration, data handling, OS permission, and deletion policy. No live
location, microphone, or screen permission request is authorized by this
planning document.

## Explicit exclusions

- Windows, Linux, mobile, and watch native permission acceptance;
- continuous/background capture;
- remote permission delegation;
- external providers;
- production deployment;
- automatic Agency actions.

## Exit status fields

```text
PHASE_14_TECHNICAL_RESULT = NOT_TESTED
PHASE_14_OWNER_SIGN_OFF = PENDING
PHASE_14_PRODUCTION_AUTHORIZATION = NOT_AUTHORIZED
```
