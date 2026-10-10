# Project Sandy — Master Development Roadmap

## Document authority

**Project:** Sandy
**Master feature source:** `docs/requirements/catalogue/features.md`
**Feature count:** 6,255 numbered capability statements across 43 capability families
**Roadmap:** Phases 1–14 plus Phases 6A and 6A2; phase numbers identify scope, while
dependencies determine execution order. Current status: [STATUS.md](STATUS.md).
**Current date:** 2026-10-07
**Code changed by this document:** None

This is the master ownership and execution roadmap. The feature catalogue is
the product backlog; this document assigns every capability family to the phase
that builds its enabling system. A catalogue statement is not complete merely
because a similar name appears here.

The detailed traceability and gap analysis is maintained in:

[Feature coverage report](FEATURE_COVERAGE_REPORT.md) and
[documentation audit](PHASE_5_TO_12_DOCUMENTATION_AUDIT.md).
The previously referenced `CAPABILITY_TRACEABILITY_AND_ROADMAP_AUDIT.md` was
not present in the repository; it is not treated as available evidence.

Feature-by-feature ownership and implementation standards are maintained in:

- `FEATURE_TO_PHASE_TRACEABILITY.csv` — all 6,255 numbered requirements;
- `FEATURE_COVERAGE_REPORT.md` — generated ownership and confidence summary;
- `PHASE_5_TO_12_IMPLEMENTATION_STANDARD.md` — mandatory engineering gates;
- `PHASE_5_TO_12_DOCUMENTATION_AUDIT.md` — documentation readiness findings.

## 1. Status model

Current phase summaries and evidence links are maintained in
[STATUS.md](STATUS.md). Future permission onboarding is owned by
[Phase 14](../phases/planned/phase-14/OVERVIEW.MD). Its shared consent work is a
dependency for guided onboarding in Phase 6A/13, not a requirement to finish
all preceding numbered phases first. No new implementation is authorized by
this documentation clarification.

Every phase and feature family must use one of these statuses:

```text
PLANNED
IN IMPLEMENTATION
READY FOR ACCEPTANCE
COMPLETE — CLOSED
COMPLETE WITH ACCEPTED LIMITATIONS
BLOCKED
```

“Foundation exists” means the enabling contract or infrastructure exists. It
does not mean every product capability that depends on it is complete.

## 2. Current project status

| Phase | Status | Evidence / authority |
| --- | --- | --- |
| 1 — Sandy Core | Complete foundation; retain regression coverage | Phase 1 roadmap and closure reports |
| 2 — Intelligence & Continuity | **Complete — closed** | `docs/phases/completed/phase-2/evidence/phase-2-completion.md` |
| 3 — Memory & Personal Knowledge | **Complete — closed** | `docs/phases/completed/phase-3/10_PHASE_3_FINAL_CLOSURE_REPORT.md` |
| 4 — Context & Perception | **Implementation partial; final live acceptance deferred** | `docs/phases/partial/phase-4/EXIT.MD` and deferred register |
| 5 — Interaction & Communication | **Repository implementation complete; live/provider acceptance pending** | `docs/phases/partial/phase-5/ACCEPTANCE_FINAL.MD` |
| 6 — Agency & Action | **Stage F local operational acceptance closed; external limitations preserved** | `docs/phases/accepted-local/phase-6/EXIT.MD` |
| 6A — Local Hybrid Voice | **Planned — documentation only** | `docs/phases/planned/phase-6a/` |
| 6A2 — Advanced Local Voice & Sensors | **Planned — documentation only** | `docs/phases/planned/phase-6a2/` |
| 13 — Multi-Device Sandy & Remote Capability Orchestration | **Planned — dedicated future phase** | `docs/phases/planned/phase-13/` |
| 7 — Reasoning, Decision & Planning | Planned | This roadmap |
| 8 — Research, Learning & Creativity | Planned | This roadmap |
| 9 — Life Intelligence | Planned | This roadmap |
| 10 — Financial, Business & Professional Intelligence | Planned | This roadmap |
| 11 — Multi-Agent Intelligence & Self-Improvement | Planned | This roadmap |
| 12 — Unified Autonomous Sandy | Planned | This roadmap |

Phase 2 and Phase 3 closure means their documented acceptance scope passed. It
does not mean all 6,255 future product outcomes are complete.

## 3. Dependency architecture

```text
Phase 1 Core
  → Phase 2 Intelligence / Continuity
    → Phase 3 Durable Personal Knowledge
      → Phase 4 Current Context / Perception
      → Phase 5 Communication / Interface
          → Phase 6 Authorized Action / Autonomy
            → Phase 6A Local Hybrid Voice
              → Phase 6A2 Advanced Local Voice / Sensors
                → Phase 7 Decisions / Planning / Prediction
              → Phase 8 Research / Learning / Creativity
                → Phase 9 Life Intelligence
                  → Phase 10 Finance / Business
                    → Phase 11 Multi-Agent / Self-Improvement
                    → Phase 12 Unified Personal Intelligence
                      → Phase 13 Multi-Device / Remote Capability Orchestration
```

