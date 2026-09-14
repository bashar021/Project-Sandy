# Sandy Architecture Part 03 — Memory System

## Purpose

The Memory System stores and manages the experiences, facts, preferences, decisions, relationships, projects, goals, and knowledge that allow Sandy to develop a history with the user.

Memory should be treated as an intelligence system, not merely a database.

## Memory types

- Episodic
- Semantic
- Procedural
- Preference
- Relationship
- Project
- Decision
- Goal
- Routine
- Communication
- Financial
- Business
- Creative
- Research
- Environmental
- Personal-state
- Life-history

## Memory lifecycle

```text
Experience
   ↓
Candidate Memory
   ↓
Importance Evaluation
   ↓
Contextualization
   ↓
Storage
   ↓
Consolidation
   ↓
Retrieval
   ↓
Application
   ↓
Outcome
   ↓
Memory Update
```

## Memory formation

Potential sources:

- conversation
- explicit user instruction
- behavior
- choices
- corrections
- outcomes
- demonstrations
- documents
- meetings
- communication
- projects
- research
- context
- repeated patterns

## Memory metadata

A memory should be associated with concepts such as:

- importance
- relevance
- confidence
- provenance
- timestamp
- validity
- source
- direct/inferred status
- observed/reported status
- context
- relationships
- expiration
- update history

## Retrieval

Memory retrieval should be:

- contextual
- semantic
- temporal
- relational
- project-aware
- goal-aware
- state-aware
- predictive
- conversational

Sandy should retrieve memories because they matter to the current situation, not simply because keywords match.

## Consolidation

Repeated experiences should become higher-level knowledge.

Example:

```text
Many individual experiences
        ↓
Repeated pattern
        ↓
Learned preference
        ↓
Personal rule / prediction
```

## Contradiction handling

The system should support:

- contradiction detection
- evidence comparison
- confidence adjustment
- temporal validity
- reconciliation
- user correction
- versioned beliefs

## Memory decay

Not everything should remain equally prominent forever.

Memory can become:

- active
- dormant
- compressed
- outdated
- superseded
- archived
- revived

## Memory graph

```text
Person
 ├── Relationship
 ├── Conversation
 ├── Project
 ├── Decision
 ├── Goal
 ├── Preference
 └── Experience
```

## Design principle

> Sandy should remember what matters, know why it remembers it, know how reliable it is, and know when it should be recalled.

## Key outcome

Memory should turn Sandy from an assistant with context into an entity with **history, experience, and accumulated understanding**.
