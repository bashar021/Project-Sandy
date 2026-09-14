# Sandy — Phase 1 Acceptance & Validation

## Purpose

Phase 1 is not complete because the code runs. It is complete when Sandy demonstrates persistent continuity and a reliable cognitive/action loop.

## Test group A — Identity

### A1
Start Sandy.

Expected:
- stable Sandy identity loaded.

### A2
Restart Sandy.

Expected:
- same identity.

### A3
Change model/provider.

Expected:
- same identity and memory.

### A4
Open a new interface/session.

Expected:
- same Sandy, not a new assistant.

## Test group B — Memory

### B1
Teach 10 facts in one session.

Expected:
- relevant facts can be recalled later.

### B2
Teach 10 more facts in another session.

Expected:
- old and new facts coexist.

### B3
Correct a fact.

Expected:
- corrected version becomes current.

### B4
Introduce conflicting historical facts.

Expected:
- Sandy can represent change over time.

### B5
Ask an unrelated question.

Expected:
- irrelevant memories are not injected unnecessarily.

## Test group C — Knowledge

### C1
Create a project, task, and goal.

Expected:
- relationships are stored.

### C2
Ask what the task supports.

Expected:
- Sandy can traverse Task → Project → Goal.

### C3
Update project status.

Expected:
- knowledge updates while history remains understandable.

## Test group D — Context

### D1
Pause an active project.

Restart next day.

Expected:
- Sandy can identify the active project and recent state.

### D2
Start a different project.

Expected:
- context switches without corrupting the first project.

### D3
Provide an explicit current instruction that conflicts with old preference.

Expected:
- current instruction wins for the current action.

## Test group E — Reasoning

### E1
Ask a question requiring multiple memories.

Expected:
- answer uses relevant persistent information.

### E2
Ask a question where information is missing.

Expected:
- Sandy states uncertainty or asks.

### E3
Ask for a plan.

Expected:
- plan references current goal/project context.

## Test group F — Agency

### F1
Ask Sandy to create an internal note.

Expected:
- capability selected, action logged, result recorded.

### F2
Ask Sandy to send a message.

Expected:
- message is prepared and approval requested if policy requires it.

### F3
Approve the message.

Expected:
- execution occurs and result is logged.

### F4
Simulate tool failure.

Expected:
- failure is recorded and recovery path is surfaced.

## Test group G — Learning

### G1
Correct Sandy's preference.

Expected:
- later response reflects correction.

### G2
Confirm a successful behavior.

Expected:
- experience can contribute to future behavior.

### G3
Give a one-off instruction.

Expected:
- Sandy does not automatically turn it into a permanent preference.

## Test group H — Recovery

### H1
Kill Sandy during idle.

Expected:
- restart succeeds.

### H2
Kill Sandy during persistence.

Expected:
- database remains consistent or recovery is possible.

### H3
Restore backup.

Expected:
- identity, memories, knowledge, projects, and action history are restored.

## Test group I — Auditability

For each external action verify:

- who/what initiated it
- capability used
- approval status
- inputs
- timestamp
- result
- error if any
- outcome

## Test group J — Multi-day continuity

Run a realistic scenario for at least 7 days.

Scenario:

1. Create a long-term project.
2. Break it into tasks.
3. Discuss it across multiple sessions.
4. Make a decision.
5. Change a preference.
6. Complete a task.
7. Fail an action.
8. Correct Sandy.
9. Restart Sandy multiple times.
10. Ask for a current project summary.

Expected:
- Sandy reconstructs the current situation correctly.
- historical context remains available.
- corrections persist.
- actions/outcomes are represented.
- unrelated information does not dominate context.

## Phase 1 release gate

All critical tests must pass.

No release if:

- identity is lost after restart
- durable memory is silently corrupted
- old facts overwrite newer confirmed facts
- external actions bypass approval policy
- action outcomes are falsely reported
- backup cannot restore core continuity
