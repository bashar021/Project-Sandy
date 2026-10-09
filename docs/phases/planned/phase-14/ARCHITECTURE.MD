# Phase 14 — Architecture

## Authority-preserving design

```text
User capability request
        ↓
Existing interaction/router
        ↓
SecurityService: is this request allowed?
        ↓
PermissionConsentService: explain and obtain user decision
        ↓
Target PlatformAdapter: request OS permission
        ↓
Effective permission result
        ↓
Existing CaptureSession / provider
        ↓
Phase 4 observation or artifact
```

`PermissionConsentService` coordinates consent; it does not become an
authorization authority. `SecurityService` remains authoritative for Sandy
permission and Agency policy. The operating system remains authoritative for
platform permission.

## State model

```text
UNDETERMINED
    ↓ explicit proposal + user approval
REQUESTING
    ↓ OS result
GRANTED ─────→ bounded session
DENIED
RESTRICTED
UNAVAILABLE
FAILED
CANCELLED
```

Every transition has a request ID, target identity, provenance, and timestamp.
No state transition from model output, quoted content, ambient transcript, or
provider observation is trusted as user approval.

## Safety invariants

- No implicit permission prompt.
- No acquisition before `GRANTED` plus existing Security/session approval.
- No silent device substitution.
- No background recording or continuous location.
- No use of old permission state after revocation.
- No permission result becomes an Agency approval.
- No raw coordinates, audio, OCR, or model text in general diagnostics.
- No remote device can bypass target-local OS permission.

## Portability

The contract is platform-neutral. Each adapter owns its native identity,
metadata, permission API, lifecycle, and evidence mapping. macOS is the first
reference adapter. Windows, Linux, mobile, and watch implementations remain
separate acceptance targets and must report unsupported behavior honestly.
