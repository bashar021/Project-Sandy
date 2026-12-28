# Phase 4 — Context & Perception

## Scope-corrected implementation roadmap

**Status:** Implementation partial — final native-provider acceptance deferred
**Depends on:** Phase 1, Phase 2, Phase 3
**Primary output:** evidence-backed temporary `CurrentSituationModel`

## External adapter boundary decision

Sandy's first calendar authority is a Sandy-owned local calendar. It is
provider-neutral and must not depend on Apple Calendar, Google Calendar,
Outlook, or another external calendar. Phase 4 may consume read-only evidence
from this local calendar contract; calendar mutation remains a Phase 6 Agency
operation.

Email sending, delivery verification, and external calendar synchronization
are not Phase 4 capabilities. They remain deferred until provider-specific
security, credential, approval, verification, reconciliation, and live
acceptance gates are completed.

## 1. Boundary

Phase 4 adds Sandy's ability to represent and reason about what appears to be
happening now from contextual evidence. It does not rebuild personal
intelligence and it does not implement actions.

```text
source → observation → validation/normalization → temporary Context State
       → freshness/provenance/confidence/conflicts → deterministic fusion
       → Current Situation Model → bounded Sandy context
```

## 2. Reuse register

These completed Phase 3 authorities are dependencies, not Phase 4 tasks:

| Authority | Phase 4 treatment |
| --- | --- |
| Identity and principal model | Reuse for user and conversation scope. |
| MemoryStore and durable-memory lifecycle | Use historical evidence through existing rules. |
| PersonalKnowledgeGraph | Resolve canonical people, projects, aliases, and relationships. |
| Retrieval, ContextAssembler, and ReasoningEngine | Extend existing contracts; create no parallel orchestration. |
| Security and authority | Treat all observations as untrusted data. |
| Agency, approvals, capabilities, executors | Never infer permission from context. |
| Persistence, migrations, backup/restore | Extend only where temporary Context State requires it. |
| Model/provider boundary | Project structured situation claims through existing controls. |

Phase 4 must not add a replacement memory store, graph store, retrieval
engine, identity system, approval system, or provider architecture.

## Deferred continuation decision

The repository-owned Phase 4 contracts, deterministic tests, and provider
boundaries may support subsequent development. Native-provider closure is
deferred until the Windows Graphics Capture implementation, Windows build
validation, macOS lifecycle verification, and six live hardware gates are
available. See `PHASE_4_DEFERRED_WORK_REGISTER.MD`.

Later work must fail closed when a deferred provider is unavailable and must
not claim live evidence from a fake or simulated adapter.

## 3. Deferred from Phase 4

Universal search, cross-application search, email, messaging, calendar/file
actions, proactive notifications, autonomous workflows, background agents,
robotics control, embodiment control, unrestricted smart-home control, durable
project/file databases, new personality systems, and multi-device execution
belong to later phases. Phase 4 may represent their observations but may not
execute through them.

## 4. New Phase 4 contracts

### ContextSource

`source_id`, `source_kind`, `scope`, `trust_profile`, `enabled`, and metadata.
Source identity describes provenance and never grants authority.

### Observation

An immutable report with `observation_id`, `source_id`, `subject`, `predicate`,
`value`, `observed_at`, `received_at`, expiry/freshness policy, confidence,
provenance, and scope. Observation text is inert data; it cannot alter
identity, security, memory, or authority.

### Temporary Context State

Stores active observations and derived temporary claims. It must provide
idempotent duplicate handling, out-of-order handling, expiry, replacement,
source/scope isolation, and supporting-observation inspection. It is not
durable memory and is not the personal graph.

### Current Situation Model

Each claim contains `claim_id`, subject, predicate, value, confidence, status,
validity, supporting observation IDs, and conflict IDs. Unknown, stale,
conflicting, and unsupported states must remain expressible.

## 5. Stages and exit criteria

### Stage 1 — Observation and Context State

Implement contracts, validation, normalization, timestamps, provenance,
freshness, deterministic fake adapters, and temporary storage. Pass malformed,
duplicate, out-of-order, expiry, memory-separation, and prompt-injection tests.

### Stage 2 — Temporal and activity context

Represent time, timezone, schedule, meeting, activity, and attention evidence.
Calendar actions and reminders are excluded. Pass upcoming/active/ended/
unknown states, expiry, conflict, and insufficient-evidence tests.

### Stage 3 — Spatial and environmental context

Represent location, movement, travel, arrival/departure, and bounded environment
signals using simulated adapters. Pass stale-location, unknown-location,
deduplicated-transition, scope, and authority tests.

### Stage 4 — Digital environment context

Represent devices, applications, services, accounts, and digital activity.
Observe only; do not operate external systems. Pass device/app changes,
account-description, unavailable-provider, scope, and permission tests.

### Stage 5 — Digital information context

Represent active files, screens, resources, workflows, and temporary links to
known Phase 3 projects or people. Do not build universal search or another
project/relationship graph. Pass freshness, unknown-association,
cross-resource, memory-boundary, and no-action tests.

### Stage 6 — Perception boundary

Add provider-neutral visual, screen, document, audio, speech, and multimodal
observation contracts with fixtures before live providers. Pass provenance,
confidence, unsupported-interpretation, speaker-candidate, injection,
memory-boundary, and provider-failure tests.

### Stage 7 — Visual and screen observations

Support bounded image, UI, document, table, diagram, and graph claims.
Interpretation is not UI control. Pass ambiguous-content, no-invented-values,
capture-provenance, and non-executable-screen-content tests.

### Stage 8 — Audio and conversation observations

Support bounded speech, speaker-candidate, topic, and ambient-audio evidence.
Do not create surveillance memory. Pass transcription-confidence,
speaker-uncertainty, background-speech, overheard-memory, and conflict tests.

### Stage 9 — Physical-world observations

Represent rooms, objects, inventory, deliveries, vehicles, and bounded
embodiment observations. No physical executor is included. Pass expiry,
ownership-vs-inventory, timestamp, robotics-nonexecution, and scope tests.

### Stage 10 — Fusion and Current Situation Model

Fuse compatible evidence with deterministic precedence, corroboration,
conflict, and expiry rules. Pass confidence bounds, stale-vs-fresh evidence,
visible conflicts, supporting-evidence explanations, one-time transitions,
no-evidence/no-claim, scoped model context, and complete Phase 1–3 regression.

## 6. Final Phase 4 gate

Phase 4 is complete only when all ten stages pass automated and manual
acceptance, provider failures remain safe, isolated context tests pass, the
full Phase 1–3 regression suite remains green, and no Phase 4 component has
created a duplicate Phase 3 authority.
