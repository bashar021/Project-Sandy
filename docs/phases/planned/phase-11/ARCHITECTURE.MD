# Phase 11 Technical Architecture — Multi-Agent and Self-Improvement

## System flow

```text
objective → capability planner → specialist team plan
 → isolated specialist execution → shared evidence
 → critic/verifier → synthesizer → user result
 → telemetry → evaluation → improvement proposal
 → sandbox test → approval → versioned rollout/rollback
```

## Components

`CapabilityRegistry`, `TeamPlanner`, `SpecialistRuntime`, `SharedEvidenceBus`,
`CriticService`, `SynthesisService`, `ResourceManager`, `CostManager`,
`EvaluationService`, `ExperimentService`, `ImprovementRegistry`, and
`RollbackController`.

## Required contracts

`CapabilityDescriptor` includes version, owner, dependencies, inputs/outputs,
quality, cost, latency, permissions, risk, and rollback.

`TeamPlan` includes roles, tasks, shared evidence scope, dependencies,
deadlines, resource budget, reviewer, and stop conditions.

`EvaluationRecord` includes task, expected outcome, actual outcome, metrics,
provider, errors, confidence, human rating, and comparison baseline.

`ImprovementProposal` includes problem, hypothesis, change, affected behavior,
test suite, risk, rollback version, approval, and rollout status.

## Non-negotiable controls

Specialists have least privilege and scoped context. They cannot alter core
identity, permissions, approvals, memory authority, or safety rules. Shared
memory is evidence with provenance, not unrestricted state. Improvements are
proposals until tested and approved.
