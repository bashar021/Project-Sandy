# Sandy Agent TODO Register

This register records intentionally deferred work so future agents pick it up
in the correct phase instead of expanding a completed contract or creating a
duplicate authority.

## Phase 4 native-provider deferral

Phase 4 status is:

`PHASE 4 — IMPLEMENTATION PARTIAL / FINAL ACCEPTANCE DEFERRED`

The detailed register is maintained in
`docs/phases/Sandy_Phase_4_Roadmap/PHASE_4_DEFERRED_WORK_REGISTER.MD`.

Deferred items:

- Windows Graphics Capture implementation with exact target binding; GDI is
  not an approved substitute.
- Windows x64/ARM64 native build validation according to the supported matrix.
- macOS session-expiry and permission-revocation verification.
- macOS microphone and location native lifecycle tests.
- Six separate live screen, microphone, and location acceptance gates across
  macOS and Windows.
- Native cancellation, crash recovery, and artifact-cleanup evidence.
- Formal Phase 4 user sign-off.

These are not completed requirements. Do not remove them, weaken them, or
represent simulated/provider-boundary tests as live acceptance.

## Deferred from Phase 4 Temporal Context

| Item | Owner | Status | Boundary |
| --- | --- | --- | --- |
| Meeting attendance inference | Phase 4 Stage 10 — Fusion | Pending | Combine calendar with application, screen, audio, or location evidence; never infer attendance from calendar alone. |
| Calendar + screen + audio/location fusion | Phase 4 Stage 10 — Fusion | Pending | Produce explainable claims with supporting and conflicting observation IDs. |
| Complex confidence scoring | Phase 4 Stage 10 — Fusion | Pending | Keep the Temporal Adapter deterministic; scoring belongs to cross-source fusion. |
| Sophisticated evidence conflict resolution | Phase 4 Stage 10 — Fusion | Pending | Preserve conflicts and uncertainty; do not let the temporal adapter choose between unrelated sources. |
| Recurrence resolution | Calendar provider responsibility | Pending | Providers must return normalized occurrences; Sandy must not build a second recurrence engine. |
| Long-term temporal history and reasoning | Future intelligence/history phase | Deferred | Requires a future history and reasoning design; it is not needed to close Phase 4 temporal context. |

## Implementation rules for future agents

1. Do not move attendance inference, confidence scoring, or cross-source
   correlation into `TemporalContextAdapter`.
2. Do not add a second calendar, memory, graph, or authority store.
3. Every derived fusion claim must retain source and observation IDs.
4. Unknown, stale, invalid, unavailable, and conflicting states must remain
   representable.
5. Do not add mock providers. Use real provider adapters or deterministic
   contract tests that do not pretend to be live external evidence.
6. Reconcile this register with the active phase roadmap before implementation.

## Digital Environment items not closable without real external access

| Item | Owner | Status | Reason |
| --- | --- | --- | --- |
| macOS Accessibility permission-denied/revocation acceptance | Phase 4 live-provider gate | External acceptance pending | Requires changing the host's Privacy & Security permission while Sandy is running. |
| Windows/Linux/remote digital providers | Later provider integration phases | Future | No provider credentials or remote-device transport is part of the current project. |
| Real account integrations | Provider-specific integration phase | Future | Requires explicit OAuth/provider configuration; credentials must never enter Context State. |
| Live service degradation/recovery matrix | Phase 4 live-provider gate | External acceptance pending | Requires real integrated services to fail, recover, and be restarted. |
| Cross-device presence and identity correlation | Future fusion phase | Deferred | Intentionally outside the bounded Digital Environment contract. |

## Screen-capability items outside the current Phase 4 implementation slice

The following screen requirements remain tracked, but are not silently marked
complete by the provider boundary alone:

| Item | Owner | Status | Reason |
| --- | --- | --- | --- |
| Live macOS permission denial and post-start revocation acceptance | Phase 4 live-provider gate | External acceptance pending | Requires changing Screen Recording permissions on the host. |
| Real multi-display and current-window acceptance | Phase 4 live-provider gate | External acceptance pending | Requires an actual multi-display/window environment. |
| Vision/OCR provider chain from ScreenshotArtifact to observation | Phase 4 perception integration | Pending provider selection | Requires a real vision/OCR provider; no fabricated image interpretation is allowed. |
| Artifact-to-fusion explanation across calendar, digital, and screen evidence | Phase 4 Stage 10 Fusion | Pending | The capture provider must not infer attendance or semantic activity by itself. |
| Advanced screenshot-derived situation inference | Future Fusion/Intelligence work | Deferred | Screen text and vision output remain untrusted evidence and cannot create execution authority. |
| Real VisionProvider integration and live image acceptance | Phase 4 perception gate | External acceptance pending | Requires a selected real vision provider and real image/screenshot evidence; the core boundary intentionally contains no mock provider. |
| Real microphone/audio and speech providers with live acceptance | Phase 4 perception gate | External acceptance pending | Requires microphone permission and a selected real speech provider; the boundary intentionally contains no mock audio or transcription provider. |

## External Phase 4 acceptance dependencies

| Item | Owner | Status | Why it remains external |
| --- | --- | --- | --- |
| Change and validate macOS Screen Recording permissions | Phase 4 live acceptance | Pending | Requires changing Privacy & Security settings on the real Mac. |
| Access real macOS location data | Phase 4 live acceptance | Pending | Requires Location Services permission and a real location provider. |
| Capture real microphone audio | Phase 4 live acceptance | Pending | Requires microphone permission and an actual audio source. |
| Run a real transcription provider | Phase 4 live acceptance | Pending | Requires a configured speech provider; no mock transcription is acceptable for closure. |
| Run a real vision provider on actual images | Phase 4 live acceptance | Pending | Requires a configured vision-capable provider and real artifacts. |
| Test physical sensors/devices | Phase 4 live acceptance | Pending/optional | Requires available real hardware; generic physical contracts do not require hardware. |
| Prove live provider restart/recovery | Phase 4 live acceptance | Pending | Requires stopping/restarting real providers and observing recovery. |

