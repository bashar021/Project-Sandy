# Phase 14 — Native Permission Consent and Capability Onboarding Plan

## Fixed product decision

The absence of a permission prompt is an implementation gap in the user-facing
consent flow, not permission to weaken security. Until Phase 14 is implemented,
Sandy must continue to fail closed when permission is undetermined.

## Stage 1 — Contract reconciliation

Inspect and reuse the existing:

- `SecurityService` and permission policy;
- `PlatformAdapter` and native helper protocol;
- `CaptureSession` and bounded acquisition lifecycle;
- Phase 4 observation and provenance models;
- Phase 5 CLI/conversation routing;
- Phase 6 audit and outcome boundaries;
- Phase 6A local microphone contracts;
- Phase 13 target-device contracts.

Define only the missing contracts:

```text
PermissionRequest
  request_id
  capability
  target_device_id
  target_resource_id
  requested_scope
  maximum_duration
  data_handling_summary
  reason
  security_authorization_reference

PermissionDecision
  request_id
  user_decision: APPROVED | DECLINED | CANCELLED
  decided_at
  conversation_id

PlatformPermissionResult
  state: GRANTED | DENIED | RESTRICTED | UNDETERMINED | UNAVAILABLE | FAILED
  platform_reference
  observed_at
  provenance
```

No contract may grant capability authority. A granted OS permission is only one
input to the existing Security and session gates.

## Stage 2 — Stable macOS identity and metadata

Create the smallest supported macOS packaging path for the native helper or
host application:

- stable bundle/application identity;
- `Info.plist` usage descriptions;
- location usage description for the first reference flow;
- microphone and screen descriptions when those flows are enabled;
- documented unsigned-development and signed-release behavior;
- explicit separation between build success and permission acceptance.

The helper must never claim that an unsigned bare executable represents a
production permission identity.

## Stage 3 — Explicit permission request operation

Implement the existing protocol's `request_permission` operation behind:

1. an explicit user capability request;
2. Security authorization for the requested bounded scope;
3. a target and resource selection;
4. a user-facing consent decision;
5. a stable platform identity;
6. a typed platform result.

The operation must not start capture. Capture begins only after a fresh granted
result and a separate bounded session authorization.

## Stage 4 — Location reference implementation

Implement the location flow first:

- detect `undetermined`;
- explain approximate precision, maximum duration, and storage handling;
- request explicit user approval;
- invoke Core Location permission request through the packaged identity;
- wait for the actual OS result with a deadline;
- map denial/restriction/unavailability truthfully;
- acquire one bounded observation only after `GRANTED`;
- route the observation through existing Phase 4 freshness/provenance logic;
- delete or minimize sensitive coordinates according to the approved retention
  policy.

No continuous tracking, location history, navigation inference, or automatic
retry is included.

## Stage 5 — Reusable screen and microphone onboarding

Apply the same consent contract to:

- Screen Recording permission;
- microphone permission;
- exact display/window or microphone selection;
- bounded duration and artifact handling.

The implementation must reuse Phase 4 and Phase 6A provider/session boundaries.
It must not create separate screen or audio permission authorities.

## Stage 6 — CLI and interaction integration

Support explicit user-visible flows such as:

```text
User: Where am I?
Sandy: Location access is not enabled. May I ask macOS for approximate
        location access for one observation, up to 10 seconds?
User: Yes, allow it.
Sandy: macOS permission result: granted. I will now take one bounded reading.
```

Required behavior:

- ordinary text cannot silently trigger a permission request;
- quoted or hostile text cannot trigger one;
- “always allow” is represented as a user preference/policy request and cannot
  override OS permission, deployment ceilings, or Security restrictions;
- decline and cancellation are clear and final for the current request;
- repeated requests are bounded and do not loop.

## Stage 7 — Testing and live acceptance preparation

Automated tests must cover:

- undetermined status produces a consent proposal;
- no prompt without explicit approval;
- declined/cancelled approval produces no OS request;
- OS denial/restriction/unavailable results fail closed;
- granted permission is required before acquisition;
- permission revocation invalidates the active assumption;
- request timeout does not become granted;
- provider restart does not bypass consent;
- exact target/device binding is preserved;
- hostile model/provider/voice content cannot request permission;
- no memory, Agency, calendar, or external action is created;
- conversation isolation and audit provenance.

Live acceptance remains a separate approval for each capability and platform.

## Stage 8 — Documentation and closure

Produce:

- platform permission matrix;
- packaging and signing requirements;
- CLI/chat acceptance trail;
- denial/revocation/recovery evidence;
- sanitized permission audit records;
- limitations and unsupported platform register;
- technical acceptance matrix;
- separate owner approval and production authorization fields.

## Definition of done

Phase 14 is technically complete only when Sandy can, for each implemented
capability:

1. identify the target and requested bounded scope;
2. explain why OS permission is needed;
3. obtain explicit user approval;
4. request permission through a stable platform identity;
5. wait for and record the real OS result;
6. acquire only after Security, OS permission, and session checks pass;
7. fail safely on decline, revocation, timeout, or provider failure;
8. preserve provenance and minimize sensitive data;
9. pass deterministic tests and separately authorized live acceptance.

No unsupported live provider is marked PASS merely because the consent layer
exists.