Cross-cutting controls apply to every phase:

```text
identity → provenance → privacy → authorization → observability
         → persistence → failure recovery → regression
```

## 4. Feature ownership map

Every feature statement in `features.md` belongs to one primary owner family.
Features that emerge from multiple systems list a primary owner and supporting
phases; they are accepted only when all required supporting systems pass.

| Feature family | Primary phase | Supporting phases | Result |
| --- | --- | --- | --- |
| Presence, runtime, interfaces, files, basic tools, notifications | 1 | 2, 5, 6 | Core foundation; broad provider/device coverage remains future. |
| Identity, continuity, session/state recovery | 2 | 1, 3, 5 | Closed within documented local-runtime scope. |
| Personal memory, memory types, lifecycle, provenance, correction | 3 | 2, 4, 7, 9 | Closed within Phase 3 scope. |
| Personal entities, people, projects, relationships, timelines | 3 | 4, 5, 9 | Closed for supported structured knowledge; broader social intelligence is future. |
| Current time, activity, location, meetings, devices, environment | 4 | 3, 5, 6, 9 | Planned. |
| Screen, image, document, audio, speech, multimodal perception | 4 | 5, 6, 8, 9 | Planned; fixture-first and provider-aware. |
| Natural chat, voice, messaging, tone, personality, meeting interface | 5 | 2, 3, 4, 6A, 9 | Phase 5 local interaction scope; voice foundation continues in 6A. |
| Local microphone capture, push-to-talk, speech ingress, spoken response, local audio provenance | 6A | 4, 5, 6, MD | Bounded one-device hybrid voice; remote control is excluded. |
| Wake-word/background voice and advanced local sensors | 6A2 | 6A, 14 | Deferred advanced local scope; remote devices remain Phase 13. |
| Device identity, pairing, transport, remote capability orchestration | 13 | 4, 5, 6, 6A, 7–12 | Deferred dedicated phase; not part of 6A. |
| Search, research retrieval, source analysis, synthesis | 8 | 3, 4, 5, 7 | Planned; basic retrieval is not full research. |
| External actions, workflows, approvals, autonomy, verification | 6 | 4, 5, 7, 9, 10 | Planned; Phase 3 Agency is the safety foundation only. |
| Goals, decisions, plans, prediction, simulation, uncertainty | 7 | 3, 4, 6, 8 | Planned; basic reasoning is not full planning intelligence. |
| Learning paths, mastery, experimentation, creative partnership | 8 | 3, 7, 11 | Planned. |
| Routines, wellness, relationships, chief-of-staff, life archive | 9 | 3–8 | Planned. |
| Money, finance, business, commercial and executive intelligence | 10 | 3–9 | Planned and safety-sensitive. |
| Specialist agents, capability ecosystem, resources, cost, metacognition | 11 | 1–10 | Planned. |
| Unified continuity, mature autonomy, persistent entity behavior | 12 | 1–11 | Planned; requires governance review. |

## 5. Feature completion rule

For every catalogue feature or feature family, the owning phase must provide:

```text
contract
+ implementation
+ deterministic tests
+ real-world failure tests
+ privacy/security tests
+ persistence/recovery tests where relevant
+ manual acceptance trail
+ regression evidence
+ closure decision
```

If a feature is enabled by several phases, it remains incomplete until the
primary owner and required supporting phases have passed their gates.

## Era 1 — Build Sandy

## Phase 1 — Sandy Core

**Status:** Complete foundation; regression-protected.
**Purpose:** Establish a usable Sandy runtime and the foundational contracts.

### Owns

Runtime/kernel, local interface, basic conversation, configuration, persistence
foundation, basic files/tools, basic capability registration, baseline context,
basic memory structures, basic error handling, notifications, observability,
security primitives, and test infrastructure.

### Does not complete

Universal search, broad app ecosystem, mobile continuity, mature memory
intelligence, natural communication adaptation, proactive autonomy, advanced
planning, research, life, finance, or self-improvement.

### Exit output

A bootable, persistent, testable Sandy foundation with stable contracts that
later phases can extend without replacing authorities.

## Phase 2 — Intelligence & Continuity

**Status: COMPLETE — CLOSED.**
**Evidence:** `docs/phases/completed/phase-2/evidence/phase-2-completion.md`.

### Owns

Real model/provider boundary, intelligence orchestration, context handoff,
grounded response behavior, statement/question intent separation, explicit
memory proposal and confirmation flow, contradiction/supersession behavior,
conversation continuity, learning integration, controlled Agency integration,
provider classification, and real-world acceptance hardening.

### Does not complete

Advanced memory consolidation/decay, full personal graph intelligence,
current-world perception, communication ecosystem, unrestricted autonomy, or
distributed execution.

### Exit output

Sandy uses the Phase 1 foundations together reliably in real conversations while
preserving identity, safety, confirmation, truthfulness, and authority rules.

## Phase 3 — Memory & Personal Knowledge

