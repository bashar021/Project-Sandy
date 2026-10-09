# Phase 13 — Multi-Device Sandy & Remote Capability Orchestration

**Status:** Planned — implementation not started  
**Phase position:** After Phase 12  
**Primary output:** One trusted Sandy assistant operating across accepted
desktops, laptops, phones, tablets, smartwatches, Bluetooth peripherals, and
future device classes.

## Purpose

Phase 13 turns Sandy's long-term multi-device architecture into an accepted
distributed capability system. It allows a trusted device to request a
bounded capability on another trusted device while preserving one Sandy
identity, one Security authority, one Agency authority, one persistence
authority, and one recovery model.

Example:

```text
User on phone:
    “Sandy, record for five seconds from the USB microphone on my desktop.”

Sandy authority:
    resolves the desktop, microphone, permission, scope, and session

Desktop:
    performs the bounded local capture

Sandy:
    reports confirmed, failed, interrupted, or unknown evidence
```

## What Phase 13 adds

- Stable device and installation identity.
- Explicit pairing and trusted registration.
- Credential storage, rotation, expiry, suspension, and revocation.
- Authenticated device transport.
- Versioned capability and permission advertisement.
- Exact device, microphone, and sensor selection.
- Cross-device bounded capture sessions.
- Durable remote command identity and deduplication.
- Target-local OS permission and consent enforcement.
- Offline companion behavior and reconnection reconciliation.
- Cross-device response routing.
- Artifact transfer, retention, deletion, and provenance.
- Platform adapters and companion applications.
- Resource arbitration and concurrency control.
- Future authority migration as a separately gated capability.

## What Phase 13 reuses

Phase 13 extends, but does not replace:

- Phase 1 identity, runtime, and persistence foundations;
- Phase 3 memory, graph, provenance, and privacy contracts;
- Phase 4 observation, provider, freshness, and artifact boundaries;
- Phase 5 interaction, voice, conversation, and response routing;
- Phase 6 Security, Agency, idempotency, verification, and recovery;
- Phase 6A local voice and sensor capability contracts;
- Stage F observability, backup, restart, and operational safeguards;
- Phase 7–12 governance, reasoning, life, professional, multi-agent, and unified-system contracts.

## Authority model

Phase 13 uses one active trusted Sandy authority at a time.

```text
Companion or sensor device
        ↓ request or observation
Authenticated transport
        ↓
Sandy authority
        ↓ Security and Agency
Exact target device and capability
        ↓
Target-local provider and permission
```

Companion and sensor devices cannot independently create:

- Security decisions;
- Agency approvals;
- durable memories;
- privileged remote sessions;
- external action authority.

## Platform model

Phase 13 does not promise identical behavior on every platform. Each platform
must separately satisfy its own:

- permission model;
- background-execution rules;
- sensor APIs;
- credential storage;
- lifecycle behavior;
- resource constraints;
- live acceptance requirements.

Unsupported behavior must be reported as unsupported or deferred. Sandy must not
bypass operating-system privacy restrictions.

## Safety boundary

The following are prohibited:

- silent microphone or sensor substitution;
- unrestricted background recording;
- treating transport acknowledgement as physical success;
- automatic replay after unknown effects;
- independent Agency authorities per device;
- unauthorized offline privileged operations;
- automatic authority migration;
- raw sensor transfer by default;
- production deployment without separate authorization.

## Phase 13 relationship to Phase 6A

Phase 6A is the local foundation:

- local microphone discovery;
- local selection;
- local permission;
- bounded local capture;
- push-to-talk;
- transcript trust;
- local provenance.

Phase 13 extends those contracts across trusted devices. It must not force
Phase 6A to depend on remote pairing, internet relay, or distributed authority.

## Main acceptance question

Phase 13 is successful only when Sandy can answer all of these truthfully:

1. Which device issued the request?
2. Which device is the target?
3. Which exact capability and sensor were authorized?
4. Is the target device currently available?
5. Did target-local permission allow the operation?
6. Did the bounded session start and terminate?
7. Was the artifact transferred, retained, or deleted?
8. What evidence proves the result?
9. Did any unknown effect remain unknown?
10. Can the operation recover safely after disconnect or restart?

## Current status

```text
PHASE_13 = PLANNED
IMPLEMENTATION = NOT_STARTED
TECHNICAL_ACCEPTANCE = NOT_TESTED
OWNER_APPROVAL = PENDING
PRODUCTION_ELIGIBILITY = NOT_AUTHORIZED
```
