# Phase 6A — Local Voice and Sensor Acceptance

**Status:** Planning only; owner approval and live microphone authorization are
pending.

## Technical acceptance matrix

| ID | Requirement | Status before implementation |
| --- | --- | --- |
| 6A-01 | Existing audio contracts reconciled without duplicate authority | `NOT_TESTED` |
| 6A-02 | Local microphones enumerate with stable IDs | `NOT_TESTED` |
| 6A-03 | Default/preferred/explicit selection is deterministic | `NOT_TESTED` |
| 6A-04 | Exact microphone is bound to the approved session | `NOT_TESTED` |
| 6A-05 | macOS permission denial/revocation is truthful | `NOT_TESTED` |
| 6A-06 | Capture is bounded to five seconds for initial acceptance | `NOT_TESTED` |
| 6A-07 | Cancellation and expiry are enforced | `NOT_TESTED` |
| 6A-08 | Timeout does not claim termination without evidence | `NOT_TESTED` |
| 6A-09 | Invalid/incomplete artifacts are rejected and cleaned | `NOT_TESTED` |
| 6A-10 | Provider restart and recovery are safe | `NOT_TESTED` |
| 6A-11 | Push-to-talk ingress is explicit | `NOT_TESTED` |
| 6A-12 | Transcript confidence, timestamps, and provenance survive | `NOT_TESTED` |
| 6A-13 | Untrusted transcript cannot create authority | `NOT_TESTED` |
| 6A-14 | Existing Security and Agency boundaries remain authoritative | `NOT_TESTED` |
| 6A-15 | Phase 1–6 regression and Stage F non-regression pass | `NOT_TESTED` |
| 6A-16 | Live macOS microphone acceptance | `EXTERNALLY_DEFERRED` |

## Deterministic scenarios

Test zero, one, and multiple microphones; preferred-device removal; permission
denial; revocation during capture; session expiry; cancellation races; provider
failure; invalid artifact; late callback; duplicate stop; restart; transcript
trust; privacy-safe diagnostics; and no Agency execution from speech.

## Live scenario

The live test requires separate owner authorization identifying the microphone,
maximum duration, temporary storage, deletion policy, and OS permission. The
initial live test is one five-second recording with no upload or external
action.

## Exit condition

Phase 6A can close only when the deterministic matrix passes, applicable live
evidence is recorded, external dependencies are classified explicitly, and
Phase 1–6 behavior remains regression-safe.
