# Multi-Device Capability Evolution Register

| ID | Capability | Current status | Phase 6A | Future destination | External dependency | Fallback / re-entry trigger |
| --- | --- | --- | --- | --- | --- | --- |
| MD-01 | Device identity and registration | `PLANNED` | Local source metadata only | Phase 13 / MD-1 | Device-key storage | Local single-device identity; re-enter when pairing is approved |
| MD-02 | Credential rotation/revocation | `PLANNED` | No | Phase 13 / MD-1 | Secure platform storage | Authority rejects unknown devices; re-enter with credential design |
| MD-03 | Authenticated device transport | `PLANNED` | No | Phase 13 / MD-2 | Transport implementation | Local process boundary; re-enter when multi-device transport is selected |
| MD-04 | Capability negotiation | `PLANNED` | Local provider metadata | Phase 13 / MD-3 | Platform capability discovery | Explicit local provider registration |
| MD-05 | Multi-device microphone selection | `PLANNED` | Local selection | Phase 13 / MD-3 | Device/provider access | Ask user for local microphone |
| MD-06 | Remote bounded capture | `PLANNED` | Local capture only | Phase 13 / MD-4 | Target device and OS permissions | No remote capture |
| MD-07 | Remote command idempotency | `PLANNED` | Local command/session IDs | Phase 13 / MD-4 | Durable command store | Reject duplicate local requests |
| MD-08 | Offline companion behavior | `PLANNED` | Typed local fallback only | Phase 13 / MD-4/MD-5 | Offline policy | Show unavailable; no privileged mutation |
| MD-09 | Artifact transfer and deletion | `PLANNED` | Local artifact lifecycle | Phase 13 / MD-5 | Authenticated channel/storage | Keep artifact local and delete after policy |
| MD-10 | Voice wake-word interaction | `PLANNED` | Push-to-talk first | Phase 6A / Phase 13 | OS background permission | Typed or push-to-talk mode |
| MD-11 | Speech transcription | `IMPLEMENTED_NOT_LIVE_ACCEPTED` | Required where provider selected | Phase 6A / Phase 13 | Real provider | Store explicit unknown/unsupported result |
| MD-12 | macOS microphone provider | `PLANNED` | Required | Phase 6A | macOS permission and native API | Audio unavailable until permission/provider exists |
| MD-13 | Windows/Linux/mobile/watch providers | `PLANNED` | No | Phase 13 / MD-6 | Host, SDK, OS permissions, hardware | Platform reports unsupported/deferred |
| MD-14 | Cross-device response routing | `PLANNED` | No | Phase 13 / MD-5 | Trusted destination | Respond locally on requesting device |
| MD-15 | Resource arbitration | `PLANNED` | Local one-session limits | Phase 13 / MD-5/MD-6 | Battery/storage/network policy | Reject excess concurrent sessions |
| MD-16 | Authority migration | `PLANNED` | Explicitly excluded | Phase 13 / MD-7 | State transfer and owner gate | Retain one authority; no automatic migration |

## Acceptance requirements

Every row requires deterministic tests, platform/live evidence where
applicable, privacy/security review, owner authorization where sensitive, and a
recorded production-eligibility decision. Missing hardware or providers makes a
row deferred or blocked, never passed.
