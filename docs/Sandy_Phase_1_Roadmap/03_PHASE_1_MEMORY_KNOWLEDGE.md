# Sandy — Phase 1 Memory & Knowledge Specification

## Objective

Make Sandy remember the right things, retrieve the right things, and turn repeated experience into structured personal understanding.

## Memory hierarchy

### Working memory
Only what Sandy needs during the current interaction.

Examples:

- current question
- active tool call
- current reasoning state
- current task

### Session memory
What matters within the current conversation/session.

Examples:

- decisions made during the session
- files discussed
- current plan
- unresolved questions

### Long-term memory

Persistent information that remains useful across sessions.

Examples:

- preferences
- important people
- projects
- recurring patterns
- major decisions
- important personal facts
- learned corrections

## Memory admission

Do not save everything.

A memory candidate should be evaluated for:

- future usefulness
- uniqueness
- stability
- importance
- user intent
- confidence
- sensitivity

Conceptual rule:

`candidate → classify → score → store / discard / ask`

## Memory provenance

Every durable memory should have a provenance record.

Examples:

- user explicitly said it
- extracted from conversation
- imported from connected source
- inferred by Sandy
- confirmed by user
- observed from tool result

Never present an inference as if the user explicitly stated it.

## Retrieval

Retrieval should combine:

1. semantic similarity
2. lexical match
3. entity match
4. recency
5. importance
6. current context
7. project/task relevance
8. confidence
9. relationship relevance

Conceptual score:

`relevance = semantic + lexical + entity + context + recency + importance + confidence`

The exact weights should be learned/tuned later.

## Memory conflict handling

When new information conflicts with old information:

1. detect possible conflict
2. compare timestamps
3. compare source reliability
4. check whether the fact changed over time
5. ask the user when ambiguity matters
6. supersede old memory when appropriate
7. preserve history

Example:

Old:
`User prefers X.`

New:
`User now prefers Y.`

Do not simply erase X. Mark X as historical/superseded and store Y as current.

## Knowledge construction

Knowledge is not merely a list of memories.

Example:

Memory 1:
`User said Project A is important.`

Memory 2:
`Project A has a deadline next month.`

Memory 3:
`User allocated time to Project A.`

Knowledge can infer:

`Project A is a high-priority active project.`

Inference should preserve its supporting memories and confidence.

## Knowledge update

Use:

`Memory → candidate fact → entity/relationship update → confidence → provenance`

When evidence changes:

`new evidence → compare → update/supersede → preserve history`

## User controls

Phase 1 should support:

- "Remember this."
- "Don't remember this."
- "What do you remember about X?"
- "Why do you think X?"
- "Forget this fact."
- "That's wrong."
- "Update that."
- "This is important."
- "This is temporary."

## Memory safety

Avoid storing secrets or highly sensitive information unless explicitly required and appropriately protected.

## Memory quality tests

Test:

- exact recall
- paraphrased recall
- multi-session recall
- conflicting facts
- outdated facts
- low-confidence inference
- irrelevant memory suppression
- project-specific retrieval
- person-specific retrieval
- correction propagation
- deletion/deactivation behavior