**Status: COMPLETE — CLOSED.**
**Evidence:** `docs/phases/completed/phase-3/10_PHASE_3_FINAL_CLOSURE_REPORT.md`.

### Owns

Durable memory contracts and lifecycle; memory types; provenance and confidence;
direct versus inferred knowledge; contradiction, correction, supersession,
freshness and revival; personal entities; aliases; typed and qualified
relationships; projects; prior work; decisions, events, lessons, preferences,
goals, and timelines; hybrid retrieval; explainability; privacy; persistence;
backup/restore; provider boundaries; and Phase 1–2 regression.

### Does not complete

Temporary live-world context, perception streams, communication intelligence,
full action execution, universal search, autonomous research, life operations,
finance, or self-improvement.

### Exit output

Sandy has trustworthy durable personal knowledge and can explain, correct,
retrieve, and protect it without confusing proposals, context, or model output
with durable truth.

## Era 2 — Understand and interact with the world

## Phase 4 — Context & Perception

**Status: PLANNED — IMPLEMENTATION NOT STARTED.**
**Detailed package:** `docs/phases/partial/phase-4/`.

### Owns

Source-aware observations; temporary Context State; timestamps; freshness;
expiry; provenance; confidence; duplicate and out-of-order handling; conflict
representation; change detection; temporal, spatial, digital, visual, audio,
and bounded physical observations; deterministic fusion; and the Current
Situation Model.

### Reuses

Phase 3 MemoryStore, PersonalKnowledgeGraph, retrieval, ReasoningEngine,
ContextAssembler, identity, security, Agency, persistence, and provider
contracts.

### Must not build

A second memory or graph store; universal search; email or messaging; file or
calendar actions; proactive execution; robotics control; or a new authority
system.

### Exit output

Sandy can explain what appears to be happening now from scoped evidence without
turning temporary context into durable memory, permission, approval, or action.

## Phase 5 — Interaction & Communication

**Status:** Planned.
**Dependency:** Phase 4 context plus Phase 3 personal knowledge.

### Owns

Natural text/voice interaction, silent and discreet interaction, interface
adaptation, voice/chat continuity, meeting interface, communication reading and
drafting, inbox/message triage, tone and recipient adaptation, personal writing
style, communication memory, follow-ups, notifications, emotional and social
communication, presence intensity, and interface friction reduction.

### Must not assume

Communication understanding is not communication execution. Sending messages,
calling, or modifying external systems requires Phase 6 capabilities and
approval.

### Exit output

Sandy communicates naturally and contextually while preserving identity,
privacy, recipient boundaries, and explicit action separation.

## Phase 6 — Agency & Action

**Status:** Planned.
**Dependency:** Phase 5 interaction, Phase 4 context, Phase 3 security/Agency.

### Owns

Action engine, multi-step workflows, app/file/communication actions,
scheduling, background work, long-running tasks, waiting states, result
verification, failure recovery, user autonomy settings, risk-based approval,
undo/correction, escalation, proactivity, and action transparency.

### Exit output

Sandy can execute authorized workflows, stop for approval, verify outcomes,
recover safely, and show what it did and why.

## Era 3 — Become intelligent

## Phase 7 — Reasoning, Decision & Planning

**Status:** Planned.
**Dependency:** Phases 3–6.

### Owns

Decision context, objectives, alternatives, trade-offs, goal alignment,
consequence and risk analysis, value of information, recommendations,
constructive disagreement, goal-to-plan decomposition, milestones,
dependencies, capacity/resources, schedules, adaptive replanning, completion
prediction, early warning, scenarios, what-if analysis, counterfactuals,
uncertainty, ambiguity, evidence gaps, and meaning/context interpretation.

### Exit output

Sandy can explain and compare choices and produce adaptable, evidence-grounded
plans without overstating certainty.

## Phase 8 — Research, Learning & Creativity

**Status:** Planned.
**Dependency:** Phases 3, 4, and 7.

### Owns

Research planning, query and source strategy, primary/secondary source work,
evidence extraction, source reliability, contradiction analysis, synthesis,
investigation, research monitoring, personalized learning paths, practice,
mastery, retention, teach-back, meta-learning, creative context, taste/style,
idea capture and evolution, generation, variation, remixing, writing, design,
visual/audio/video creativity, critique, and creative memory.

### Exit output

Sandy can investigate, teach, create, critique, and maintain intellectual and
creative continuity with evidence and provenance.

## Phase 9 — Life Intelligence

**Status:** Planned.
**Dependency:** Phases 3–8.

### Owns

Routine recognition and recovery, daily/weekly planning, personal state and
capacity, sleep/activity/wellness support, relationship maintenance, social
planning, household operations, shopping, inventory, deliveries, appointments,
renewals, repairs, travel preparation, forms, follow-ups, life direction,
long-term goals, life chapters, milestones, lessons, and life archive.

### Safety boundary

Wellness and life guidance must remain appropriately uncertain and must not be
presented as professional medical, legal, or financial authority.

### Exit output

Sandy can coordinate everyday life and long-term personal direction using
memory, context, communication, action, and planning.

