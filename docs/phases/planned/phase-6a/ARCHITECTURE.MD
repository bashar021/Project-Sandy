# Phase 6A — Local Hybrid Voice Architecture

## Architectural boundary

Phase 6A is a local extension of Sandy. It does not create a distributed
authority, device registry, remote transport, or voice-specific authorization
system.

```text
Local microphone / push-to-talk
        ↓
AudioSourceProvider
        ↓
AudioProviderRouter
        ↓
AudioObservationService
        ↓
Transcript trust boundary
        ↓
Phase 5 interaction routing
        ↓
Phase 6 ActionIngress and Security
```

## Local source model

The first provider exposes:

```text
local_device_id
microphone_id
display_name
source_type
permission_state
availability
provider_id
```

The local device ID is provenance metadata. It is not a distributed identity
or remote authorization credential. The future multi-device phase may replace
it with a registered device identity without changing the audio observation
contract.

## Selection versus authorization

Selection chooses a candidate. Authorization permits the exact capture.

```text
OS default or saved preference
        ↓ candidate selection
exact microphone resolution
        ↓ authorization binding
CaptureSession
```

An OS default or preference cannot expand an approved capture scope. If the
selected microphone changes or disappears after approval, the session fails
closed and does not silently substitute another device.

## Capture and artifact lifecycles

Capture state is independent from artifact state.

```text
CaptureSession: REQUESTED → RECORDING → STOPPING → COMPLETED/FAILED/UNKNOWN

Artifact: NONE → CREATED → VALIDATED → RETAINED/TRANSFERRED → DELETED
```

Capture completion does not depend on artifact deletion. Artifact transfer,
retention, and deletion are recorded as separate facts. A timeout or lost
connection does not prove that native capture stopped.

## Voice interaction modes

Phase 6A supports explicit push-to-talk first. It defines a compatible mode
contract retained for Phase 6A2 wake-word work:

```text
PUSH_TO_TALK
TYPED
HANDS_FREE_FUTURE
HARDWARE_CONTROL_FUTURE
```

OS background execution and sensor restrictions are never bypassed. Phase 6A2 wake-word
support remains a future mode unless the selected platform provides a compliant
implementation.

## Transcript trust

```text
audio observation
        ↓
transcription
        ↓
untrusted transcript
        ↓
authenticated/accepted ingress policy
        ↓
typed intent candidate
```

An unverified or overheard transcript cannot create an approval, durable
memory, preference mutation, or external action. Existing Phase 6 authorization
remains the sole action authority.

## Failure behavior

The provider must distinguish:

- permission denied;
- permission revoked;
- microphone unavailable;
- provider failed;
- session expired;
- cancellation requested;
- termination confirmed;
- termination unknown.

When the local provider cannot prove termination, Sandy reports `UNKNOWN` and
does not claim that recording stopped.

## Non-goals

Phase 6A does not implement remote command transport, device pairing,
cross-device sessions, internet relay, authority migration, or platform-wide
capability negotiation. Those belong to the dedicated future multi-device
workstream.
