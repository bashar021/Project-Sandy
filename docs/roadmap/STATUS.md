# Phase status and next work

Recorded repository evidence; documentation review, not a fresh implementation acceptance run.

Reviewed: 2026-10-09

Completion is scoped. No percentage is inferred from document counts or tests.

## Completed phases

| Phase | Recorded status | Implemented / recorded | Still pending |
| --- | --- | --- | --- |
| [1 — Foundation & identity](../phases/completed/phase-1/README.md) | Complete within phase scope | Persistent identity, kernel, foundational services and closure evidence. | Preserve regression coverage; later intelligence features are separate scope. |
| [2 — Intelligence & continuity](../phases/completed/phase-2/README.md) | Accepted and closed | Model integration, orchestration and continuity accepted with documented limits. | Optional provider limitations remain documented in closure evidence. |
| [3 — Memory & knowledge](../phases/completed/phase-3/README.md) | Accepted and closed | Personal graph, grounded memory, correction, provenance and retrieval. | Maintain accepted scope and no-authority-from-memory guarantees. |

## Partially closed phases

| Phase | Recorded status | Implemented / recorded | Still pending |
| --- | --- | --- | --- |
| [4 — Context & perception](../phases/partial/phase-4/README.md) | Partial; final acceptance deferred | Observation contracts, temporal context, local calendar/files and fusion foundations. | Native implementation gaps and platform/live acceptance; see deferred register. Sensors excluded from first release. |
| [5 — Interaction & communication](../phases/partial/phase-5/README.md) | Conditionally closed | Routing, working drafts, preferences, recipient handling and response boundaries documented as integrated. | Final recorded release-specific acceptance reconciliation; historical live gates must not become PASS without evidence. |

## Accepted local scope

| Phase | Recorded status | Implemented / recorded | Still pending |
| --- | --- | --- | --- |
| [6 — Agency & action](../phases/accepted-local/phase-6/README.md) | Local operational scope accepted | Frozen local Agency scope and Stage F Gates 1–5 accepted; backup and recovery evidence recorded. | Production target/configuration decision; external adapters and live actions excluded. No live database replacement. |

## Planned phases

| Phase | Recorded status | Implemented / recorded | Still pending |
| --- | --- | --- | --- |
| [6A — Local hybrid voice](../phases/planned/phase-6a/README.md) | Planned; no phase acceptance | Design and acceptance contracts only. | One-device microphone path, bounded push-to-talk, transcription, optional spoken replies and live acceptance; coordinate consent with Phase 14. |
| [6A2 — Advanced local voice & sensors](../phases/planned/phase-6a2/README.md) | Planned; no phase acceptance | Deferred advanced local voice and sensor scope only. | Wake-word/background voice and local sensor expansion after Phase 6A and applicable consent work. |
| [7 — Reasoning & planning](../phases/planned/phase-7/README.md) | Planned | Detailed planning documents; earlier foundation reuse does not complete this phase. | Decision, planning and prediction implementation and acceptance. |
| [8 — Research & creativity](../phases/planned/phase-8/README.md) | Planned | Design and acceptance contracts. | Research, learning and creative workflows. |
| [9 — Life intelligence](../phases/planned/phase-9/README.md) | Planned | Design and acceptance contracts. | Routine, relationship, household and life-context integration. |
| [10 — Business & finance](../phases/planned/phase-10/README.md) | Planned | Design and acceptance contracts. | Sensitive professional intelligence with separate regulated-action boundaries. |
| [11 — Agents & improvement](../phases/planned/phase-11/README.md) | Planned | Design and acceptance contracts. | Specialist coordination and governed improvement experiments. |
| [12 — Unified Sandy](../phases/planned/phase-12/README.md) | Planned | Integration and governance design. | Cross-domain acceptance; distributed capabilities depend on Phase 13 and cannot be claimed early. |
| [13 — Multi-device orchestration](../phases/planned/phase-13/README.md) | Planned | Architecture and capability evolution register. | Pairing, transport, remote sessions and platform evidence. Reconcile Phase 12 distributed dependency before implementation. |
| [14 — Native permission consent](../phases/planned/phase-14/README.md) | Planned | Consent and capability onboarding plan. | Stable app identity, Security-gated OS request, chat consent, lifecycle and live tests. |

## Release boundary

[First release scope](../releases/first-local-release/SCOPE.MD) is authorized only for the owner’s private typed/local macOS deployment. The runtime profile disables native sensors, remote devices, background voice and live external actions; [acceptance evidence](../releases/first-local-release/ACCEPTANCE.MD) records the bounded launch.

[Deferred work](DEFERRED_WORK.md) retains requirements. Local Stage F acceptance does not authorize another host, a public rollout, or a deferred capability.

Graph arrows show core reuse dependencies, not a complete scheduling graph. Phase 12/13 distributed sequencing and Phase 6A/14 consent integration require the decisions recorded in [dependency notes](DEPENDENCIES.md).
