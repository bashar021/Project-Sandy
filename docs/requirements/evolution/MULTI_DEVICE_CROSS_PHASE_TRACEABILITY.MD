# Multi-Device and Phase 6A Cross-Phase Traceability

## Placement decision

Phase 6A is inserted after Phase 6 as a bounded local extension. It does not
reopen Phase 6 or change Stage F closure.

The full distributed capability is **Phase 13 — Multi-Device Sandy and Remote
Capability Orchestration**. Its master architecture is maintained separately
because it crosses the existing Phase 7–12 boundaries.

## Existing phase reconciliation

| Phase | Existing purpose | Phase 6A dependency | Future multi-device dependency | Decision |
| --- | --- | --- | --- | --- |
| 1 | Core runtime, identity, persistence, capability boundaries | Reuses existing foundations | Supplies identity/persistence/transport primitives | Remain closed; no reopening |
| 2 | Intelligence and continuity | Voice responses reuse provider/orchestration boundaries | Device continuity may consume interaction provenance | Remain closed; no reopening |
| 3 | Durable personal knowledge | Transcript and device preferences use existing memory rules | Device graph and cross-device provenance are future extensions | Remain closed; no reopening |
| 4 | Context and perception | Local microphone/provider contracts and provenance | Remote observations, device registry, and platform adapters | Preserve partial/deferred status; no weakening |
| 5 | Interaction and communication | Push-to-talk, transcript routing, response adaptation | Cross-device response routing and voice companion UX | Retain Phase 5 ownership; add dependency references only |
| 6 | Agency and action | Existing Security/Agency remains sole authority | Remote command binding, idempotency, target consent | Retain Stage F closure; no new executor |
| 6A | Local voice and sensor foundation | Primary scope | Provides local contracts for future extension | New bounded extension |
| 7 | Reasoning, decisions, planning | Can consume local voice and context | May consume multi-device evidence, but must not own transport | Remain unchanged; optional future support |
| 8 | Research, learning, creativity | Can use voice interaction and provenance | May use distributed source/artifact evidence | Remain unchanged; optional future support |
| 9 | Life intelligence | Can use local context | Household, travel, and device presence may depend on MD | Remain unchanged; MD dependency explicit |
| 10 | Finance, business, professional intelligence | No required 6A dependency | Sensitive cross-device access needs MD trust and target policy | Remain unchanged; MD support later |
| 11 | Multi-agent and self-improvement | No required 6A dependency | Capability ecosystem and resource routing may consume MD | Remain unchanged; no device authority delegation |
| 12 | Unified autonomous Sandy | Consumes completed prior foundations | Distributed presence and recovery are a prerequisite workstream | Retain final governance gate |

## Dependency graph

```text
Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5 → Phase 6
                                      ↘             ↘
                                        Phase 6A ───→ Future Multi-Device Workstream
                                                     ↘
                                      Phase 7 → Phase 8 → Phase 9 → Phase 10
                                                                   ↓
                                                          Phase 11 → Phase 12
```

Phase 6A must not depend on remote-device infrastructure. The future
multi-device workstream may be scheduled before or alongside later phases only
after its prerequisites are approved; it must not create circular ownership.

## Capability destination mapping

| Requirement family | Primary destination | Supporting destination | Acceptance boundary |
| --- | --- | --- | --- |
| Local microphone discovery/selection | Phase 6A | Phase 4 | Real local provider and permission evidence |
| Push-to-talk and local speech ingress | Phase 6A | Phase 5, Phase 6 | Transcript trust and action-boundary tests |
| macOS microphone provider | Phase 6A | Phase 4 | Separate owner-approved live test |
| Device identity/pairing | Phase 13 / MD-1 | Phase 6A metadata | Cryptographic registration and revocation |
| Device transport | Phase 13 / MD-2 | Phase 6 | Authenticated protocol and replay tests |
| Remote microphone/sensor selection | Phase 13 / MD-3 | Phase 4/6A | Exact target binding and no substitution |
| Remote capture sessions | Phase 13 / MD-4 | Phase 6 | Local deadline, cancellation, unknown effect |
| Artifact transfer/retention | Phase 13 / MD-5 | Gate 2/Gate 3 | Integrity, privacy, deletion evidence |
| Cross-device response routing | Phase 13 / MD-5 | Phase 5 | Destination and privacy verification |
| Platform adapters | Phase 13 / MD-6 | Phase 4/6A | Per-platform acceptance |
| Authority migration | Phase 13 / MD-7 | Phase 6/Gate 4 | Separate owner-approved architecture and recovery gate |

## Status interpretation

The traceability documents do not claim that Phase 13 is implemented. They
establish an implementation destination, dependencies,
fallback behavior, and acceptance ownership for every discussed capability.
