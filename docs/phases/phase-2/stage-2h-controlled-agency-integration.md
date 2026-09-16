# Phase 2 — Stage 2H

# Controlled Agency Integration

## Purpose

Connect intelligence to Agency **only** through existing Agency + Security.

```text
ActionCandidate
        ↓
IntelligenceOrchestrator.propose_controlled_action(requested_by=trusted)
        ↓
Agency.create_intent + create_action
        ↓
[approval if required]
        ↓
IntelligenceOrchestrator.execute_controlled_action
        ↓
Agency.execute_action  (Security gated)
        ↓
Outcome
        ↓
Learning.record_action_outcome_experience (non-blocking)
```

## Critical rules

- `process()` / conversation turns **never** auto-execute actions.
- Model text is data, not an execution order.
- `requested_by` must come from trusted context — never from model output.
- Approval cannot be inferred from model confidence or conversation text.
- Unauthorized / unapproved actions fail via Agency/Security.

## Types

`ActionCandidate` — proposal only; not an authorization.

## Deferred

Autonomous agents, tool loops from natural language, background action, self-approval.
