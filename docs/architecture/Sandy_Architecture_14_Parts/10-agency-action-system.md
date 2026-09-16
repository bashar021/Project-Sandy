# Sandy Architecture Part 10 — Agency / Action System

## Purpose

The Agency System is the layer that converts decisions and plans into real-world actions.

It is where Sandy crosses from thinking into doing.

## Action lifecycle

```text
Intent
 ↓
Plan
 ↓
Action Selection
 ↓
Permission / Approval
 ↓
Execution
 ↓
Observation
 ↓
Verification
 ↓
Recovery / Retry if needed
 ↓
Outcome
 ↓
Learning
```

## Action categories

- information retrieval
- file operations
- application operations
- communication
- scheduling
- administration
- research
- project work
- financial operations
- business operations
- device actions
- physical-world actions

## Autonomy levels

```text
Observe
  ↓
Suggest
  ↓
Prepare
  ↓
Ask
  ↓
Execute
  ↓
Manage
```

## Approval system

Actions should be classified by:

- risk
- sensitivity
- reversibility
- financial impact
- communication impact
- user preference
- autonomy policy
- context

## Verification

Sandy should verify whether the intended outcome actually occurred.

Examples:

- Was the email sent?
- Was the file created?
- Was the appointment scheduled?
- Did the workflow complete?
- Did the system report an error?

## Recovery

Support:

- retry
- alternative capability
- rollback
- partial completion
- user escalation
- replanning

## Long-running actions

Actions may remain active across time.

Examples:

- monitor a price
- wait for a response
- track a project
- research a topic
- follow up later
- monitor an event

## Design principle

> Action without verification is not reliable agency.

## Key outcome

Sandy should become capable of safely and intelligently handling work rather than merely describing how work should be done.
