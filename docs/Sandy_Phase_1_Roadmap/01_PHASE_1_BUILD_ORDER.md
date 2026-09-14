# Sandy — Phase 1 Build Order

## Build sequence

Follow this sequence. Do not build features in random order.

### Stage 0 — Workspace and engineering baseline
1. Create the repository.
2. Create environment/config management.
3. Create local development/run commands.
4. Create structured logging.
5. Create configuration validation.
6. Create test structure.
7. Create database migration/versioning process.
8. Create backup/export location.
9. Write the Phase 1 acceptance checklist.

**Deliverable:** Sandy can start, stop, log, test, and persist basic state.

### Stage 1 — Sandy Kernel / Runtime

Build the runtime that owns the Sandy loop.

Core responsibilities:

- process lifecycle
- request/session lifecycle
- event dispatch
- state loading/saving
- component registration
- model adapter interface
- tool/capability adapter interface
- error handling
- observability
- configuration
- graceful shutdown/restart

Basic loop:

`input → load state → construct context → reason → optional action → record outcome → persist → response`

**Exit test:** restart Sandy 20 times and verify identity and durable state remain intact.

### Stage 2 — Identity System

Create one canonical identity object.

Identity should include:

- Sandy identifier
- display name
- identity version
- personality profile
- communication preferences
- relationship state
- capability registry reference
- current goals reference
- lifecycle metadata
- evolution/change history

Important rule:

**Identity must not live inside the model prompt alone.**

The model receives identity context; the persistent identity record remains outside the model.

**Exit test:** change model/provider/interface and verify Sandy still presents as the same persistent entity.

### Stage 3 — Memory System

Build memory before advanced intelligence.

Implement:

- working/session memory
- episodic memory
- semantic memory
- preference memory
- project memory
- relationship memory
- decision memory
- action/outcome memory
- correction memory
- memory importance
- memory confidence
- memory provenance
- memory timestamps
- retrieval
- memory update/supersession
- archive/deactivation

A memory record should answer:

- What is known?
- When was it learned?
- Where did it come from?
- How confident is Sandy?
- How important is it?
- Is it current?
- What does it relate to?

**Exit test:** teach Sandy 30 facts over several sessions; later retrieve the relevant facts naturally.

### Stage 4 — Personal Knowledge System

Memory is raw experience. Knowledge is structured understanding.

Create initial entities:

- Person
- Project
- Task
- Goal
- Preference
- Place
- Organization
- Event
- Decision
- Resource
- Concept

Create relationships between entities.

Example:

`User → owns → Project`

`Project → contains → Task`

`User → prefers → Preference`

`Decision → affected → Project`

Knowledge should be derived from memory and updated when evidence changes.

**Exit test:** ask questions that require connecting multiple stored facts.

### Stage 5 — Context & World Model

Build a context assembler.

Initial context sources:

- current time
- current session
- recent conversation
- active project
- current task
- calendar if connected
- selected local environment signals
- recent actions
- relevant memories
- relevant knowledge entities
- active goals
- user-provided current state

Context should be ranked rather than dumped into the model.

Output:

`CurrentSituation`

with:

- what is happening
- what matters
- what is active
- relevant people
- relevant projects
- constraints
- recent changes
- uncertainty
- relevant history

**Exit test:** give Sandy a multi-step ongoing task and verify it understands where the work currently stands after restart.

### Stage 6 — Basic Reasoning

Add a reasoning orchestrator.

Reasoning pipeline:

1. Understand request.
2. Identify intent.
3. Gather context.
4. Retrieve relevant memory.
5. Retrieve relevant knowledge.
6. Identify goals/values.
7. Generate answer/plan/options.
8. Check uncertainty.
9. Decide whether action is required.
10. Produce response.

Do not build a giant autonomous reasoning system yet.

**Exit test:** Sandy can answer a request using current context + persistent memory + personal knowledge.

### Stage 7 — Goals / Values / Motivation Foundation

Represent:

- active goals
- goal status
- priorities
- constraints
- basic values/principles
- user preferences
- commitments
- deadlines
- reasons/intent when known

Keep the model explicit.

Example:

`Goal → why → priority → deadline → constraints → status → related projects/tasks`

**Exit test:** Sandy can explain which active goal a task supports and notice basic conflicts.

### Stage 8 — Controlled Agency / Action Layer

Build an action registry.

Each action defines:

- name
- purpose
- inputs
- outputs
- permissions
- risk level
- reversibility
- approval requirement
- timeout
- retry behavior
- audit logging

Start with safe actions:

- read file
- write file
- search configured sources
- create note
- update Sandy memory
- send a prepared message only after approval

Use:

`Observe → Suggest → Prepare → Ask → Execute → Verify`

**Exit test:** Sandy can prepare an external action, ask for approval, execute it, verify the result, and log the complete lifecycle.

### Stage 9 — Learning Loop

Implement explicit learning first.

Sources:

- user correction
- user confirmation
- failed action
- successful action
- changed preference
- new information
- repeated behavior

Flow:

`Experience → Evaluate → Learn → Update Memory/Knowledge → Test/Confirm → Adapt`

Do not silently rewrite core identity from a single event.

**Exit test:** correct Sandy three times and verify the correction becomes useful later without corrupting unrelated knowledge.

### Stage 10 — Personality / Relationship Foundation

Create a persistent personality profile containing:

- tone
- communication style
- default initiative
- preferred response shape
- user-specific interaction preferences
- relationship principles
- boundaries
- conversational continuity

Personality should be expressed through state + prompts + behavior, not hardcoded as a single static prompt.

**Exit test:** Sandy remains recognizably the same across sessions and model changes.

### Stage 11 — Interface / Presence Foundation

Start text-first.

Required:

- chat interface
- streaming response
- session history
- current-state indicator
- action/approval UI
- memory indicator where useful
- tool/action result display
- error state

Optional in Phase 1:

- microphone input
- voice output
- screenshot context

Do not let UI become the source of truth.

### Stage 12 — Security / Trust Foundation

Implement:

- local secrets/config handling
- permission boundaries
- action approval policies
- audit logs
- sensitive-data classification
- tool allowlist
- backup protection
- session authentication if needed

Security is a cross-cutting system, not a final add-on.

### Stage 13 — Persistence / Backup / Recovery

Implement:

- durable database
- migrations
- backups
- export
- restore
- integrity checks
- crash recovery
- restart recovery

**Exit test:** destroy the runtime environment, restore from backup, and verify identity + memory + knowledge + project continuity.

### Stage 14 — Phase 1 integration

Run the complete loop:

`User → Interface → Kernel → Context → Memory/Knowledge → Reasoning → Goal/Value Check → Agency → Tool → Outcome → Learning → Memory/Knowledge → Response`

Then run the acceptance suite in `07_PHASE_1_ACCEPTANCE_TESTS.md`.

## Rule for development

Whenever possible, every stage must end with a working vertical slice.

Do not spend weeks creating empty abstractions. Build a thin working version, use it, observe failures, then deepen it.
