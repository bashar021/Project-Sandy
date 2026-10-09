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
| Production deployment | `NOT_AUTHORIZED` | Separate owner decision required | Explicit production authorization |

No deferred item is represented as a technical PASS. No item in this register
authorizes external actions, live providers, live database replacement, or
production deployment.