## Phase 10 — Financial, Business & Professional Intelligence

**Status:** Planned and safety-sensitive.
**Dependency:** Phases 3–9 plus financial privacy and approval controls.

### Owns

Financial context, accounts, income, expenses, bills, subscriptions, budgets,
savings, debt, insurance, tax administration, forecasting, net worth, business
state and health, statements, cash flow, runway, revenue, margins, unit
economics, sales, customers, retention, products, marketing, operations,
vendors, strategy, competition, hiring, investment, funding, executive
briefings, risk radar, delegation, and business memory.

### Exit output

Sandy can analyze and explain financial/business information with provenance,
uncertainty, human approval, and appropriate professional disclaimers.

## Era 4 — Become an evolving entity

## Phase 11 — Multi-Agent Intelligence & Self-Improvement

**Status:** Planned.
**Dependency:** Phases 1–10 and measurable outcome telemetry.

### Owns

Specialist role selection, decomposition, parallelization, internal debate,
quality review, delegation, verification, capability registry and discovery,
versioning, compatibility, provider comparison, reliability/cost tracking,
resource allocation, rate-limit awareness, metacognition, capability and
limitation awareness, confidence calibration, error memory, self-critique,
self-correction, experiments, rollback, and improvement measurement.

### Safety boundary

Self-improvement cannot modify identity, permissions, approval policy, safety
controls, or durable truth without explicit governance and rollback.

### Exit output

Sandy can measure its performance, identify weaknesses, test improvements, and
adopt only verified improvements.

## Phase 12 — Unified Autonomous Sandy

**Status:** Planned; final governance gate required.
**Dependency:** Phases 1–11.

### Owns

Unified identity, memory, context, perception, communication, Agency,
autonomy, decisions, planning, research, learning, creativity, life, finance,
business, relationships, multi-agent coordination, capability ecosystem,
continuity, future simulation, self-awareness, and self-improvement.

### Required governance

Define autonomy levels, human override, auditability, privacy, emergency stop,
rollback, capability revocation, cross-device trust, failure containment, and
long-term data stewardship before enabling mature autonomous behavior.

### Exit output

A persistent personal intelligence that can understand, remember, reason,
communicate, act, verify, learn, and improve while remaining bounded by user
authority and system governance.

## Era 5 — Become a distributed personal intelligence

## Phase 13 — Multi-Device Sandy & Remote Capability Orchestration

**Status:** Planned — dedicated future phase; implementation not started.
**Dependency:** Phase 6A plus the completed contracts and governance from
Phases 7–12.

### Owns

Device identity and trusted registration, cryptographic pairing, credential
lifecycle, authenticated transport, versioned capability negotiation,
device-specific sensor selection, cross-device bounded sessions, durable remote
command identity, target-local consent, offline reconciliation, cross-device
response routing, artifact transfer and retention, companion applications,
platform adapters, resource arbitration, and future authority migration.

### Must not assume

Every platform supports identical permissions, background capture, sensor APIs,
or continuous connectivity. Unsupported platform behavior must remain explicit.
Remote transport does not gain Security or Agency authority, and transport
acknowledgement does not prove physical effect.

### Exit output

Sandy can operate as one trusted assistant across accepted devices while
preserving one authority model, exact target binding, local permission rules,
bounded sessions, provenance, recovery, privacy, and human control.

## 6. Cross-phase acceptance model

Each phase or named workstream has four gates:

### Gate A — Contract

Interfaces, data ownership, scope, provenance, lifecycle, and failure states
are documented before implementation.

### Gate B — Behavioral implementation

The feature works through the supported interface and does not bypass an
earlier phase authority.

### Gate C — Evidence

Unit, integration, persistence/recovery, security/privacy, provider, and
real-world/manual acceptance evidence exists.

### Gate D — Closure

The phase has a closure report, accepted limitations, carryover register,
regression result, and updated status in this master document.

## 7. Master completion definition

The Sandy project is not complete when all catalogue lines have been copied
into phase documents. It is complete only when every capability family has:

```text
an owner
an implementation phase
a dependency chain
an acceptance contract
evidence
an explicit status
```

The ultimate feature experience is an emergent result of the completed systems:

```text
observe → understand → remember → interpret → predict
→ decide → plan → act → verify → learn → improve
```

The project remains on track when each phase closes its own boundary before
the next phase expands the system, and when later capabilities do not leak into
earlier-phase acceptance claims.

## 8. Detailed phase execution register

The following register is the detailed working plan. It is intentionally
redundant with the ownership table because it is used during implementation,
review, and closure. A phase may consume another phase's output, but it may
not silently take ownership of that output.

### Phase 1 detailed register — Sandy Core

#### Product intent

Create the smallest complete Sandy that can start, communicate, retain its
runtime state, expose controlled capabilities, and fail safely. Phase 1 is the
platform layer for every later phase.

#### Feature coverage

