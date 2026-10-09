# Future Multi-Device Sandy — Acceptance

## Status vocabulary

Use separate results for:

```text
IMPLEMENTED_AND_ACCEPTED
IMPLEMENTED_NOT_LIVE_ACCEPTED
PLANNED
DEFERRED_DEPENDENCY
DEFERRED_PLATFORM_CONSTRAINT
UNSUPPORTED_ON_PLATFORM
BLOCKED
NOT_AUTHORIZED
```

## Acceptance matrix

| Area | Required evidence |
| --- | --- |
| Device identity | Stable identity, registration, restart continuity, spoof rejection |
| Pairing | Explicit user pairing, credential storage, rotation, revocation |
| Transport | Authentication, versioning, replay rejection, expiry, compatibility failure |
| Capability negotiation | Versioned profile, permission state, availability, resource limits |
| Target selection | Exact device/sensor binding, ambiguity clarification, no silent fallback |
| Remote session | Local deadline, cancellation, idempotency, unknown-effect handling |
| Offline behavior | Safe allowlist, no impersonation, no unauthorized privileged operation |
| Artifacts | Source, session, integrity, retention, transfer, deletion evidence |
| Response routing | Originating device, destination, privacy classification |
| Platform support | Per-platform permission, lifecycle, resource, and live acceptance |
| Authority migration | Separate implementation and owner gate; never inferred from transport |

## Required failure scenarios

- authority unavailable;
- target device unavailable;
- target microphone disconnected;
- permission revoked during capture;
- duplicate command delivery;
- expired command;
- replayed command;
- transport version mismatch;
- stale device credential;
- cancellation uncertainty;
- artifact transfer interruption;
- deletion verification failure;
- stale runtime attempting a commit;
- companion attempting unauthorized mutation.

No scenario may claim physical success from an acknowledgement alone.
