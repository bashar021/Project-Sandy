# Phase 6A — Local Hybrid Voice

**Status:** Planned — documentation only; no runtime implementation authorized

**Placement:** Immediately after Phase 6 and before the later reasoning and
intelligence phases where local voice interaction is useful.

**Depends on:** Phase 4 audio contracts and provider boundaries, Phase 5
interaction/communication boundaries, Phase 6 Security/Agency/recovery, and
Stage F local operational guarantees.

**Does not depend on:** remote device pairing, internet relay, distributed
authority migration, or a complete multi-device registry.

## Purpose

Phase 6A adds a practical single-device hybrid voice capability to the
completed Sandy foundation without prematurely implementing advanced local
sensing or the distributed-device architecture.

It establishes a real local microphone path, bounded capture, push-to-talk,
speech ingress, transcript trust, optional text-to-speech, and local
provenance. Typed and voice turns use the same existing conversation service.

## Required scope

1. Local microphone discovery and exact selection.
2. macOS microphone permission handling as the first concrete adapter.
3. Bounded local microphone capture.
4. Local expiry, cancellation, cleanup, and truthful termination evidence.
5. Push-to-talk through an approved application or OS interaction.
6. Speech-to-text through the existing provider boundary where selected.
7. Untrusted transcript normalization and trusted ingress.
8. Existing Phase 6 intent routing and Security/Agency authorization.
9. Optional text-to-speech response boundary, if runtime support is available.
10. Minimal device-scoped source and provenance metadata.

## Explicit exclusions

- Remote device pairing and control.
- Internet relay or distributed transport.
- Automatic authority migration.
- Independent voice authorization.
- Wake-word, always-listening, and unrestricted background listening (Phase 6A2).
- Permanent raw-audio retention.
- Silent microphone substitution.
- Live external Agency actions created by speech.
- Windows, Linux, iOS, Android, and smartwatch live providers unless separately scheduled.
- Local non-audio sensors and advanced voice behavior (Phase 6A2).

## Stages

### Stage 1 — Local audio contract reconciliation

Map the existing `AudioSourceProvider`, `AudioProviderRouter`,
`AudioObservationService`, artifact contracts, Phase 4 permission/session
contracts, and Phase 6 ingress/security boundaries. Add only compatible fields
for local device and source identity.

### Stage 2 — Local microphone discovery and selection

Enumerate microphones, expose stable local IDs, support default/preferred and
explicit selection, reject ambiguous selections, and fail closed when the
preferred device disappears.

### Stage 3 — macOS permission and bounded capture

Implement the first real native microphone provider with permission state,
five-second bounded capture, cancellation, expiry, revocation handling,
artifact validation, cleanup, and truthful termination evidence.

### Stage 4 — Push-to-talk and speech ingress

Add explicit push-to-talk interaction, transcription-provider registration,
source-device metadata, confidence, timestamps, ambient-speech handling, and
untrusted transcript normalization.

### Stage 5 — Intent and safety integration

Route voice requests through existing Phase 5 interaction and Phase 6 action
ingress. Read-only requests may answer immediately when supported. Sensitive
requests require the existing authorization and approval lifecycle.

### Stage 6 — Spoken response and local acceptance

Add optional text-to-speech through a provider boundary, preserve a typed
response when it fails, then test restart, permission revocation, provider
failure, cancellation races, cleanup, privacy-safe diagnostics, and
compatibility with Stage F Gates 1–5.

## Reusable ownership

| Concern | Existing owner | Phase 6A use |
| --- | --- | --- |
| Security and permissions | `SecurityService` and Phase 4 permission policy | No new authority |
| Action ingress | Phase 6 `Phase6ActionService` / existing Agency | Speech creates requests only |
| Audio contracts | Phase 4 audio context package | Extend, do not duplicate |
| Persistence | `SandyState` / `PersistenceService` | Existing persistence only |
| Conversation | Phase 5 interaction/conversation services | Voice turn continuity |
| Preferences | Existing preference lifecycle | Device-scoped local preferences |
| Recovery | Existing runtime and Gate 4 recovery | Provider/session recovery |
| Diagnostics | Gate 2 observability | Sanitized provider events |

## Exit output

Sandy can receive a bounded voice interaction on the local host, resolve an
approved local microphone, produce validated audio/transcript evidence, answer
or clarify safely, and preserve all existing Security, Agency, persistence,
privacy, and recovery guarantees.
