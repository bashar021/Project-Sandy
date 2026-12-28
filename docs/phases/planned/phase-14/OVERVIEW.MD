# Phase 14 — Native Permission Consent and Capability Onboarding

**Status:** Planned — implementation not started  
**Phase position:** Future phase after the current local operational scope  
**Production impact:** Non-blocking for the limited first release defined in `docs/releases/first-local-release/SCOPE.MD`; native capabilities remain excluded and safely unavailable until separately implemented and accepted

## Requirement and aim

Sandy already has provider-neutral observation contracts, security policy,
bounded sessions, and fail-closed behavior for screen, microphone, and
location capabilities. The missing capability is the user-facing consent
journey when an operating system reports that permission is `undetermined`.

This phase will let Sandy explain the permission requirement, obtain explicit
user approval, invoke the platform's permission request through a stable
application identity, and continue only after the operating system reports a
granted result.

The aim is a reusable permission-onboarding layer that works across supported
platforms without creating a second Security authority, provider router,
session engine, or execution system.

## User experience target

```text
User explicitly requests a capability
        ↓
Sandy checks target-local permission
        ↓
Permission is undetermined
        ↓
Sandy explains capability, target, duration, and data handling
        ↓
User explicitly approves or declines
        ↓
Platform adapter requests OS permission using stable app identity
        ↓
OS reports granted / denied / restricted / unavailable
        ↓
Sandy starts a bounded session only when all gates pass
```

The current safe behavior remains valid before this phase: an undetermined,
denied, revoked, or unavailable permission produces a truthful non-acquisition
result and never triggers a hidden prompt or background capture.

## Scope

- Stable native application/helper identity for permission prompts.
- Platform usage-description metadata and packaging requirements.
- Explicit `request_permission` capability operation.
- Security-authorized consent proposal and user decision recording.
- Target-local OS permission request and result reconciliation.
- CLI and future voice-compatible consent wording.
- Location permission onboarding as the first reference flow.
- Reusable contracts for screen and microphone onboarding.
- Denial, cancellation, revocation, retry, and recovery behavior.
- Sanitized provenance and audit evidence.

## Explicit non-goals

- Background recording or continuous location tracking.
- Automatic permission approval.
- Permission requests triggered by model output, quoted content, ambient audio,
  or provider data.
- Remote permission bypass through Phase 13 transport.
- A second authorization or Security service.
- Automatic external actions.
- Production deployment or live acceptance of native providers.

## Relationship to existing phases

- **Phase 4:** owns observation/provider contracts and remains partially
  accepted until its separate live-provider gates are completed.
- **Phase 6A:** owns local microphone discovery, selection, bounded capture,
  and speech ingress; this phase supplies reusable consent onboarding rather
  than replacing those contracts.
- **Phase 13:** owns trusted multi-device routing; permission is always
  requested and enforced on the target device.
- **Phase 6:** remains the sole Security and Agency authority.

## Current status

```text
PHASE_14 = PLANNED
IMPLEMENTATION = NOT_STARTED
TECHNICAL_ACCEPTANCE = NOT_TESTED
OWNER_APPROVAL = PENDING
PRODUCTION_BLOCKER = NO — current fail-closed behavior is preserved
```
