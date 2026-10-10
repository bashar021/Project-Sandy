# Phase 6A execution plan — local hybrid voice

## Requirement and aim

Enable one person to talk to Sandy on the current device while retaining the
same safe conversation, memory, Security, and Agency behavior as typed chat.
This is a push-to-talk feature, not background listening and not remote-device
control.

## Frozen scope

1. Discover local microphones with stable IDs.
2. Select an explicit, preferred, or default microphone; ask rather than
   silently substituting a missing preferred device.
3. Request macOS microphone permission only after a user-initiated,
   Security-authorized request.
4. Capture audio for a bounded approved duration, with cancellation, expiry,
   artifact validation, provenance, and deletion.
5. Transcribe through a configured speech provider and label transcript source,
   confidence, time, and trust correctly.
6. Feed trusted voice turns into the existing conversation service, optionally
   continuing the selected typed conversation.
7. Produce an optional text-to-speech response while always preserving the
   normal text reply.
8. Prevent voice/transcript content from becoming approval or execution
   authority.

## Delivery stages

| Stage | Output | Acceptance evidence |
| --- | --- | --- |
| 0 | Contract and existing-owner audit | ownership map; no duplicate authority |
| 1 | Local device registry/selection | zero/one/many devices; preferred removal |
| 2 | macOS permission and bounded capture | denial, cancellation, expiry, cleanup tests |
| 3 | Audio artifact and transcription adapter | provenance, invalid artifact, provider failure tests |
| 4 | Push-to-talk conversation ingress | same-conversation text/voice continuity; hostile transcript tests |
| 5 | Optional spoken response | typed fallback and bounded output tests |
| 6 | Local acceptance | explicit live microphone approval, regression, runbook |

Each stage needs explicit approval before sensitive live capture. Stages 0–5
use fakes or non-sensitive adapter checks unless separately authorized.

## Non-negotiable safety rules

- No capture without explicit user request, Security authorization, and OS
  permission.
- No microphone substitution after authorization.
- No wake-word or background recording.
- No raw audio or transcript in general diagnostics.
- Ambient, imported, or unknown-speaker transcripts cannot save memory,
  approve an action, or dispatch Agency work.
- Audio/transcript failure never removes typed chat.

## Definition of done

Phase 6A is technically ready only when the selected local microphone can be
used through push-to-talk to produce a bounded, traceable transcript and a
safe text response; optional speech output has a typed fallback; and a
separately authorized live macOS test passes. Phase 6A does not close Phase 13
or Phase 6A2.

## Deferred to Phase 6A2 or Phase 13

- Wake-word, background voice, and advanced interruption management: Phase 6A2.
- Screen/camera/location and other local sensor expansion: Phase 6A2.
- Remote microphone control, pairing, and cross-device sessions: Phase 13.
