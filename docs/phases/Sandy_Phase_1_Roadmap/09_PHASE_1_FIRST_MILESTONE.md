# Sandy — First Working Milestone

## Milestone: "Sandy remembers me"

Build this before trying to make Sandy powerful.

## What it must do

A user can:

1. Start Sandy.
2. Introduce themselves.
3. Tell Sandy about a project.
4. Tell Sandy preferences.
5. Ask questions.
6. End the session.
7. Restart Sandy later.
8. Ask what was discussed.
9. Ask about the project.
10. Correct a remembered fact.
11. Ask a related question days later.

Sandy should:

- maintain identity
- remember important information
- retrieve relevant memory
- represent the project
- understand the current task
- acknowledge corrections
- preserve continuity

## Example walkthrough

### Session 1

User:
> Sandy, I'm starting Project X. It is important to me and I want to finish the first version this month.

Sandy records:

- Project X
- active project
- importance
- goal
- approximate deadline
- source = explicit user statement

User:
> When you give me technical plans, keep them structured and detailed.

Sandy records a communication preference.

### Session 2

User:
> What am I working on?

Sandy should retrieve Project X and summarize the relevant current state.

### Session 3

User:
> Actually, the deadline moved to next month.

Sandy should:

- preserve the old deadline as historical
- make the new deadline current
- update project/goal state

### Session 4

User:
> What changed with Project X?

Sandy should explain the timeline change from stored history.

## Why this milestone matters

If Sandy cannot do this reliably, advanced agents, voice, automation, finance, research, and proactive intelligence will only produce a more powerful system without durable personal continuity.

This milestone is the first proof that the project is actually building Sandy rather than merely building a chatbot.
