# Phase 6A — Local Voice and Sensor Capability Foundation

**Status:** Planned — implementation not started  
**Phase position:** Immediately after Phase 6 and before the later intelligence
phases  
**Primary output:** A safe, bounded local voice and microphone capability that
extends Sandy without creating a new authority system.

## Purpose

Phase 6A adds practical local voice interaction to Sandy's completed core. It
establishes the first real microphone-provider path, explicit local device
selection, bounded capture, push-to-talk interaction, speech-ingress trust, and
audio provenance.

It is intentionally local. The complete cross-device and remote-capability
architecture belongs to Phase 13.

## What Phase 6A adds

- Local microphone discovery.
- Stable local microphone IDs.
- Default, preferred, and explicit microphone selection.
- macOS microphone permission handling as the first real adapter.
- Five-second bounded local capture.
- Capture expiry and cancellation.
- Permission revocation handling.
- Artifact validation and cleanup.
- Truthful termination evidence.
- Push-to-talk interaction.
- Speech-to-text provider boundary.
- Transcript confidence, timestamps, and provenance.
- Ambient and overheard speech isolation.
- Device-scoped local source metadata.
- Future-compatible interaction-mode contracts.

## What Phase 6A does not add

Phase 6A does not implement:

- remote device pairing;
- device-to-device transport;
- remote microphone control;
- internet relay;
- complete distributed device registry;
- automatic authority migration;
- unrestricted background listening;
- independent voice authorization;
- automatic external Agency actions from speech;
- silent microphone substitution;
- production deployment.

## Authority and reuse

Phase 6A reuses:

- Phase 4 audio and observation contracts;
- Phase 5 conversation and interaction routing;
- Phase 6 Security and Agency authorization;
- existing persistence and runtime recovery;
- Gate 2 observability;
- Stage F backup, restart, and operational boundaries.

It must not introduce a second Security authority, Agency executor, persistence
store, voice authorization system, or recovery engine.

## Local interaction flow

```text
Push-to-talk or typed request
        ↓
Local audio provider
        ↓
Bounded AudioArtifact
        ↓
Speech provider, if configured
        ↓
Untrusted transcript boundary
        ↓
Existing interaction and intent routing
        ↓
Security and Agency policy
        ↓
Answer, clarification, proposal, or safe refusal
```

Wake-word interaction may be added only where the operating system and selected
provider support it without bypassing background-execution or privacy controls.

## Safety behavior

Sandy must not:

- claim to have heard audio without a trusted provider;
- treat ambient speech as an authenticated command;
- use a transcript as an approval;
- save raw audio to general logs;
- record beyond the approved duration;
- switch microphones after authorization;
- claim capture stopped without termination evidence;
- convert an audio observation into an external action automatically.

## Acceptance focus

Phase 6A must demonstrate:

1. Exact local microphone selection.
2. Permission denial and revocation handling.
3. Five-second bounded capture.
4. Cancellation and expiry.
5. Artifact validation and deletion.
6. Provider failure and restart recovery.
7. Speech provenance and transcript trust.
8. Existing Security and Agency boundary preservation.
9. No unauthorized action from voice.
10. Full regression and Stage F non-regression.

Real microphone acceptance requires separate owner authorization identifying the
microphone, duration, data handling, OS permission, and deletion policy.

## Current status

```text
PHASE_6A = PLANNED
IMPLEMENTATION = NOT_STARTED
TECHNICAL_ACCEPTANCE = NOT_TESTED
LIVE_MICROPHONE_ACCEPTANCE = BLOCKED
OWNER_APPROVAL = PENDING
PRODUCTION_ELIGIBILITY = NOT_AUTHORIZED
```
