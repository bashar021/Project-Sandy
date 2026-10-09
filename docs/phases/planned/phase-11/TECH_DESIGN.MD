# Phase 11 Technical Design

This phase uses the architecture in `ARCHITECTURE.MD` as its normative design.
The implementation must consist of isolated, versioned services:

```text
CapabilityRegistry → TeamPlanner → SpecialistRuntime
 → EvidenceBus → Critic/Verifier → Synthesizer
 → EvaluationService → ImprovementRegistry → RollbackController
```

Every specialist receives least-privilege, explicitly scoped input and emits
provenance-bearing output. `TeamPlan` must define roles, dependencies, budget,
deadline, reviewer, and stop conditions. `EvaluationRecord` must compare the
new result with a baseline. `ImprovementProposal` must include a hypothesis,
affected behavior, tests, risk, approval, rollout flag, and rollback version.

Implement fake specialists and sandbox experiments first. Never allow a
specialist or improvement to modify identity, memory authority, permissions,
approval policy, or security controls. Required tests cover leakage, loops,
budget exhaustion, contradictory outputs, provider replacement, failed
experiments, regression, approval, rollout, and rollback.