- MacBook/local Sandy presence and startup;
- initial interface and command handling;
- conversation input/output;
- basic file creation, reading, and assistance contracts;
- basic tool and capability registration;
- basic task and result tracking;
- initial notifications and background-work boundaries;
- basic user preference storage;
- baseline personality and response configuration;
- basic context and world-model containers;
- logging, diagnostics, configuration, and error reporting;
- persistence, schema, migration, and test harness foundations;
- initial identity, security, approval, and action contracts.

#### Required architecture

```text
interface → kernel → service contracts → persistence
                         ├─ identity
                         ├─ conversation
                         ├─ memory/context foundation
                         ├─ capability registry
                         └─ security boundary
```

No Phase 1 service may depend directly on a particular model provider or
external application. Provider adapters must sit behind contracts.

#### Implementation order

1. Repository and runtime baseline.
2. Kernel lifecycle and configuration.
3. Identity and runtime metadata.
4. Conversation interface and input validation.
5. Persistence, schema, migrations, and recovery.
6. Memory/context foundation.
7. Capability and tool registry.
8. File/task/result boundaries.
9. Security, approval, and error handling.
10. Vertical integration and regression suite.

#### Exit evidence

- clean startup and shutdown;
- isolated data directory behavior;
- deterministic conversation tests;
- persistence and restart tests;
- malformed-input and failure tests;
- capability registration and denial tests;
- file/task/result tests;
- security baseline;
- documented limitations and provider matrix.

#### Explicit carryover

Mobile presence, cross-device continuity, universal search, broad application
connectivity, communication execution, mature autonomy, and live perception
remain later-phase capabilities even if Phase 1 contains their interfaces.

### Phase 2 detailed register — Intelligence & Continuity

#### Product intent

Connect the Phase 1 foundations into a reliable real conversation pipeline.
The phase exists to prevent Sandy from merely having memory, context, tools,
and identity as disconnected components.

#### Feature coverage

- real model/provider configuration and bounded model calls;
- intelligence orchestration;
- intent and statement/question classification;
- context assembly and prioritization;
- grounded use of identity, memory, knowledge, goals, and capabilities;
- explicit durable-memory proposal and confirmation;
- truthful save/no-save behavior;
- contradiction, correction, and supersession handling;
- multi-turn conversation continuity;
- learning integration and controlled tool selection;
- Agency handoff with security and approval checks;
- observability, provider reporting, evaluation, and acceptance trails.

#### Required architecture

```text
input → perception → conversation → orchestrator
       → context assembly → reasoning → provider
       → validation → response or Agency handoff
```

The model is an interpreter. It is not the authority for identity, memory,
permissions, approvals, or action results.

#### Acceptance scenarios

- identity-prompt resistance;
- statement versus question behavior;
- pending memory proposal isolation;
- explicit confirmation and rejection;
- durable-memory truthfulness;
- correction and conflict resolution;
- deterministic “what do you know?” behavior;
- relationship and project retrieval;
- capability denial and unregistered action behavior;
- provider timeout, retry, and unavailable-provider behavior;
- conversation restart and isolated-data behavior.

#### Exit evidence

The Phase 2 closure report, targeted acceptance suite, complete regression,
provider classification, security evidence, and manual real-model transcript
must all exist. Phase 2 is closed; later work must not reopen it for features
owned by Phases 3–12.

### Phase 3 detailed register — Memory & Personal Knowledge

#### Product intent

Turn conversation history and explicit user knowledge into trustworthy,
durable, explainable personal intelligence.

#### Feature coverage

- episodic, semantic, procedural, preference, relationship, project, decision,
  goal, routine, experience, communication, financial, creative, research,
  environmental, and personal-state memory contracts;
- importance, relevance, worthiness, consolidation, compression, retrieval,
  search, contextual recall, confidence, provenance, freshness, staleness,
  decay, revival, and history;
- direct versus inferred and observed versus reported knowledge;
- contradiction detection, reconciliation, correction, and supersession;
- people, aliases, organizations, projects, places, events, decisions, goals,
  preferences, lessons, and typed/qualified relationships;
- timelines, prior-work history, relationship history, and explainability;
- hybrid retrieval and semantic fallback;
- memory privacy, sensitivity, isolation, backup/restore, migrations, and
  provider boundaries.

#### Required invariants

1. A proposal is not durable truth.
2. Model output is not durable truth.
3. A memory cannot grant authority.
4. A newer correction must not erase explainable history.
5. Unknown remains unknown.
6. Every important answer can identify supporting evidence.
7. Personal data cannot cross user or conversation scope.

#### Exit evidence

Phase 3 closure report, complete regression, lifecycle tests, graph tests,
relationship qualifier tests, explainability tests, backup/restore tests,
provider matrix, security tests, and manual acceptance trail.

### Phase 4 detailed register — Context & Perception

#### Product intent

Represent what appears to be happening around the user now without converting
temporary evidence into durable personal truth or permission.

#### Feature coverage

- ContextSource and Observation contracts;
- temporary Context State;
- source, scope, timestamps, freshness, expiry, provenance, and confidence;
- duplicate and out-of-order event handling;
- conflict representation and change detection;
- time, timezone, schedule, meeting, activity, and attention context;
- location, movement, travel, arrival, departure, and environment context;
- devices, applications, services, accounts, active files, screens, and
  workflows as observations;
