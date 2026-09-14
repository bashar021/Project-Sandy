# Sandy — How to Execute Phase 1 as a Solo Builder

## Daily pattern

### Step 1 — Read the current milestone
Know exactly what capability you are building.

### Step 2 — Define one user-visible behavior

Example:

> "After restart, Sandy can answer what project we were working on."

### Step 3 — Trace the complete path

```text
User
 ↓
Interface
 ↓
Kernel
 ↓
Context
 ↓
Memory/Knowledge
 ↓
Reasoning
 ↓
Response
 ↓
Persistence
```

### Step 4 — Implement the smallest working version

Do not build a generalized platform first.

### Step 5 — Test immediately

Test:

- normal case
- missing data
- wrong data
- restart
- failure

### Step 6 — Use Sandy manually

Have real conversations with it.

Look for:

- bad memory
- wrong retrieval
- stale context
- unnecessary actions
- poor uncertainty handling
- personality drift

### Step 7 — Record failure as a task

Every failure becomes one of:

- bug
- missing capability
- architecture gap
- data-model gap
- UX issue
- policy issue

### Step 8 — Improve

Fix the highest-impact issue first.

### Step 9 — Update documentation

The docs must describe the behavior that actually exists.

### Step 10 — Commit

Keep working checkpoints.

## Weekly review

At the end of each week ask:

1. What can Sandy do now that it could not do last week?
2. What does Sandy remember?
3. Does memory improve answers?
4. Does context improve decisions?
5. Can Sandy recover from restart?
6. What failures happened repeatedly?
7. What should be simplified?
8. What should be deferred?

## The key metric

Do not measure Phase 1 mainly by lines of code.

Measure:

> **How much useful continuity does Sandy retain and successfully use?**

## The first real demonstration

You should eventually be able to sit down after several days and say:

> "Sandy, where were we?"

And Sandy should be able to reconstruct:

- active project
- current task
- recent decisions
- important context
- unresolved items
- relevant memories
- next useful step

That is the Phase 1 experience target.
