# Gate 5 Deferred Dependency Register

| Dependency | Status | Reason | Required evidence later |
| --- | --- | --- | --- |
| macOS live screen permission/revocation/display | `EXTERNALLY_DEFERRED` | Separate Phase 4 live acceptance | Approved bounded host test |
| macOS microphone and speech provider | `EXTERNALLY_DEFERRED` | Real microphone/provider required | Approved bounded host test |
| macOS location provider | `EXTERNALLY_DEFERRED` | OS permission/provider required | Approved bounded host test |
| Real vision provider | `EXTERNALLY_DEFERRED` | Live provider and image acceptance | Approved provider test |
| Windows-native screen/microphone/location | `EXTERNALLY_DEFERRED` | Windows host/build evidence absent | Windows matrix |
| Physical sensors/devices | `EXTERNALLY_DEFERRED` | Hardware unavailable and optional | Device-specific approval |
| Physical power-loss behavior | `NOT_TESTED` | Requires physical interruption | Hardware test |
| External account/provider state | `EXTERNALLY_DEFERRED` | Outside local SQLite recovery | Account-specific evidence |
| Production deployment | `NOT_AUTHORIZED` | Production target/configuration is still pending | Explicit target approval and deployment authorization |

No deferred item is represented as a technical PASS. No item in this register
authorizes external actions, live providers, live database replacement, or
production deployment.

## Current owner decisions

Recorded from the owner direction dated 2026-10-09:

| Dependency | Owner decision | Activation condition |
| --- | --- | --- |
| Windows-native acceptance | `EXTERNALLY_DEFERRED` | Supported Windows host becomes available |
| macOS screen acceptance | `CONDITIONAL_APPROVAL_PROPOSED` | Separate approval naming bounded test, duration, data handling, and OS permission |
| macOS microphone acceptance | `CONDITIONAL_APPROVAL_PROPOSED` | Separate approval naming bounded test, duration, data handling, and OS permission |
| macOS location acceptance | `CONDITIONAL_APPROVAL_PROPOSED` | Separate approval naming bounded test, duration, data handling, and OS permission |
| Real vision/audio providers | `DEFERRED` | Provider selection and first-release capability scope finalized |
| Physical power-loss testing | `NOT_TESTED` | No waiver granted; physical test environment required |
| Phase 5 live-provider acceptance | `CONDITIONAL` | Confirm live communication is in the intended release; no live sending authorized |
| Production target/configuration | `PENDING` | Target, configuration, and separate deployment authorization supplied |

These decisions do not activate sensors, providers, external Agency actions,
live database replacement, or production deployment.
