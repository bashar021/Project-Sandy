# Gate 5 Failure and Privacy Evidence

**Result:** `PASS` for executed local test scope; external/live scenarios remain
deferred or not tested.

## Covered evidence

The Gate 5 run used the existing Gate 2 observability tests and kernel health
path. The focused command produced `39 passed in 16.48s`, including:

- allowlisted operational-event fields;
- non-recursive monitoring sink failure;
- hostile diagnostic values containing credential-like, memory, calendar,
  transcript, screen/OCR, model, exception, and oversized content;
- trusted correlation-ID issuance and rejection of forged IDs;
- stale health observations becoming `UNKNOWN`;
- probe timeout, overlap, saturation, and cleanup behavior.

The runner itself records only reason codes, statuses, commands, digests, and
sanitized resource facts. It does not retain raw model output, private context,
provider payloads, credentials, or live sensor content.

## Failure classifications

| Scenario | Status | Boundary |
| --- | --- | --- |
| Missing/uninitialized isolated root | PASS | Read-only doctor reports no initialization |
| Healthy startup/readiness | PASS | Kernel reaches READY |
| Bounded local probe | PASS | Existing ProbeCoordinator |
| Monitoring sink/privacy matrix | PASS | Gate 2 tests |
| Corrupt/invalid backup handling | PASS | Gate 3 regression coverage |
| Unknown Agency effect | PASS | Gate 4 subprocess recovery tests |
| Live provider denial/revocation | EXTERNALLY_DEFERRED | Phase 4 host acceptance |
| Physical power loss | NOT_TESTED | Hardware test not performed |
| Windows-native provider behavior | EXTERNALLY_DEFERRED | Windows host unavailable |

This report does not claim that pattern-based scanning proves absence of all
secrets outside the tested surfaces.
