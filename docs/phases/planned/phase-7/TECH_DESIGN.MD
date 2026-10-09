# Phase 7 Technical Design — Reasoning, Decision & Planning

## Implementation objective

Build structured decision and planning services that transform evidence,
goals, constraints, and uncertainty into explainable options and plans. Plans
remain proposals and hand exact approved steps to Phase 6.

## Components

```text
EvidenceAssembler → DecisionContextBuilder → OptionGenerator
 → TradeoffAnalyzer → PlanBuilder → PredictionService
 → ScenarioService → UncertaintyService → Phase6PlanBridge
```

## Required data model

`DecisionContext`: objective, goals, stakeholders, constraints, horizon,
reversibility, evidence IDs, unknowns, and success criteria.

`DecisionOption`: assumptions, benefits, costs, risks, dependencies,
confidence, affected goals, and comparison criteria.

`Plan`: steps, dependencies, milestones, resources, schedule, risks,
verification, owner, acceptance, and adaptation rules.

`Prediction`: target, horizon, baseline, range, assumptions, evidence,
confidence, calibration, and review date.

`Scenario`: state, changed assumptions, projected outcomes, sensitivity,
triggers, and limitations.

## Implementation order

Evidence/assumption contracts; option comparison; goal/value linkage; plan
graph; prediction calibration; scenario simulation; clarification/value of
information; meaning explanations; Phase 6 handoff; outcome learning.

## Agent constraints

Do not fabricate missing evidence, silently change goals, present forecasts as
facts, or execute a plan. Every recommendation must identify assumptions,
uncertainty, and supporting evidence.

## Required tests

Missing/conflicting/stale evidence, option bias, goal conflicts, plan cycles,
capacity overflow, prediction calibration, scenario sensitivity, clarification
thresholds, high-impact decision escalation, exact Phase 6 handoff, and
forecast-versus-outcome correction.

## Definition of done

Options, plans, predictions, scenarios, and explanations are structured,
traceable, revisable, and safe; outcome learning is recorded; Phase 1–6
regression passes.