- visual, document, screen, audio, speech, and multimodal evidence;
- bounded rooms, objects, deliveries, vehicles, and physical observations;
- deterministic fusion and Current Situation Model;
- evidence-backed explanations and scoped model projection.

#### Must reuse

Phase 3 MemoryStore, PersonalKnowledgeGraph, retrieval, reasoning,
ContextAssembler, identity, privacy, Agency, persistence, and provider
contracts. No duplicate memory, graph, search, or authority system is allowed.

#### Detailed stages

1. Observation and Context State foundation.
2. Temporal and activity context.
3. Spatial and environmental context.
4. Digital environment context.
5. Digital information context.
6. Provider-neutral perception boundary.
7. Visual and screen observations.
8. Audio and conversation observations.
9. Physical-world observations.
10. Fusion and Current Situation Model.

#### Exit evidence

The Phase 4 exit document, deterministic fixture suite, freshness/expiry
tests, conflict/fusion tests, perception safety tests, scope/privacy tests,
provider failure tests, Phase 1–3 regression, and complete manual acceptance
trail.

### Phase 5 detailed register — Interaction & Communication

#### Product intent

Make Sandy natural to live with across supported interfaces while retaining
one identity, one relationship, and one safety model.

#### Feature coverage

- text, voice, silent, discreet, ambient, notification, and quick interaction;
- voice-to-chat and chat-to-voice continuity;
- meeting mode, meeting interface, notes, summaries, decisions, commitments,
  questions, and post-meeting recall;
- email and messaging understanding;
- inbox triage, prioritization, drafting, recipient context, tone, style,
  communication history, follow-up, and commitment extraction;
- personal communication style, adaptive tone, humor, empathy, silence,
  presence intensity, and relationship-specific communication;
- adaptive interface, information density, shortcuts, attention-aware UI,
  device-specific interaction, and friction reduction.

#### Dependencies

Phase 4 supplies current situation; Phase 3 supplies personal history; Phase
6 supplies sending and other external action execution. Phase 5 may prepare or
draft an action but must not execute it without Phase 6.

#### Exit evidence

Conversation-quality tests, interface continuity tests, communication privacy
tests, recipient/scope tests, tone and personalization tests, meeting tests,
notification tests, and explicit action handoff tests.

### Phase 6 detailed register — Agency & Action

#### Product intent

Move from understanding and preparation to verified authorized execution.

#### Feature coverage

- action engine and capability invocation;
- app, file, communication, scheduling, and administrative operations;
- multi-step workflows and long-running tasks;
- background work, waiting states, follow-up, escalation, and recovery;
- autonomy settings, action-level/task-level/temporary approvals;
- risk-based approval, critical-action detection, human-in-the-loop control;
- activity visibility, action transparency, undo/correction, verification,
  result reporting, and failure containment;
- proactive opportunity/problem/commitment detection with suppression controls.

#### Required action lifecycle

```text
understand → prepare → explain → approve → execute → verify → report
                                      ↘ fail safely / recover / escalate
```

#### Exit evidence

Capability registration, approval, denial, executor, dry-run, execution,
verification, retry, timeout, rollback, audit, and cross-scope security tests.

### Phase 7 detailed register — Reasoning, Decision & Planning

#### Product intent

Help the user decide and plan using goals, constraints, evidence, uncertainty,
resources, consequences, and time.

#### Feature coverage

- decision context, objectives, importance, urgency, reversibility, options,
  trade-offs, goal alignment, risk, opportunity, confidence, information gaps,
  value of information, recommendations, constructive disagreement, bias
  detection, decision memory, and outcome learning;
- goal-to-plan decomposition, milestones, dependencies, parallel work,
  critical path, capacity, resources, schedules, estimation, buffers,
  priorities, conflicts, adaptive replanning, and recovery plans;
- completion, delay, workload, bottleneck, attention, event, and trajectory
  prediction;
- best/worst/likely scenarios, alternatives, counterfactuals, sensitivity,
  cascade effects, trigger detection, and future preparation;
- fact/inference/assumption/speculation boundaries, confidence calibration,
  ambiguity, contradictions, clarification thresholds, and stopping rules;
- personal relevance, meaning, bigger-picture interpretation, and “why does
  this matter?” explanations.

#### Exit evidence

Decision comparison, planning, uncertainty, prediction calibration, scenario,
goal alignment, outcome feedback, and explainability tests.

### Phase 8 detailed register — Research, Learning & Creativity

#### Product intent

Make Sandy a reliable researcher, teacher, intellectual partner, and creative
collaborator.

#### Feature coverage

- research context and planning;
- query generation, source discovery, primary-source research, evidence
  extraction, claim analysis, source reliability, contradiction analysis,
  synthesis, comparisons, investigations, monitoring, and research memory;
- personal learning profile, goals, roadmaps, personalized paths, practice,
  mastery, retention, spaced learning, teach-back, Socratic learning,
  meta-learning, and effectiveness measurement;
