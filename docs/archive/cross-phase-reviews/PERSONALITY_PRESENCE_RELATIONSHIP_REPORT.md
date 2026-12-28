# Sandy Phase 1 — Personality / Presence / Relationship Report

## Executive Summary

| Item                    | Result                                              |
| ----------------------- | --------------------------------------------------- |
| Layer                   | **Personality / Presence / Relationship — Initial** |
| Baseline before changes | 138 passed                                          |
| Final test count        | 173                                                 |
| Passed                  | 173                                                 |
| Failed                  | 0                                                   |
| Kernel launch           | PASS (`python -m src.sandy.kernel`)                 |
| Two-process restart     | PASS                                                |
| SQLite integrity        | PASS (tables + relationship_facts FK present)       |
| Assessment              | **COMPLETE** for Phase 1 foundation scope           |

This layer provides a persistent, inspectable, restart-safe interaction foundation: Sandy’s communication personality, explicit user interaction preferences, conversation-scoped presence, and explicit relationship metadata. It does **not** simulate emotions, infer psychology, invent trust/attachment, generate goals, or execute actions.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 173 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...

# Two-process restart (temporary data_dir): PROCESS_ONE_OK → PROCESS_TWO_OK → RESTART_TEST_PASS
```

---

## Scope

Implemented:

- `PersonalityProfile` with bounded dimensions + version metadata
- Default primary personality (authoritative persistent state)
- `InteractionPreferences` separate from personality
- Conversation-scoped `PresenceState`
- `RelationshipProfile`, `RelationshipFact`, `RelationshipMilestone`
- Explicit preference / personality / presence / relationship APIs + explain APIs
- `InteractionContext` for model boundary (presentation only)
- Additive `ContextSnapshot` fields
- Kernel wiring + SQLite persistence + restart / isolation / safety tests

Deferred (intentionally):

- Autonomous preference extraction from chat
- Emotion engines / affective computing
- Psychological profiling / attachment / trust inference
- Personality evolution / multi-personality switching
- Multi-user social graphs / voice / visual presence
- Relationship scoring / manipulation / dependency mechanisms

---

## Architecture

```text
Identity
   ↓
Personality
   ↓
User Interaction Preferences
   ↓
Presence
   ↓
Relationship
   ↓
Context
   ↓
