# Phase 7 — Reasoning, Decision & Planning Roadmap

**Status:** Planned — implementation not started

**Technical design authority:** `TECH_DESIGN.MD`  
**Implementation handoff:** every recommendation and plan must carry evidence,
assumptions, uncertainty, and a Phase 6 handoff boundary.

## Stage 1 — Decision and evidence contracts

Implement DecisionContext, evidence bundles, constraints, assumptions,
unknowns, objectives, stakeholders, success criteria, and traceable citations.
Test missing evidence, conflicting evidence, stale context, privacy scope, and
fact/inference separation.

## Stage 2 — Options and trade-offs

Implement option generation, comparison, costs, benefits, risks, opportunity
cost, reversibility, constraints, goal alignment, and constructive disagreement.
Test option omissions, biased ranking, unsupported claims, tie/conflict, and
user preference changes.

## Stage 3 — Goals and decision memory

Connect explicit goals, values, preferences, prior decisions, and outcomes.
Require confirmation before storing a new durable decision or value. Preserve
decision history, rationale, supersession, and outcome feedback.

## Stage 4 — Planning engine

Implement goal decomposition, milestones, dependencies, parallel work,
critical path, capacity, resources, schedules, buffers, priorities, and
adaptive replanning. Plans are proposals until accepted by the user.

## Stage 5 — Prediction and early warning

Implement completion, delay, workload, bottleneck, risk, attention, event, and
trajectory predictions. Preserve horizon, evidence, assumptions, confidence,
range, and calibration. Never present a forecast as a fact.

## Stage 6 — Scenarios and future simulation

Implement best/likely/worst cases, alternatives, counterfactuals, sensitivity,
cascade effects, trigger detection, and scenario comparison. Make assumptions
editable and show which assumptions change the result.

## Stage 7 — Uncertainty and clarification

Implement confidence calibration, ambiguity detection, value of information,
clarification thresholds, research stopping rules, and action-under-uncertainty
policies. High-impact uncertainty must escalate to the user.

## Stage 8 — Meaning and context intelligence

Connect immediate decisions to personal history, projects, relationships,
goals, values, and broader implications. Explain “why this matters,” “what
changed,” and “what does this mean for me” without inventing significance.

## Stage 9 — Phase 6 handoff

Convert an accepted plan step into an exact Phase 6 ActionRequest. Preserve
parameters, dependencies, approval requirements, verification, and rollback.
Phase 7 must not execute actions itself.

## Stage 10 — Outcome learning and closure

Compare predicted versus actual outcomes, record calibration, correct plans,
and produce closure evidence. Run full Phase 1–6 regression, decision,
planning, prediction, scenario, uncertainty, privacy, and manual tests.

## Exit condition

Sandy can make evidence-grounded recommendations and adaptable plans, explain
trade-offs and uncertainty, learn from outcomes, and hand approved steps to
Phase 6 without executing or overstating certainty.
