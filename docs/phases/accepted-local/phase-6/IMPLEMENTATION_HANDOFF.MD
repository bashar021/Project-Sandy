# Phase 6 Implementation Handoff

Phase 6 owns the action lifecycle. Review all traceability rows assigned to
Phase 6 and the global implementation standard before implementation.

## Build sequence and deliverables

1. Versioned capability registry and fake executor.
2. Parameter validation, exact previews, risk and reversibility.
3. Exact approval/action hashing, expiry, and revocation.
4. Execution state machine, idempotency, cancellation, timeout, restart.
5. Verification, evidence, partial/unknown outcomes.
6. Recovery, compensation, workflow checkpoints, and audit.
7. Proactive proposals and autonomy controls.
8. Low-risk live adapters only after deterministic acceptance.

No agent may add a live adapter lacking an idempotency and verification policy.
Every side effect must be attributable to an exact approved ActionPlan.