Conversation / Model
```

Distinctions preserved:

| Concept      | Answers                                           |
| ------------ | ------------------------------------------------- |
| Identity     | Who Sandy is                                      |
| Personality  | How Sandy generally communicates                  |
| Preferences  | How the user wants Sandy to communicate           |
| Presence     | How Sandy is interacting in this conversation     |
| Relationship | Explicit recorded relationship metadata           |
| Context      | What matters now (assembled, not stored as owner) |
| Memory       | General durable memory (not personality settings) |
| Reasoning    | Factual evaluation (unaffected by personality)    |
| Planning     | Plans/decisions/predictions math (unaffected)     |
| Agency       | Not implemented / executes nothing                |

Kernel exposes:

- `kernel.personality` (`PersonalityService`)
- `kernel.personality_store`
- `kernel.interaction_preferences` (service facade)
- `kernel.relationship` / `kernel.relationship_store`
- `kernel.presence` (service facade)

---

## Data Models

### PersonalityProfile

`personality_id`, `name`, `description`, `communication_style`, `verbosity`, `formality`, `warmth`, `directness`, `humor`, `explanation_depth`, `initiative`, `version`, timestamps.

Default: conversational / medium / neutral / warm / balanced / light / standard / balanced, version `1.0.0`.

Persisted in `personality_profiles`. Single primary id: `personality-primary`.

### InteractionPreferences

`preference_id`, `subject_id`, verbosity/response_style/technical_depth/explanation_preference/proactive_suggestions/clarification_preference/formatting_preference/language, `source`, timestamps.

Persisted in `interaction_preferences`. Explicit API updates use provenance `explicit`.

### PresenceState

`presence_id`, `conversation_id` (unique), `interaction_mode`, `tone`, `focus`, `active_preference_source`, timestamps.

Persisted in `presence_states`. Conversation-scoped; not inherited by other conversations.

### RelationshipProfile

`relationship_id`, `subject_id` (`user-primary`), `relationship_type` (`user|collaborator|operator|administrator|developer|other`), `familiarity`, `communication_notes`, `source`, timestamps.

No numeric trust field (deferred; avoids silent trust inference). Social labels like `friend`/`partner`/`family` rejected.

### RelationshipFact

`fact_id`, `relationship_id`, `content`, `source`, optional `memory_id`, timestamps.

### RelationshipMilestone

`milestone_id`, `relationship_id`, `milestone_type`, `description`, optional `conversation_id`, `source`, `created_at`.

Allowed milestone types are system-defined only (e.g. `first_conversation`, `preference_updated`).

### InteractionContext

Non-persisted presentation bundle: personality + preferences + presence + relationship dicts, passed to `ModelInterface.generate(...)`. MockModel records it for tests; does not own persistence.

---

## Context Integration

`ContextSnapshot` additive fields:

- `personality_profile`
- `interaction_preferences`
- `relationship_profile`
- `presence_state` (only when `conversation_id` provided and presence exists; otherwise `None`)

Context assembles active interaction state; it does not become the storage layer.

---

## Safety Boundaries

The system does **NOT**:

- infer emotions
- infer psychological traits
- infer attachment
- infer trust from behavior
- invent relationship labels from conversation
- generate goals / motivations from relationship talk
- manipulate users (guilt, dependency, exclusivity)
- simulate persistent internal emotions
- create an `emotions` table
- execute actions / agency

Only explicitly recorded, user/system-controlled structured data is stored.

Conversation content such as “you are my best friend / I trust you / I feel lonely” does **not** mutate relationship type, facts, milestones, preferences, or presence.

---

## Isolation Guarantees (tested)

- Changing preferences does not mutate personality (and vice versa).
- Presence for conversation A does not appear on conversation B.
- Personality changes do not alter Reasoning conclusions for the same factual context.
- Personality / preference changes do not alter plan ready-steps, progress, decision scores, or prediction confidence.
- Relationship updates do not invent goals/values/motivations.

---

## Known Limitations

Deferred to later phases:

- autonomous preference extraction
- advanced emotional modeling / affective computing
- deep relationship modeling / multi-user relationships
- personality evolution / adaptive learning
- autonomous social reasoning
- voice / visual presence
- distributed identity
- advanced personalization
- autonomous emotional inference
- numeric trust scoring (only if explicitly user-controlled)

---

## Deviations

1. **No numeric `trust` field** on `RelationshipProfile` — omitted intentionally for Phase 1 simplicity and to avoid inferred trust semantics.
2. **Subject id abstraction** — uses stable `user-primary` (no auth system introduced).
3. **Kernel facade names** — `interaction_preferences`, `relationship`, and `presence` point at `PersonalityService` methods rather than separate service classes, matching existing Goals/Planning coordination style while keeping one module.

---

## Test Coverage Added

- Personality: default, validation, update, reset, version, explain
- Preferences: create/update/clear/reset, persistence isolation from personality, explain
- Presence: create/update/clear, conversation scoping, validation, explain
- Relationship: create/update, type enforcement, facts, milestones, explain
- Safety: no emotion/psychology/trust inference, no goal invention, no manipulation helpers
- Context: snapshot integration; presence absent without conversation
- Reasoning / Planning isolation
- Conversation `InteractionContext` assembly
- Two-process restart persistence
- Full regression (prior layers remain green)

---

## Definition of Done Checklist

- [x] PersonalityProfile exists, persistent, bounded, versioned, defaulted, inspectable, updatable, resettable
- [x] InteractionPreferences exists and is separate from personality
- [x] PresenceState conversation-scoped and inspectable
- [x] RelationshipProfile / facts / milestones explicit and persistent
- [x] ContextSnapshot integrates personality/preferences/presence/relationship
- [x] Conversation consumes interaction context; model boundary remains clean
- [x] Personality does not alter reasoning conclusions or planning math
- [x] No psychological inference / emotion engine / manipulation / silent relationship mutation
- [x] Explanation APIs exist
- [x] SQLite persistence + restart test pass
- [x] Full regression suite passes
- [x] Kernel launches
- [x] This report exists with observed results
