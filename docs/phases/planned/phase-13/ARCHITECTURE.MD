# Phase 13 — Multi-Device Architecture

The full architecture is defined by
`docs/requirements/evolution/multi-device/ARCHITECTURE.MD`. This document defines
Phase 13 ownership and acceptance boundaries without duplicating that master
contract.

## Authority

There is one active trusted Sandy authority. Companion and sensor devices may
request or provide bounded capabilities, but cannot create Security decisions,
Agency approvals, durable memory, or independent execution authority.

## Phase 13 pipeline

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
    ↓ reconciliation and response routing
requesting device
```

## Required invariants

- device identity is independent of hostname, IP, Bluetooth name, and alias;
- pairing is explicit and revocable;
- commands have durable identity and deduplication;
- target permission cannot be overridden remotely;
- transport acknowledgement is not proof of physical effect;
- offline devices cannot impersonate the authority;
- unknown physical effects remain unknown;
- raw sensor data remains local by default;
- authority migration is separately gated.

## Reuse boundary

Phase 13 extends existing Identity, SecurityService, AgencyService,
PersistenceService, Phase 4 providers, Phase 5 interaction, Phase 6 recovery,
and Stage F observability. No second authority, executor, persistence store, or
recovery engine is permitted.