- creative context, taste/style model, inspiration and idea memory, idea
  capture/evolution/connection, generation, variation, remixing,
  transformation, writing, storytelling, visual/audio/video/design support,
  critique, experimentation, and creative project management.

#### Exit evidence

Source/provenance tests, evidence synthesis tests, contradiction tests,
learning personalization tests, mastery/retention tests, creative continuity,
critique, safety, and copyright/privacy checks.

### Phase 9 detailed register — Life Intelligence

#### Product intent

Coordinate everyday life, personal state, routines, relationships, operations,
long-term goals, and life history.

#### Feature coverage

- routine awareness, recognition, learning, optimization, recovery, and
  adaptation across daily, weekly, work, household, travel, and administrative
  routines;
- energy, attention, cognitive load, recovery, sleep, activity, nutrition,
  wellness trends, capacity, and state-to-plan adaptation;
- people, relationship history, shared history, social context, maintenance,
  preparation, conflict support, and social coordination;
- household tasks, shopping, grocery/inventory, reordering, deliveries,
  appointments, renewals, maintenance, repairs, travel preparation, packing,
  vehicles, forms, applications, follow-ups, and waiting states;
- life direction, aspirations, goals, roadmaps, strategy, future scenarios,
  trajectory, strategic reviews, experiments, life timeline, chapters,
  milestones, lessons, failures, success, wisdom, and legacy memory.

#### Safety boundary

Health, legal, social, and life guidance must preserve uncertainty and require
appropriate professional or user confirmation where necessary.

#### Exit evidence

Routine, state, relationship, operation, long-term-goal, life-archive,
privacy, and action-boundary tests.

### Phase 10 detailed register — Financial, Business & Professional Intelligence

#### Product intent

Provide evidence-backed financial, business, professional, and executive
intelligence without silently executing high-risk transactions.

#### Feature coverage

- accounts, cash flow, income, expenses, recurring expenses, bills,
  subscriptions, commitments, budgets, savings, emergency funds, purchases,
  forecasts, net worth, assets, liabilities, debt, loans, credit, insurance,
  tax administration, and financial documents;
- business identity, history, state, health, goals, strategy, statements,
  P&L, balance sheet, cash flow, runway, burn, revenue, expenses, margins,
  unit economics, break-even, forecasts, ROI, and capital allocation;
- sales, pipeline, deals, customers, segmentation, retention, churn,
  products, marketing, channels, operations, procurement, vendors, capacity,
  and bottlenecks;
- assumptions, competition, market, positioning, scenarios, trade-offs,
  hiring, build/buy, funding, investment, post-mortems, and institutional
  business memory;
- executive briefings, founder bottlenecks, attention allocation, delegation,
  decision preparation, opportunity radar, risk radar, and follow-up.

#### Exit evidence

Financial data provenance, sensitivity, privacy, calculation correctness,
forecast uncertainty, approval, audit, and no-unauthorized-transaction tests.

### Phase 11 detailed register — Multi-Agent Intelligence & Self-Improvement

#### Product intent

Allow Sandy to organize specialized internal work and improve only through
measured, reversible, governed changes.

#### Feature coverage

- specialist roles: researcher, planner, decision analyst, financial/business
  analyst, communicator, creative, coder, memory, relationship, learning,
  security, critic, devil's advocate, project manager, and synthesizer;
- role selection, combination, decomposition, parallelization, internal debate,
  quality review, shared context/memory, delegation, supervision, verification,
  failure recovery, and performance tracking;
- capability registry, discovery, description, versioning, compatibility,
  dependencies, provider comparison, reliability, quality, cost, routing,
  combination, upgrade, replacement, rollback, and user-created capabilities;
- compute, model, memory, storage, network, device, API, rate-limit, time,
  attention, energy, financial, human, and project resource intelligence;
- cost awareness, estimation, actual tracking, forecasting, anomalies,
  optimization, quality/speed trade-offs, and budgets;
- capability/limitation/knowledge-boundary awareness, confidence calibration,
  assumptions, bias, blind spots, self-critique, error memory, escalation,
  performance tracking, experiments, skill refinement, and improvement memory.

#### Exit evidence

Delegation, shared-context, quality, cost, resource, self-evaluation,
experiment, rollback, permission, and regression tests.

### Phase 12 detailed register — Unified Autonomous Sandy

#### Product intent

Integrate all preceding systems into one persistent personal intelligence while
preserving user control, auditability, privacy, and recoverability.

#### Feature coverage

Unified identity, memory, personal knowledge, context, perception, personality,
communication, Agency, autonomy, decisions, planning, prediction, research,
learning, creativity, life, relationships, finance, business, goals, future
simulation, self-awareness, self-improvement, multi-agent intelligence,
capability ecosystem, archive, continuity, and presence.

#### Mandatory governance before release

