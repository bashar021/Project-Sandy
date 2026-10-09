# Sandy Phase 4 — Microphone Capability TODOs

## Current status

The provider-neutral audio contracts exist, but Sandy does not yet have a real
microphone provider or CLI capture path.

| Area | Status |
| --- | --- |
| Audio observation contracts | Implemented |
| Multiple-provider architecture | Implemented at contract level |
| Native macOS microphone provider | Pending |
| Device enumeration and selection | Pending |
| CLI microphone capture | Pending |
| Real microphone acceptance | Blocked until implementation is complete |

The first implementation should target macOS while keeping the shared audio
layer platform-neutral. No microphone result may be treated as an instruction,
approval, durable memory, or external-action request.

## Implementation TODOs

### 1. Native macOS microphone provider

Implement a macOS-specific provider behind the existing
`AudioSourceProvider` contract. Use the supported native audio framework or
binding available in the project runtime. Keep native code isolated in the
macOS provider boundary.

The provider must report unavailable, permission-denied, revoked, failed, and
available states without guessing.

### 2. Device enumeration and stable device IDs

Enumerate available microphone devices and expose stable identifiers, display
names, source type, and availability. Do not expose private device data in
general diagnostic logs.

The provider must support zero, one, or multiple devices and must detect device
removal or disconnection.

### 3. Default and preferred microphone selection

Support an explicit device-selection policy:

```text
preferred device → ask if unavailable → fail safely
```

Do not silently switch to another microphone when the selected device becomes
unavailable. A default-device mode may use the operating system's current
input device, but the selected device identity must be recorded in provenance.

### 4. Explicit permission detection

Check microphone authorization before capture. Distinguish:

- permission granted;
- permission denied;
- permission revoked after startup;
- permission unavailable or unknown.

The provider must never bypass macOS privacy controls or repeatedly request
permission in a loop.

### 5. Bounded capture session

Integrate capture with Sandy's existing bounded acquisition/session lifecycle.
The initial acceptance limit is five seconds per authorized test.

The session must include:

- explicit start and end times;
- selected device binding;
- maximum duration;
- cancellation support;
- timeout handling;
- termination status;
- no unrestricted background recording.

### 6. Cancellation, timeout, revocation, and cleanup

Ensure cancellation reaches the native capture operation. A timeout must not be
reported as successful termination unless termination is confirmed.

If permission is revoked or the device disappears, the operation must fail
safely, invalidate incomplete output, and prevent late callbacks from becoming
valid observations. Temporary audio artifacts must be deleted after the test
unless retention is explicitly authorized.

### 7. Router and kernel registration

Register the real provider in the existing `AudioProviderRouter` during the
normal kernel construction path. Do not create a second audio registry or
provider authority.

Initialization must remain passive: registering the provider must not start
recording or request sensitive permission automatically.

### 8. CLI capability path

Add an explicit user-intent path for microphone capture, such as a clearly
bounded request. The CLI must not interpret arbitrary text as permission to
record.

The response must identify whether capture succeeded, failed, was denied, or
was unavailable. It must not claim to have heard audio when no trusted audio
provider was active.

### 9. Audio artifact validation and provenance

Every accepted `AudioArtifact` must retain:

- artifact ID;
- source device ID;
- provider ID;
- format;
- start and end timestamps;
- capture duration;
- provenance;
- lifecycle/termination result.

Reject empty, incomplete, corrupt, or unexpected-format artifacts before they
reach Context State.

### 10. Optional speech-provider registration

Keep speech transcription separate from microphone capture. A transcription
provider may be registered later or alongside the microphone provider.

Transcription must preserve confidence, timestamps, ambient-speech uncertainty,
and speaker candidates without confirming speaker identity. An unverified
transcript cannot create an action request, approval, preference, or memory.

### 11. Deterministic automated tests

Add tests for:

- device enumeration and stable selection;
- default/preferred-device behavior;
- permission denial;
- permission revocation during capture;
- missing or disconnected device;
- session expiry at five seconds;
- cancellation race;
- timeout with unknown termination;
- invalid or incomplete artifact cleanup;
- provider restart and recovery;
- late callback rejection;
- router/kernel registration without capture;
- CLI refusal when no trusted provider is registered;
- transcript trust and no-action behavior.

Tests must use deterministic native API doubles only for repository validation.
They must not be presented as live microphone acceptance.

### 12. Authorized live microphone acceptance

After implementation and automated tests pass, run one bounded real-host test
using the owner's approval:

- selected microphone: default or explicitly named device;
- maximum duration: five seconds;
- isolated temporary data root;
- no upload or external action;
- no automatic memory creation;
- delete the audio artifact after verification;
- record permission state, device identity, timestamps, provenance, and result.

Then separately test permission denial, revocation, provider recovery, and
cleanup where safe to do so.

## Completion condition

This TODO is complete only when:

1. A real macOS provider is registered and bounded.
2. Device selection and permission states are truthful.
3. Capture, cancellation, timeout, revocation, and cleanup are tested.
4. CLI behavior is explicit and fail-closed.
5. Focused and full regression tests pass.
6. The authorized live microphone acceptance produces evidence.

Until then, the official status remains:

```text
MICROPHONE_CAPABILITY = IMPLEMENTATION_PENDING
LIVE_MICROPHONE_ACCEPTANCE = BLOCKED
```
