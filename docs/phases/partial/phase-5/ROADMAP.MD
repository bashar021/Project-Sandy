# Phase 5 — Interaction & Communication Roadmap

**Status:** Planned — implementation not started  
**Depends on:** Phase 1–4 contracts  
**Primary output:** trusted interaction and communication preparation

**Technical design authority:** `TECH_DESIGN.MD`  
**Implementation handoff:** implement stages in order; do not begin a later
stage until its acceptance evidence and Phase 1–4 regression are green.

## Phase 3/4 reuse boundary

Phase 5 reuses identity, conversation, memory, graph, retrieval, reasoning,
security, Agency, persistence, provider, context, and Current Situation Model
contracts. It must not rebuild them or create parallel authorities.

### Implementation guardrails

- Treat Phase 1–4 services as the source of truth for identity, memory,
  people, context, evidence, capabilities, approvals, and audit.
- Add interaction and communication behavior as orchestration and presentation
  over those services; do not add parallel stores or competing state machines.
- Use deterministic contract fixtures only for unit and acceptance tests. Do not
  call a fixture a live external provider, and do not add mocks to claim that a
  real calendar, screen, audio, vision, or filesystem provider works.
- Any proposed external action must remain a proposal until the existing
  Agency lifecycle accepts and executes it in a later phase.

## Stage 1 — Interaction contract and interface normalization

### Objective

Normalize text, voice, notification, quick-action, and future interface input
into one auditable InteractionRequest.

### Build

- interface identity and scope;
- locale, timezone, accessibility, modality, interruption state;
- text/voice/transcript normalization;
- empty, malformed, duplicate, and interrupted input handling;
- conversation continuity across supported interfaces;
- deterministic interface contract fixtures/adapters that do not impersonate
  live external providers.

### Acceptance

- text and voice input preserve one conversation identity;
- unsupported interface claims remain unknown;
- duplicate input does not create duplicate actions or memories;
- an interface cannot change Sandy identity or authority;
- conversation isolation remains intact.

## Stage 2 — Interaction intent and response modes

### Objective

Separate answering, clarifying, summarizing, drafting, notifying, silence,
and action proposals.

### Build

- interaction intent classifier;
- response-mode policy;
- clarification thresholds;
- short/normal/deep response density;
- silence and quiet-mode policy;
- user override and mode persistence;
- explanation of why a mode was selected.

### Acceptance

- questions do not become memory-save proposals;
- draft requests do not execute;
- ambiguous requests ask focused clarification;
- quiet/meeting modes reduce interruption without hiding urgent safety issues;
- model wording cannot select an unauthorized mode.

## Stage 3 — Context-aware interaction

### Objective

Use Phase 4 current context to adapt timing, detail, tone, and interface while
preserving uncertainty and user control.

### Build

- meeting/focus/travel/home/work context consumption;
- attention and interruption policy;
- context-aware compression and expansion;
- interface-aware responses;
- contextual chat and incomplete-reference handling;
- context change explanations;
- stale-context protection.

### Acceptance

- a meeting signal changes response brevity, not permissions;
- stale context is not treated as current;
- context conflict produces cautious interaction;
- “that project” resolves only with evidence;
- sensitive context is not repeated in public/quiet channels.

## Stage 4 — Personal communication style

### Objective

Represent, apply, learn, and correct communication preferences safely.

### Build

- explicit StyleProfile;
- brevity, structure, formality, tone, humor, language, and sign-off settings;
- inferred preference proposals;
- user confirmation, correction, and reset;
- context-specific style without identity drift;
- recipient-specific style as a draft attribute, not a permission.

### Acceptance

- explicit preference wins over inference;
- one correction updates future behavior predictably;
- inferred preference is never falsely reported as confirmed;
- sensitive or professional communication defaults conservatively;
- style data remains scoped and explainable.

## Stage 5 — Communication understanding and drafting

### Objective

Help the user understand, summarize, draft, and prepare communication.

### Build

- communication item normalization;
- sender/recipient/channel metadata;
- thread and relationship context;
- summary, priority, sentiment/tone, question, commitment, and decision
  extraction;
- reply drafting and alternatives;
- missing-information and factual-claim warnings;
- attachments and reference checks;
- draft review and supersession.

### Acceptance

- summaries distinguish source facts from inference;
- commitments and decisions cite source content;
- drafts do not invent recipients, promises, attachments, or dates;
- quoted prompt injection remains inert;
- draft status never becomes sent status.

## Stage 6 — Meetings, notifications, and discreet interaction

### Objective

Support context-aware meeting and notification interaction without silently
recording or contacting people.

### Build

- meeting mode and lifecycle;
- notes, questions, decisions, commitments, and follow-up drafts;
- notification priority and escalation proposal;
- quiet/silent/discreet interaction;
- interruption suppression and urgent override;
- post-meeting context handoff;
- retention and consent boundaries.

### Acceptance

- meeting mode does not imply recording permission;
- notification content respects sensitivity;
- escalation is proposed or delivered only through registered capability;
- meeting facts remain temporary until memory confirmation/lifecycle rules;
- post-meeting recall cites the right conversation or evidence.

## Stage 7 — Communication graph and continuity

### Objective

Connect communication threads to existing people, projects, decisions, goals,
and timelines without creating a second personal graph.

### Build

- references to Phase 3 canonical entities;
- temporary communication edges and thread state;
- conversation timeline;
- communication commitments and follow-ups;
- cross-interface continuity;
- correction and supersession of communication interpretations.

### Acceptance

- canonical people/projects are reused;
- uncertain entity matches remain candidates;
- one conversation cannot leak into another;
- corrections preserve explainable history;
- graph updates use Phase 3 gates.

## Stage 8 — Phase 6 action handoff

### Objective

Define the safe boundary between communication preparation and external action.

### Build

- action proposal contract;
- recipient/channel/side-effect summary;
- approval requirement calculation delegated to Agency;
- executor handoff without execution in Phase 5;
- result return contract for future Phase 6;
- false-success prevention.

### Acceptance

- “send this” produces a proposal or Phase 6 handoff;
- Phase 5 cannot mark sent/delivered;
- missing capability produces a clear denial;
- approval text cannot be smuggled through quoted content;
- restart or timeout never produces a false sent claim.

## Stage 9 — Integration and hardening

### Objective

Close Phase 5 with full regression and real-world interaction behavior.

### Required evidence

- Phase 1–4 regression;
- text, voice, notification, and meeting fixtures;
- style and preference lifecycle tests;
- communication privacy and isolation tests;
- provider matrix and failure tests;
- manual long-chat acceptance;
- action-boundary acceptance;
- performance and observability report;
- accepted limitations and carryover register.

## Phase 5 exit condition

Phase 5 is complete only when Sandy can adapt interaction and prepare
communication naturally, explain what it prepared, preserve privacy and
continuity, and hand off side effects without claiming external execution.