## Phase 14 — Native permission-consent onboarding

The current native helpers safely fail closed when macOS permission is
`undetermined`, but the explicit user-facing permission request flow is not yet
implemented. Track it as Phase 14 work; do not treat it as a permission bypass
or weaken the current Phase 4 acceptance boundary.

| Item | Owner | Status | Scope |
| --- | --- | --- | --- |
| Stable macOS helper/application identity | Phase 14 | Deferred | Bundle identity, usage descriptions, and release packaging requirements. |
| Explicit `request_permission` operation | Phase 14 | Deferred | Security-authorized, user-approved OS permission request; no capture by itself. |
| Location permission onboarding | Phase 14 | Deferred | Core Location request, result reconciliation, one-shot bounded acquisition. |
| CLI/chat consent flow | Phase 14 | Deferred | Explain scope, ask approval, handle decline/cancel, and avoid implicit prompts. |
| Screen and microphone consent reuse | Phase 14 with Phase 6A | Deferred | Reuse existing provider/session contracts; no second permission authority. |
| Revocation, timeout, restart, and cleanup acceptance | Phase 14 | Deferred | Deterministic and separately authorized live tests. |

Phase 14 is not a blocker for the current production-scope decision because
the existing behavior remains fail-closed: no permission means no acquisition.
It is required before Sandy can offer a complete guided permission experience
for these native capabilities.

## Limited first-production-release exclusions

The first release is intentionally limited to local typed interaction and
accepted local capabilities. The complete scope is recorded in
`docs/FIRST_PRODUCTION_RELEASE_SCOPE.MD`.

The following must remain excluded from the first release and tracked in their
later workstreams:

| Capability | Later workstream | Current rule |
| --- | --- | --- |
| Native screen capture | Phase 4 live acceptance + Phase 14 | Do not advertise or activate without live acceptance and consent flow. |
| Native microphone capture | Phase 6A + Phase 14 | Do not advertise voice recording or transcription. |
| Native location capture | Phase 4 live acceptance + Phase 14 | Do not claim current location or request permission implicitly. |
| Remote devices | Phase 13 | No remote capture, control, pairing, or transport. |
| External email/calendar actions | Future provider/security phase | Draft or local-calendar behavior only; external mutation fails closed. |
| Live external Agency actions | Future approved adapters | No external dispatch, retry, replay, or fabricated outcome. |
| Background voice activation | Phase 6A and later Phase 13 | Typed/push-to-talk scope only; no always-listening behavior. |

## Phase 5 remaining external acceptance

The repository-owned Phase 5 contracts, kernel wiring, safety boundaries, and
deterministic integration tests are implemented. These items remain open
because they require a configured live provider or a real host environment;
they must not be closed by mocks or by treating a model response as evidence.

| Item | Owner | Status | Acceptance boundary |
| --- | --- | --- | --- |
| Full live Ollama Phase 5 smoke trail | Phase 5 acceptance | Partially passed | The critical draft/revision/send/outcome/quoted-content trail passed on 2026-10-08 with `ollama/llama3:8b`; run the remaining presentation, recipient ambiguity, preference correction/reset, and live Current Situation scenarios before official Phase 5 closure. |
| Live Current Situation presentation | Phase 5 + Phase 4 live gate | Pending | Feed authoritative fresh/stale/conflicting observations from real calendar, application, screen, or location providers through the running CLI. |
| Real microphone/transcription voice ingress | Phase 5 voice gate | Pending | Verify that real audio is marked trusted only through the configured trust path; overheard/imported speech must remain non-authoritative. |
| Provider restart/recovery during Phase 5 | Phase 4/5 live gate | Pending | Stop or revoke a real provider, verify safe degradation and stale invalidation, then recover it and verify fresh evidence is used. |
| Hardware-backed physical observation acceptance | Phase 4 live gate | Optional pending | Run only when real sensors/devices are available; observation must never create physical execution authority. |

## Sandy-owned calendar deferred extensions

The local calendar core, CLI integration, Agency approval path, basic reminder
rules, and acceptance tests are complete for the current scope. The following
items are intentionally deferred and must not be represented as completed:

| Item | Owner | Status | Boundary |
| --- | --- | --- | --- |
| Background OS notifications and snooze handling | Calendar notification phase | Deferred | Requires a separate notification provider, delivery policy, permission handling, and recovery tests. |
| Full recurring-event expansion | Calendar recurrence phase | Deferred | Store recurrence metadata only until a single authoritative occurrence-expansion design is approved. |
| Rich conflict-resolution UI | Calendar interaction phase | Deferred | Current optimistic version conflicts fail safely; do not silently merge competing edits. |
| Calendar-specific backup/restore acceptance | Calendar reliability phase | Deferred | Shared SQLite backup/restore exists; add calendar-specific evidence and interrupted-write scenarios later. |
| Optional external calendar integrations | Phase 6 provider/security phase | Deferred | Apple, Google, Microsoft, ICS mutation, OAuth, and other external adapters require separate security and Agency review. |

Do not implement these items in the current calendar slice. Preserve local
calendar behavior and do not add external providers or background notification
side effects without a new approved task.
