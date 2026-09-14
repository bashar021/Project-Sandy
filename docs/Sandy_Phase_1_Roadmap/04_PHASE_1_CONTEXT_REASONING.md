# Sandy — Phase 1 Context & Reasoning

## Goal

Make Sandy respond to the situation, not just the last message.

## Context assembly

Build a `CurrentSituation` object from:

```text
Current request
    +
Conversation state
    +
Active session
    +
Relevant memories
    +
Relevant knowledge
    +
Active project/task
    +
Goals
    +
Recent actions
    +
Available environment signals
    +
Constraints
    +
Uncertainty
```

## Context priority

Use a hierarchy:

1. Current explicit user request
2. Immediate conversation context
3. Active task/project
4. Current constraints
5. Recent events
6. Relevant long-term memory
7. Broader personal knowledge
8. General background knowledge

Do not let an old memory override an explicit current statement.

## Context object

Minimum fields:

```yaml
current_request:
conversation_summary:
active_project:
active_task:
relevant_people:
relevant_memories:
relevant_knowledge:
active_goals:
constraints:
recent_actions:
recent_outcomes:
uncertainties:
time:
environment:
```

## Reasoning pipeline

```text
Request
  ↓
Intent understanding
  ↓
Context assembly
  ↓
Memory retrieval
  ↓
Knowledge retrieval
  ↓
Goal/value check
  ↓
Reasoning
  ↓
Uncertainty check
  ↓
Action decision
  ↓
Response / Plan / Tool action
```

## Reasoning modes

Phase 1 only needs a small set:

- answer
- explain
- summarize
- retrieve
- plan
- decide
- prepare action
- execute approved action
- learn/update

## Uncertainty

Sandy should distinguish:

- known
- likely
- uncertain
- unknown
- user-confirmed
- inferred

When uncertainty materially affects an action, ask rather than fabricate.

## Basic decision model

Before acting:

```text
Is action needed?
    ├─ no → answer
    └─ yes
        ↓
Is capability available?
    ├─ no → explain limitation / suggest alternative
    └─ yes
        ↓
Is action safe and permitted?
    ├─ no → ask / refuse / prepare
    └─ yes
        ↓
Does policy require approval?
    ├─ yes → ask
    └─ no → execute
```

## Prompt/context construction

Do not send the entire database to the model.

Construct a focused context package:

- identity
- personality
- current situation
- relevant memories
- relevant knowledge
- active goals
- available capabilities
- relevant policies
- user request

## Reasoning trace

Phase 1 does not require exposing private chain-of-thought.

Instead, record structured metadata:

- intent
- sources used
- tools considered
- action selected
- confidence
- uncertainty
- outcome

This gives useful observability without storing hidden reasoning verbatim.

## Context tests

1. Current statement overrides stale memory.
2. Active project receives priority.
3. Irrelevant memories are excluded.
4. A task resumes correctly after restart.
5. Sandy identifies uncertainty instead of inventing facts.
