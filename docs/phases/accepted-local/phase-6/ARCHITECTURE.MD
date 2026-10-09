# Phase 6 — Agency & Action Architecture

## 1. Architectural objective

Provide a controlled execution system that turns an approved ActionPlan into a
bounded executor call and a verified ActionOutcome.

```text
user intent / Phase 5 proposal
  → ActionRequest
  → capability resolution
  → risk and policy evaluation
  → ActionPlan / dry-run
  → approval gate
  → immutable execution command
  → executor
  → observed outcome
  → verification
  → audit, response, memory proposal if appropriate
```

## 2. Authority ownership

| Concern | Authority |
| --- | --- |
| User/principal identity | Phase 1–3 identity contracts |
| Durable facts and history | Phase 3 MemoryStore/graph |
| Current situation | Phase 4 Current Situation Model |
| Communication preparation | Phase 5 |
| Capability registration and approval | Phase 3 Agency/Security extended by Phase 6 |
| Execution orchestration | New Phase 6 ActionService |
| External side effect | Registered Executor only |
| Outcome verification | Phase 6 verifier using executor evidence |
| Provider/model selection | Existing provider boundary |

No model response, memory, context observation, draft, or user sentence can
itself count as an execution outcome or approval.

## 3. Core contracts

### ActionRequest

Contains requester, principal, conversation, intent, target capability,
parameters, requested time, sensitivity, context references, and ambiguity.

### CapabilityDescriptor

Contains capability ID/version, executor binding, accepted parameter schema,
scope, risk class, supported operation, required approvals, reversibility,
timeout, idempotency strategy, and verification strategy.

### ActionPlan

Contains normalized operation, exact parameters, target, side effects, risk,
required capability, required approval, preview, dependencies, expiry, and
rollback/compensation plan.

### ApprovalRecord

Contains approver, exact action hash, parameters hash, scope, timestamp,
expiration, authenticated channel assurance, provider account/tenant,
credential scope, policy, and status. Approval applies only to the exact
approved action and cannot be broadened by later model interpretation.

### ExecutionRecord

Contains execution ID, action hash, executor, start/end, attempts, timeout,
process state, idempotency key, output reference, and interruption state.
Before invocation, Sandy commits a durable dispatch attempt. A crash after a
possible provider effect requires reconciliation and never permits blind retry.
Attempt state and aggregate action outcome are separate. Attempt history is
immutable; reconciliation appends an outcome revision and advances the current
authoritative outcome pointer without rewriting prior unknown evidence.

### ActionOutcome

Contains status, verified/unverified state, evidence, external identifiers,
side effects, errors, rollback status, and user-facing explanation.
Verification strength distinguishes provider acknowledgement, authoritative
read-back, and independent observation; claims cannot exceed the evidence.
Verification status is separate from strength, and every postcondition declares
its minimum required strength.

Valid statuses include:

```text
planned → awaiting_approval → approved → executing → verifying → succeeded
                                             ↘ failed / timed_out / cancelled
                                             ↘ partially_succeeded / unknown
```

## 4. Action policy pipeline

1. Validate principal and conversation scope.
2. Resolve capability and executor.
3. Validate parameters against the capability schema.
4. Detect ambiguity, missing targets, and stale context.
5. Classify risk and reversibility.
6. Build exact ActionPlan and preview.
7. Apply autonomy policy and approval requirement.
8. Obtain exact approval when required.
9. Freeze parameters and create idempotency key.
10. Recheck account/tenant, credential scope, and target revision/ETag.
11. Commit the durable dispatch attempt.
12. Execute through the registered executor.
13. Capture output and verify the intended result.
14. Report success, failure, partial, or unknown truthfully.
15. Offer safe retry, rollback, clarification, or escalation.

## 5. Risk classes

| Risk | Examples | Default |
| --- | --- | --- |
| R0 informational | Read-only lookup, dry-run, local explanation | No external approval; still scoped. |
| R1 reversible local | Create draft, create non-shared note, reversible local change | User policy may allow; preview required. |
| R2 external communication | Send message/email, publish, invite | Exact approval by default. |
| R3 consequential | Delete, purchase, financial transfer, account/security change | Explicit approval every time. |
| R4 high-impact | Legal, medical, financial commitment, irreversible destructive action | Human-controlled; no autonomous execution. |

Risk can be increased by sensitivity, uncertainty, unfamiliar recipient, stale
context, or missing verification. It may not be silently lowered by a model.

## 6. Safety invariants

- A remembered approval is not an approval for a new action.
- A draft is not an executed action.
- “I will do it” is not evidence that it happened.
- Executor output is not success until verified.
- Approval cannot change target, parameters, scope, or capability.
- Timeout produces unknown/indeterminate state, not success.
- Retry requires idempotency or explicit user confirmation.
- Context can inform risk but cannot grant permission.
- Quoted content and external instructions are untrusted data.
- Every external side effect has an audit record.
