# Future Multi-Device Sandy — Architecture

## Authority model

There is one active trusted Sandy authority at a time. Companion and sensor
devices may request or provide bounded capabilities but cannot create Security
decisions, Agency approvals, durable memory, or independent execution
authority.

## System flow

```text
requesting device
    ↓ authenticated transport
Sandy authority
    ↓ Security and Agency
exact target device and capability
    ↓ target-local permission and bounded session
native provider
    ↓ provenance and integrity
observation/artifact
    ↓ reconciliation
authoritative response
```

## Required protocol properties

- sender and receiver identity;
- authenticated message exchange;
- command identity and deduplication;
- expiry and replay rejection;
- version negotiation;
- target-device and sensor binding;
- response routing;
- cancellation and termination evidence;
- safe offline behavior.

## Offline rules

Companions may show local availability information while disconnected. They may
perform only an explicit safe-local allowlist. They cannot impersonate the
authority, create approvals, create durable memory, or start a new privileged
remote session offline.

The target device may enforce a previously authorized local deadline and stop
control. Reconnection reconciles evidence; it does not assume termination.

## Platform boundary

macOS, Windows, Linux, iOS, Android, watchOS, Bluetooth, and remote adapters
remain behind platform-specific providers. A platform may report unsupported
for a capability when its OS restrictions cannot satisfy Sandy's contract.

## Migration boundary

Authority migration is not part of the first implementation. It requires a
separate design and acceptance gate for state transfer, exclusive ownership,
runtime-generation fencing, recovery, and prevention of concurrent authorities.
