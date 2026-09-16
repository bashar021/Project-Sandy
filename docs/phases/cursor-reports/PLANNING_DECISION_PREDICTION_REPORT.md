# Sandy Phase 1 — Planning / Decision / Prediction Report

## Executive Summary

| Item | Result |
|---|---|
| Layer | **Planning / Decision / Prediction — Minimal** |
| Baseline before changes | 128 passed |
| Final test count | 138 |
| Passed | 138 |
| Failed | 0 |
| Kernel launch | PASS |
| Two-process restart | PASS |
| Assessment | **COMPLETE** for Phase 1 minimal scope |

This layer is a persistent, inspectable foundation for plans, bounded decisions, and predictions. It does **not** execute actions, schedule work, invent goals/values/motivations, or run autonomous planning loops.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 138 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

---

## Scope

Implemented:

- Plan / PlanStep models with statuses, priority, constraints, assumptions
- Explicit step dependencies with cycle/self/duplicate validation
- Ready-step calculation and plan progress
- Decision / DecisionOption / DecisionFactor models
- Deterministic weighted factor evaluation (`score = Σ(weight × option_value)`)
- Decision selection records choice only (no execution)
- Prediction model with confidence, horizon, assumptions, resolution/actual outcome
- PlanningService orchestration + explain APIs
- ContextSnapshot additive planning slice
- Goals / Reasoning integration without duplicating Reasoning
- Kernel wiring + SQLite persistence + restart tests

---

## Architecture

```text
Goals + Context + Constraints
            ↓
       Reasoning (existing)
            ↓
 Planning / Decision / Prediction  (this layer)
            ↓
 Agency (future — not implemented)
```

Kernel exposes:

- `kernel.planning` (`PlanningService`)
- `kernel.plan_store`
- `kernel.decision_store`
- `kernel.prediction_store`

Planning consumes Goals IDs and optional Reasoning record IDs. It does not replace ReasoningEngine.

---

## Data Models

### Plan

`plan_id`, `name`, `description`, `goal_ids`, `status` (`draft|active|paused|blocked|completed|cancelled|archived`), `priority` (0–100), `source`, `constraints`, `assumptions`, timestamps.

### PlanStep

`step_id`, `plan_id`, `name`, `description`, `status` (`pending|ready|in_progress|blocked|completed|cancelled`), `sequence`, `priority`, related IDs, constraints/assumptions, timestamps.

### Decision

`decision_id`, `question`, `status` (`open|decided|deferred|cancelled`), `goal_ids`, `selected_option_id`, `reasoning_record_id`, constraints/assumptions, `confidence`, `rationale`, `conflicted`, timestamps.

### DecisionOption / DecisionFactor

Options hold advantages/disadvantages/risks. Factors store explicit `factor_name`, `weight`, `option_value`, `reason`.

### Prediction

`prediction_id`, subject/description/type/expected_outcome, `confidence` (0–1 heuristic), `horizon`, assumptions, links to plan/step/decision/reasoning, status, actual_outcome on resolve.

---

## Persistence

SQLite tables in existing `sandy.db`:

- `plans`
- `plan_steps`
- `plan_step_dependencies`
- `decisions`
- `decision_options`
- `decision_factors`
- `predictions`

Indexes on plan/decision/prediction status and plan/step foreign keys. Initialization is idempotent (`CREATE TABLE IF NOT EXISTS`).

---

## Planning

- Dependencies: `depends_on` only; same-plan; no self/duplicate/cycles
- Ordering: explicit `sequence`
- Ready steps: pending/ready with all dependencies completed and no explicit block/`requires_information`
- Progress: `completed_steps / total_steps`
- Blockers: inspectable via `evaluate_plan`
- Constraints/assumptions: stored as explicit string lists; not treated as facts

---

## Decision

- Options + weighted factors
- Evaluation returns scores, ranking, `uncertain` when tied/unsupported
- Conflicted decisions cannot select
- `select_option` persists selection + rationale + optional `reasoning_record_id`
- Confidence is Phase 1 heuristic, not calibrated probability
- No action execution

---

## Prediction

- Types: `outcome|completion|risk|dependency|decision|plan`
- Horizons: `immediate|short_term|medium_term|long_term|specific_date`
- Assumptions retained explicitly
- `resolve_prediction(status, actual_outcome)` records later observation only (no learning)

---

## Context Integration

Additive `ContextSnapshot` fields:

- `active_plans`
- `active_plan_steps`
- `open_decisions`
- `active_predictions`
- `planning_blockers`

Deterministic relevance: active plans linked to relevant goal IDs, ready steps, open decisions, active predictions. Limits via config.

---

## Safety Boundaries

This layer does **not**:

- execute tools/actions
- schedule jobs
- invent goals/values/motivations/people/projects
- store hidden chain-of-thought
- auto-replan/execute loops
- claim predictions as facts

---

## Testing

| Metric | Value |
|---|---|
| Baseline | 128 |
| Final | 138 |
| Passed | 138 |
| Failed | 0 |
| Restart test | PASS (`test_planning_survives_process_restart`) |
| Kernel launch | PASS |
| Regression | PASS |

New coverage includes plans/dependencies/ready/progress, decisions/factors/selection/conflicts, predictions/resolution, context slice, no-execution/no-invention, and restart.

---

## Known Limitations

Deferred by design:

- autonomous execution / agency
- schedulers / reminders / calendar
- advanced probabilistic forecasting
- learning from prediction outcomes
- semantic planning retrieval / embeddings
- multi-agent planning
- tool execution
- autonomous replanning / optimization
- workflow engines

---

## Definition of Done

- [x] Plan/step/decision/prediction models + persistence
- [x] Dependencies validated; cycles rejected
- [x] Ready steps + progress + blockers
- [x] Constraints/assumptions supported
- [x] Decision factors/evaluation/confidence/rationale
- [x] Goals/values/context/reasoning integration
- [x] Prediction horizons/assumptions/resolution
- [x] Explain APIs
- [x] Kernel integration
- [x] Restart + full suite green
- [x] No autonomous actions / no CoT / no invented goals-values-motivations
- [x] Report complete

---

## Files Added / Modified

### Added

- `src/sandy/planning.py`
- `tests/test_planning_plans.py`
- `tests/test_planning_decisions.py`
- `tests/test_planning_predictions.py`
- `tests/test_planning_integration.py`
- `docs/PLANNING_DECISION_PREDICTION_REPORT.md`

### Modified

- `src/sandy/context.py` — additive planning snapshot fields
- `src/sandy/kernel.py` — wire PlanningService/stores
- `src/sandy/config.py` — context slice limits
- `tests/conftest.py` — planning fixtures
- `tests/test_regression.py` — planning coexistence

---

## Final Assessment

```text
Planning / Decision / Prediction — Minimal — COMPLETE
```
