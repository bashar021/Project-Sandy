# Phase 6 Technical Design — Agency & Action

## Implementation objective

Implement a controlled action state machine. Only a registered executor may
cause an external side effect; only an exact, valid approval may authorize a
risky action; only verification may produce success.

## Components

```text
ActionRequest → CapabilityRegistry → ParameterValidator
 → RiskPolicy → ActionPlanner → ApprovalService
 → ExecutionCoordinator → ExecutorAdapter
 → OutcomeVerifier → Audit/RecoveryService
```

## Required data model

`CapabilityDescriptor`: ID/version, parameters schema, executor, scope, risk,
reversibility, timeout, idempotency, verification, and required approval.

`ActionPlan`: exact normalized parameters, target, side effects, hash,
dependencies, expiry, risk, approval requirement, and rollback plan.

`ApprovalRecord`: approver, action hash, parameters hash, scope, timestamp,
expiry, channel, policy, status, and revocation.

`ExecutionRecord`: execution ID, action hash, executor, idempotency key,
attempts, lifecycle state, timeout, output reference, and interruption state.

`ActionOutcome`: status, evidence, external ID, verified state, partial result,
error, rollback status, and user explanation.

## Execution order

1. Registry and fake executor.
2. Request/parameter validation and preview.
3. Risk and exact approval hashes.
4. Execution state machine and idempotency.
5. Verification and truthful outcomes.
6. Retry, cancellation, rollback, and recovery.
7. Multi-step workflows.
8. Proactive proposals and autonomy controls.
9. One low-risk live adapter.

## Agent constraints

Never infer permission from memory, context, conversation, or model output.
Never retry an unknown side effect without idempotency/reconciliation. Never
claim success from process completion alone. High-impact financial, deletion,
account, legal, medical, and external-contact actions require human control.

## Required tests

Unregistered capability, malformed parameters, changed-after-approval action,
expired/revoked approval, duplicate request, timeout, cancellation, restart,
partial workflow, executor crash, verification failure, rollback, secret
redaction, prompt injection, scope isolation, and false-success prevention.

## Definition of done

Every action has an auditable lifecycle, exact approval behavior, idempotency,
verification, recovery path, and truthful response. Full Phase 1–5 regression
and the manual exit trail pass.
