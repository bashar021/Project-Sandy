# Phase 2 — Data Model

## Principle

Extend the Phase 1 data model. Do not create a competing state or memory system.

The database remains:

```text
data/sandy.db
```

Existing Phase 1 tables remain authoritative.

## Existing records reused

- `system_state`
- `runtime_instances`
- `schema_migrations`
- `memories`
- `knowledge`
- conversations/messages
- world/context records
- reasoning records
- goals/values/motivations
- plans/decisions/predictions
- personality/presence/relationship records
- capabilities/actions/approvals/outcomes
- agents/tasks/results
- experiences/learning signals
- security principals/grants/events
- backup/export/infrastructure records

## New conceptual objects

### ModelRequest

```text
request_id
interaction_id
provider_id
model_id
created_at
request_type
context_version
status
timeout_ms
token_budget
```

### ModelResponse

```text
response_id
request_id
created_at
status
content/reference
finish_reason
usage_metadata
provider_metadata
error_code
```

### ContextPackage

A bounded selection of existing information for one interaction.

```text
context_id
interaction_id
created_at
context_version
selection_policy_version
token_budget
```

Its items conceptually contain:

```text
source_type
source_id
relevance
provenance
confidence
priority
inclusion_reason
```

### Evidence

Evidence can originate from:

```text
conversation
memory
knowledge
world model
goal
plan
action outcome
user statement
system state
```

Evidence must preserve provenance.

### ReasoningRun

Connects:

```text
interaction
→ context
→ evidence
→ reasoning
→ model request
→ model response
→ bounded reasoning result
```

Store structured metadata such as confidence, uncertainty, missing information, and mode. Do not persist hidden chain-of-thought.

## Interaction trace

A useful trace is:

```text
interaction_id
 ├─ perception input
 ├─ conversation message
 ├─ context package
 ├─ memory retrieval
 ├─ knowledge retrieval
 ├─ reasoning run
 ├─ model request
 ├─ model response
 ├─ response output
 ├─ optional action
 ├─ action outcome
 └─ learning signal
```

## Memory boundary

Phase 2 must not create another memory database.

```text
MemoryStore → owns memories
KnowledgeStore → owns knowledge
ContextOrchestrator → selects them
```

## Phase 3 compatibility

Leave room for later:

- memory consolidation;
- memory history/versioning;
- decay/revival;
- episodic/semantic/procedural refinement;
- personal knowledge graph;
- evidence timelines;
- knowledge evolution.

## Integrity

Every new persistent record should have a stable ID, timestamp, source/owner where applicable, migration path, appropriate foreign keys, transaction safety, backup compatibility, and security classification where appropriate.
