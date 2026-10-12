# Phase 6A — Local Hybrid Voice Acceptance

**Status:** Local microphone selection, identified permission prompting,
bounded capture, local Whisper wiring, and CLI push-to-talk are implemented.
The selected local Kokoro-ONNX model is installed and can synthesize local WAV
artifacts. Full live English/Hindi/Hinglish playback and device acceptance
remain pending.

## Technical acceptance matrix

| ID | Requirement | Status before implementation |
| --- | --- | --- |
| 6A-01 | Existing audio contracts reconciled without duplicate authority | `PASS` — existing Phase 4 contracts reused |
| 6A-02 | Local microphones enumerate with stable IDs | `PASS` — `SandySensorHelper.discover`; live MacBook Pro Microphone evidence recorded 2026-10-10 |
| 6A-03 | Default/preferred/explicit selection is deterministic | `PASS` — `test_voice_device_service_uses_system_default_then_persists_exact_choice` |
| 6A-04 | Exact microphone is bound to the approved session | `PASS` — `test_phase6a_requires_exact_microphone_and_five_second_bound` |
| 6A-05 | Explicit macOS microphone permission request is truthful | `PASS` — identified `com.basharalam.sandy.voice` helper returned `granted`; denial/revocation live trail remains `NOT_TESTED` |
| 6A-06 | Capture is bounded to five seconds for initial acceptance | `PASS` — `test_phase6a_requires_exact_microphone_and_five_second_bound` |
| 6A-07 | Cancellation and expiry are enforced | `PASS` — `test_phase6a_expiry_cancels_active_operation_without_claiming_success` |
| 6A-08 | Timeout does not claim termination without evidence | `PASS` — existing termination-unconfirmed lifecycle tests |
| 6A-09 | Artifact/transcription boundary is provider-neutral and provenance-preserving | `PASS` — transient WAV validation and `test_phase6a_voice_service.py` |
| 6A-10 | Provider restart and recovery are safe | `NOT_TESTED` |
| 6A-11 | Push-to-talk ingress is explicit | `PASS` — `/voice` and the fixed-token Control+Option+Space helper route only through the existing conversation path; cross-application live hotkey acceptance remains `NOT_TESTED` |
| 6A-12 | Transcript confidence, timestamps, and provenance survive | `PASS` — existing audio-boundary and Phase 6A voice-service tests |
| 6A-13 | Untrusted transcript cannot create authority | `PASS` — Phase 5 voice-trust boundary plus `test_phase6a_voice_service.py` |
| 6A-14 | Existing Security and Agency boundaries remain authoritative | `PASS` — device selection reuses Security configuration authorization; voice approval terms require typed confirmation |
| 6A-15 | Phase 1–6 regression and Stage F non-regression pass | `NOT_TESTED` — full suite currently executing after voice changes |
| 6A-16 | Live macOS microphone acceptance | `PARTIAL` — permission granted and exact five-second WAV capture/deletion passed; live transcription/revocation/disconnection remain `NOT_TESTED` |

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

## Remaining implementation blockers

- Complete the live local Kokoro-ONNX spoken-response trail; synthesis is
  wired and locally verified, but physical playback acceptance remains open.
- Run the live Whisper transcription trail for English, Hindi, and Hinglish.
- Run the live Kokoro spoken-response trail for English, Hindi, and Hinglish.
- Test permission denial/revocation, selected-device disconnection, provider
  restart, and Control+Option+Space from another foreground application.
- Complete the full regression after all local model integrations.