- autonomy levels and user controls;
- human override and emergency stop;
- capability revocation;
- audit logs and explainability;
- privacy and retention policy;
- cross-device trust and recovery;
- failure containment and rollback;
- protection against self-modifying permissions or identity;
- explicit treatment of high-impact financial, health, legal, and social use.

#### Exit evidence

Full-system regression, long-running continuity, cross-domain scenario tests,
governance review, red-team safety review, provider-failure review, recovery
tests, and a final human acceptance decision.

## 9. Complete feature coverage checklist

Use this checklist when reviewing `features.md`. Every numbered feature must
be classified as `complete`, `foundation`, `planned`, `deferred`, or
`rejected/renamed`, and must point to one row below.

### Core and presence

- [ ] MacBook/local presence — Phase 1
- [ ] mobile and dedicated-device presence — Phase 5/12
- [ ] app connectivity and permission-based access — Phase 1 foundation, Phase 6 execution
- [ ] calling, notification escalation, and remote presence — Phase 5/9/12
- [ ] search and universal search — Phase 8, with Phase 4 only providing context
- [ ] file creation/reading/assistance — Phase 1 foundation; richer operations Phase 6

### Memory and personal understanding

- [ ] personal and multiple memory types — Phase 3
- [ ] life context and personal history — Phase 3 foundation, Phase 9 completion
- [ ] contextual recall and second-brain behavior — Phase 3/8
- [ ] habit awareness and meaning — Phase 7/9
- [ ] relationship memory and evolution — Phase 3 foundation, Phase 9 completion

### Context and perception

- [ ] time, location, activity, meetings, attention, travel — Phase 4
- [ ] devices, apps, services, accounts, files, workflows — Phase 4
- [ ] screen, image, document, diagram, audio, speech, speaker, ambient context — Phase 4
- [ ] current situation, context graph, change, freshness, confidence — Phase 4
- [ ] physical rooms, objects, deliveries, vehicles, embodiment observations — Phase 4 bounded scope / Phase 9 operations

### Communication and personality

- [ ] chat, voice, silent, notification, and meeting interfaces — Phase 5
- [ ] communication management, drafting, style, tone, recipient context — Phase 5
- [ ] emotional intelligence, empathy, humor, silence, presence — Phase 5/9
- [ ] relationship-specific and adaptive communication — Phase 5/9

### Action and autonomy

- [ ] action engine and multi-step actions — Phase 6
- [ ] workflows, app/file/communication/scheduling operations — Phase 6
- [ ] approval boundaries, autonomy settings, undo, transparency, verification — Phase 6
- [ ] proactive assistance and initiative — Phase 6, governed by Phase 4 context
- [ ] user-controlled autonomy and escalation — Phase 6/12

### Reasoning and planning

- [ ] goals, decisions, alternatives, trade-offs, risks, opportunities — Phase 7
- [ ] planning, milestones, dependencies, capacity, schedules — Phase 7
- [ ] prediction, early warning, scenarios, what-if, counterfactuals — Phase 7
- [ ] uncertainty, ambiguity, evidence, assumptions, meaning — Phase 7

### Research, learning, creativity

- [ ] research strategy, sources, evidence, synthesis, investigation — Phase 8
- [ ] learning profile, paths, practice, mastery, retention — Phase 8
- [ ] creative memory, ideas, writing, design, media, critique — Phase 8

### Life, finance, and business

- [ ] routines, wellness, state, capacity, life planning — Phase 9
- [ ] relationships, social planning, household, travel, life archive — Phase 9
- [ ] personal finance, tax, debt, insurance, forecasting — Phase 10
- [ ] business, commercial, executive, and professional intelligence — Phase 10

### Multi-agent and entity evolution

- [ ] specialist agents, delegation, debate, synthesis, verification — Phase 11
- [ ] capability ecosystem, resources, cost, provider routing — Phase 11
- [ ] metacognition, self-evaluation, experiments, rollback, improvement — Phase 11
- [ ] unified persistent entity and mature autonomy — Phase 12

This checklist is a review index, not a claim that every checked family is
already implemented. Current completion remains limited to the statuses in
Section 2.

## 10. Phase handoff contract

Before starting a phase, the team must record:

1. the exact feature families entering scope;
2. the prior-phase contracts being reused;
3. the new data authorities being introduced;
4. the capabilities explicitly excluded;
5. the automated test files to add or extend;
6. the manual acceptance trail;
7. the provider profile and environment;
8. the privacy and security review;
9. the rollback and migration plan;
10. the exit evidence required for closure.

At handoff, the next phase may consume the previous phase's output but may not
silently change its ownership or acceptance definition.

## 11. Final project decision rule

The Sandy roadmap remains valid only if all of the following stay true:

- durable truth has one owner;
- temporary context has one owner;
- communication and execution remain separate;
- model output remains evidence or interpretation, not authority;
- every action has a capability, scope, approval, executor, and outcome;
- every feature family has a phase owner and acceptance evidence;
- every closed phase remains regression-protected;
- later-phase ambitions do not inflate earlier-phase completion;
- autonomy is introduced only after observability, verification, and rollback;
- the final system is evaluated by behavior and evidence, not by document size.
