# Sandy — Phase 1 Build Package

This folder is the executable planning package for building **Phase 1 of Sandy**.

## Read first

1. `00_PHASE_1_OVERVIEW.md`
2. `01_PHASE_1_BUILD_ORDER.md`
3. `09_PHASE_1_FIRST_MILESTONE.md`
4. `07_PHASE_1_ACCEPTANCE_TESTS.md`

Then use the remaining documents as implementation references.

## Phase 1 dependency graph

```text
                 ┌─────────────────────┐
                 │ Workspace / Baseline │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Sandy Kernel/Runtime│
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Persistent Identity │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │      Memory         │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Personal Knowledge  │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Context / World     │
                 │ Model               │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Reasoning           │
                 └──────────┬──────────┘
                            ↓
              ┌─────────────┴─────────────┐
              ↓                           ↓
       Goals / Values              Basic Planning
              └─────────────┬─────────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Agency / Capability │
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Action / Verification│
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Experience / Outcome│
                 └──────────┬──────────┘
                            ↓
                 ┌─────────────────────┐
                 │ Learning / Updates  │
                 └──────────┬──────────┘
                            ↓
                    Memory / Knowledge
```

## Phase 1 vertical slice

The first complete slice should be:

```text
Talk to Sandy
   ↓
Sandy understands request
   ↓
Sandy retrieves relevant memory
   ↓
Sandy uses personal knowledge
   ↓
Sandy answers
   ↓
Sandy stores important experience
   ↓
Restart
   ↓
Sandy continues
```

Then add:

```text
Request
   ↓
Reason
   ↓
Choose capability
   ↓
Prepare action
   ↓
Approval
   ↓
Execute
   ↓
Verify
   ↓
Learn
```

## Files

| File | Purpose |
|---|---|
| `00_PHASE_1_OVERVIEW.md` | Scope, outcomes, exit criteria |
| `01_PHASE_1_BUILD_ORDER.md` | Exact build sequence |
| `02_PHASE_1_DATA_MODEL.md` | Logical data model |
| `03_PHASE_1_MEMORY_KNOWLEDGE.md` | Memory and knowledge behavior |
| `04_PHASE_1_CONTEXT_REASONING.md` | Context and reasoning behavior |
| `05_PHASE_1_AGENCY_TOOLS.md` | Tools, permissions, action lifecycle |
| `06_PHASE_1_PROJECT_STRUCTURE.md` | Suggested code organization |
| `07_PHASE_1_ACCEPTANCE_TESTS.md` | Definition of done |
| `08_PHASE_1_DEVELOPMENT_CHECKLIST.md` | Build checklist |
| `09_PHASE_1_FIRST_MILESTONE.md` | First proof-of-Sandy milestone |
| `10_PHASE_1_TECHNICAL_DECISIONS.md` | Decisions/principles |
| `11_PHASE_1_DAILY_OPERATING_PLAN.md` | How to execute the build |
| `12_PHASE_1_HANDOFF.md` | Phase 2 readiness |

## Core rule

**Build the spine before the muscles.**

The Phase 1 target is not "a chatbot with lots of tools."

It is:

> **A persistent Sandy that remembers, understands context, maintains continuity, learns from experience, and can safely begin to act.**
