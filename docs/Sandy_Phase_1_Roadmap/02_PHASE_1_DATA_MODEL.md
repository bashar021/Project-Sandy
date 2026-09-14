# Sandy — Phase 1 Data Model

## Principle

The data model is the long-term continuity layer of Sandy.

The exact database technology can change. The logical entities should remain stable.

## Core entities

### 1. SandyIdentity

Fields:

- id
- name
- version
- personality_profile
- communication_profile
- relationship_profile
- created_at
- updated_at
- active_state

### 2. UserProfile

Fields:

- id
- display_name
- preferences
- communication_preferences
- timezone
- locale
- important_context
- created_at
- updated_at

Do not treat every conversation detail as a profile fact.

### 3. Session

Fields:

- id
- started_at
- ended_at
- interface
- summary
- active_project_id
- active_task_id

### 4. ConversationTurn

Fields:

- id
- session_id
- role
- content
- timestamp
- tool_calls
- referenced_memory_ids
- referenced_knowledge_ids

### 5. Memory

Fields:

- id
- type
- content
- summary
- source
- source_reference
- confidence
- importance
- status
- valid_from
- valid_until
- created_at
- updated_at
- last_retrieved_at
- related_entity_ids
- supersedes_memory_id

Memory types:

- episodic
- semantic
- preference
- project
- relationship
- decision
- action
- correction
- observation

### 6. KnowledgeEntity

Fields:

- id
- entity_type
- name
- description
- attributes
- confidence
- source_memory_ids
- created_at
- updated_at
- status

### 7. KnowledgeRelationship

Fields:

- id
- subject_entity_id
- predicate
- object_entity_id
- confidence
- source_memory_ids
- valid_from
- valid_until

### 8. Goal

Fields:

- id
- title
- description
- priority
- status
- reason
- constraints
- deadline
- parent_goal_id
- related_project_ids
- created_at
- updated_at

### 9. Project

Fields:

- id
- name
- description
- status
- owner
- goal_ids
- task_ids
- context
- created_at
- updated_at

### 10. Task

Fields:

- id
- title
- description
- status
- priority
- project_id
- goal_ids
- dependencies
- deadline
- created_at
- updated_at

### 11. Decision

Fields:

- id
- question
- options
- chosen_option
- rationale
- context
- confidence
- expected_outcome
- actual_outcome
- created_at
- reviewed_at

### 12. Action

Fields:

- id
- capability
- request
- inputs
- approval_status
- execution_status
- risk_level
- started_at
- completed_at
- result
- error
- actor

### 13. Experience

Represents a meaningful event in Sandy's learning loop.

Fields:

- id
- type
- context
- action_id
- outcome
- evaluation
- learning
- created_at

### 14. Capability

Fields:

- id
- name
- description
- category
- input_schema
- output_schema
- risk_level
- permission_policy
- enabled
- version

### 15. ContextSnapshot

Fields:

- id
- timestamp
- situation_summary
- active_project
- active_task
- relevant_people
- relevant_goals
- constraints
- recent_events
- uncertainty
- source_ids

### 16. AuditEvent

Fields:

- id
- timestamp
- event_type
- actor
- component
- action_id
- data_reference
- result
- severity

## Relationships

```text
SandyIdentity
    │
    ├── UserProfile
    ├── Personality
    ├── Goals
    ├── Memory
    ├── Knowledge
    ├── Projects
    ├── Sessions
    ├── Capabilities
    └── Action History

Session
    └── ConversationTurn

Memory
    └── supports → KnowledgeEntity / Relationship

Goal
    └── supports → Project
                    └── contains → Task

Task
    └── produces → Action
                       └── produces → Experience
                                         └── produces → Learning
                                                        └── updates → Memory / Knowledge
```

## Critical modeling rules

1. Never make the chat transcript the only memory.
2. Never make embeddings the only memory representation.
3. Never store durable knowledge only inside prompts.
4. Preserve provenance.
5. Preserve timestamps.
6. Preserve confidence.
7. Allow old knowledge to be superseded rather than silently overwritten.
8. Separate observations from conclusions.
9. Separate user statements from Sandy's inference.
10. Make important actions auditable.

## Minimal first implementation

Do not implement every field immediately.

Start with:

- identity
- user profile
- session
- conversation turn
- memory
- knowledge entity
- knowledge relationship
- goal
- project
- task
- capability
- action
- experience
- audit event

Add richer fields as real use exposes the need.
