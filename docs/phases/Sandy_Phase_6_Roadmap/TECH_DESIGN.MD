# Sandy Phase 6 Technical Design — Agency and Action

- **Status:** APPROVED AND FROZEN
- **Approved for:** Phase 6 Slice 0 / Stage 0 implementation baseline
- **Approval date:** 2026-10-08
- **Change policy:** Controlled amendment only

## 1. Authority and document status

This document is the approved implementation-level technical contract for Phase 6. It is frozen as the Slice 0 implementation baseline and must be read together with:

- `PLAN.MD` — normative Phase 6 scope, requirements, stages, and acceptance contract;
- `ROADMAP.MD` — delivery sequence and milestones;
- `ARCHITECTURE.MD` — architectural boundaries and component ownership;
- `ACCEPTANCE.MD` — executable and conversational acceptance evidence;
- `EXIT.MD` — closure gate and remaining external dependencies.

If this document conflicts with `PLAN.MD`, `PLAN.MD` controls until the documents are explicitly reconciled. Implementation must not silently reinterpret either document.

### 1.1 Freeze and change-control rule

The architecture, authority model, lifecycle, safety invariants, and acceptance obligations defined here are frozen. Implementation agents must conform to this design and must not redesign, weaken, bypass, or silently expand it.

A future change is permitted only through a documented amendment that:

1. identifies the exact section and reason for the change;
2. assesses security, compatibility, persistence, migration, and Phase 1–5 regression impact;
3. updates affected Phase 6 planning, architecture, acceptance, and exit documents;
4. adds or updates deterministic tests before implementation relies on the change;
5. receives explicit project-owner approval.

Editorial corrections that do not change behavior may be applied without reopening the architecture, but must remain visible in version control. Open implementation questions must be resolved within the frozen boundaries or recorded as blockers; they are not permission to invent a parallel subsystem.

The governing rule is:

> Security and Agency authorize one exact action. A registered executor performs only the frozen command. Verification evidence—not model language—determines what Sandy may claim happened.

Phase 6 extends the existing Sandy kernel. It must not create a parallel authority, memory, context, or execution subsystem.

## 2. Technical objective

Phase 6 introduces controlled, attributable action without weakening the trust boundaries built in Phases 1–5.

Every executable request must pass through this chain:

```text
authenticated ingress
        ↓
deterministic intent routing
        ↓
typed action normalization
        ↓
registered capability resolution
        ↓
immutable action plan
        ↓
deterministic risk assessment
        ↓
exact authorization and approval
        ↓
durable dispatch reservation
        ↓
frozen executor invocation
        ↓
evidence-based verification
        ↓
append-only outcome revision
        ↓
response, audit, reconciliation, retry, or compensation
```

No model output, remembered statement, screen text, document text, web content, imported transcript, environmental observation, or prior approval may bypass this chain.

## 3. Component model

```text
Interface / Phase 5 communication handoff
                    ↓
             Trusted ActionIngress
                    ↓
       Deterministic ActionIntentRouter
                    ↓
       ActionNormalizer / Clarification
                    ↓
    CapabilityRegistry + ExecutorRegistry
                    ↓
     SchemaValidator + TargetResolver
                    ↓
      RiskEngine + Planner + Preview
                    ↓
       Security / Approval Authority
                    ↓
          ExecutionCoordinator
                    ↓
            ExecutorAdapter
                    ↓
 OutcomeVerifier + ReconciliationService
                    ↓
             OutcomeRevision
                    ↓
 Response / Audit / Recovery / Memory proposal
```

Responsibilities must remain separated:

- The model may help interpret language and prepare content, but it cannot authorize or attest execution.
- The router decides whether a request is an action candidate before model fallback.
- The planner freezes the exact operation and parameters.
- Security and Agency decide whether that exact plan may proceed.
- The coordinator owns durable dispatch and lifecycle transitions.
- An executor performs only a registered operation with frozen parameters.
- A verifier evaluates postconditions from trusted evidence.
- The response layer describes only the latest authoritative outcome.

## 4. Trusted ActionIngress

### 4.1 Purpose

`ActionIngress` is the only supported boundary through which an executable user request may enter Phase 6. It prevents untrusted content from being reinterpreted as authority later in the pipeline.

### 4.2 Required ingress envelope

```text
ActionIngressEnvelope
    request_id
    principal_id
    authenticated_session_id
    conversation_id
    interface_id
    source_type
    source_trust
    authenticated_at
    received_at
    correlation_id
    content | phase5_handoff
```

`principal_id`, session identity, and interface trust must come from authenticated runtime state, never from the message text.

### 4.3 Source rules

- Direct authenticated user input may create an action candidate.
- A verified Phase 5 communication handoff may create an action candidate, but it is not authorization.
- Verified voice may create a candidate only after the identity/trust policy accepts the speaker and channel; voice verification does not automatically satisfy high-assurance approval.
- Quoted text, documents, files, web pages, screen/OCR text, memory, provider observations, model output, and unverified transcripts are evidence or content only.
- Mixed messages must separate the user's instruction from supplied or quoted content before routing.
- Untrusted data may populate draft content only when the user explicitly requests that use; it cannot select an action, target, permission, or approval.

## 5. Core data contracts

### 5.1 CapabilityDescriptor

```text
CapabilityDescriptor
    capability_id
    version
    operation
    provider_id
    provider_account_id
    tenant_id
    credential_reference
    parameter_schema
    target_schema
    risk_class
    side_effect_class
    reversibility
    approval_policy
    executor_id
    verifier_id
    minimum_source_authority
    minimum_observation_method
    availability_state
    health_version
```

Unknown, disabled, unhealthy, incompatible, or version-mismatched capabilities fail closed.

### 5.2 ActionRequest and NormalizedAction

```text
ActionRequest
    request_id
    ingress_reference
    user_utterance
    phase5_handoff_reference?

NormalizedAction
    capability_id
    operation
    target
    parameters
    content_reference?
    unresolved_fields[]
    assumptions[]
    requested_constraints[]
```

Normalization must not invent recipients, files, accounts, dates, quantities, destinations, or commitments. Missing material fields require clarification.

### 5.3 ActionPlan

```text
ActionPlan
    plan_id
    plan_version
    canonicalization_version
    owner_principal_id
    conversation_id
    capability_id
    capability_version
    capability_schema_version
    security_policy_version
    risk_policy_version
    provider_id
    provider_account_id
    tenant_id
    normalized_target
    normalized_parameters
    content_digest
    target_digest
    parameter_digest
    plan_digest
    risk_decision_id
    required_approval_assurance
    preconditions[]
    expected_postconditions[]
    idempotency_key
    created_at
    expires_at
```

An approved plan is immutable. Any material change creates a new version, digest, risk decision, and approval requirement.

#### Canonical action-plan representation

All action and approval digests must be calculated from one versioned canonical representation, never from display text, model output, language-specific object serialization, or database row order.

The canonicalization contract must define and test these rules:

- encode as UTF-8 using Unicode NFC normalization;
- sort object keys lexicographically and preserve array order where order is semantically meaningful;
- represent timestamps as UTC RFC 3339 values with a fixed precision and an explicit `Z` suffix;
- normalize numeric values to a schema-defined decimal representation—never binary floating-point display text;
- distinguish omitted optional fields from explicit `null` only where the capability schema declares that distinction material;
- normalize identifiers, enums, addresses, paths, and provider references according to their owning schema without case-folding values that are case-sensitive;
- hash content by immutable content bytes or a stable content-object digest, not by a temporary location alone;
- include canonicalization version, capability version, capability-schema version, Security policy version, risk-policy version, provider/account/tenant binding, preconditions, postconditions, and approval-assurance requirement in the plan approval scope;
- reject non-finite numbers, duplicate keys, invalid Unicode, unresolved templates, and values that cannot be represented canonically.

Equivalent semantic plans under the same versioned schemas must produce the same digest. Any material change—including policy or capability versions where execution meaning changes—must produce a different digest and invalidate prior approval. Canonicalization changes require a new canonicalization version; existing approved plans retain their original version and must not be silently rehashed.

### 5.4 ApprovalRecord

```text
ApprovalRecord
    approval_id
    principal_id
    plan_id
    plan_digest
    risk_decision_id
    channel_id
    channel_assurance
    decision
    approved_at
    expires_at
    revoked_at?
    single_use
    consumed_at?
```

Allowed approval states are `PENDING`, `APPROVED`, `DENIED`, `EXPIRED`, `REVOKED`, and `CONSUMED`.

### 5.5 ExecutionCommand and ExecutionAttempt

```text
ExecutionCommand
    dispatch_id
    plan_id
    plan_digest
    capability_id
    capability_version
    provider_id
    provider_account_id
    tenant_id
    operation
    frozen_target
    frozen_parameters
    content_reference?
    idempotency_key
    deadline

ExecutionAttempt
    attempt_id
    dispatch_id
    attempt_number
    lifecycle_state
    started_at
    last_transition_at
    provider_request_reference?
    provider_response_reference?
    failure_class?
```

Attempt records are append-only lifecycle history. Provider secrets are references, never serialized into plans, logs, or prompts.

### 5.6 VerificationRecord and OutcomeRevision

Verification status, source authority, and observation method are distinct:

```text
VerificationRecord
    verification_id
    attempt_id
    postcondition
    status: SATISFIED | UNSATISFIED | INCONCLUSIVE | UNAVAILABLE
    source_authority: UNTRUSTED | PROVIDER_ASSERTED | AUTHORITATIVE
    observation_method: NONE | ACKNOWLEDGEMENT | READ_BACK | INDEPENDENT_OBSERVATION
    target_reference
    expected_target_revision?
    observed_target_revision?
    provider_action_reference?
    observation_started_at
    observation_ended_at
    freshness_deadline
    evidence_references[]
    verified_at
    verifier_id

OutcomeRevision
    outcome_revision_id
    plan_id
    previous_revision_id?
    attempt_ids[]
    status: SUCCEEDED | FAILED | PARTIAL | UNKNOWN | CANCELLED | COMPENSATED
    verification_ids[]
    derived_at
    reason_code
```

Outcome revisions are immutable. Reconciliation appends a new revision instead of rewriting history.

Evidence source authority and observation method are independent dimensions. For example, an authoritative provider read-back is represented as `source_authority=AUTHORITATIVE` and `observation_method=READ_BACK`; it is not forced into one ambiguous scalar category.

Each capability policy defines the minimum acceptable pair for each postcondition. Acknowledgement proves only provider receipt unless that capability explicitly documents stronger semantics. Verification evidence is admissible only when it:

- is causally linked to the relevant dispatch, provider action reference, or post-dispatch observation window;
- addresses the exact approved provider, account, tenant, target, and expected target revision;
- was observed after dispatch unless a declared immutable precondition is being verified;
- falls within the capability's freshness window;
- is not superseded, stale, copied from an earlier action, or drawn from another conversation or principal scope.

Old or unrelated state must never satisfy a new action's postcondition. When causal binding, target binding, or freshness cannot be established, verification is `INCONCLUSIVE` or `UNAVAILABLE`, and the action cannot be reported as successful.

## 6. Authoritative lifecycle and transition rules

### 6.1 Plan lifecycle

```text
PLANNED
  ├──→ AWAITING_APPROVAL
  │       ├──→ APPROVED
  │       ├──→ DENIED
  │       ├──→ EXPIRED
  │       └──→ REVOKED
  ├──→ CANCELLED
  └──→ INVALIDATED

APPROVED
  ├──→ EXECUTING
  ├──→ EXPIRED
  ├──→ REVOKED
  └──→ INVALIDATED

EXECUTING → VERIFYING → SUCCEEDED | FAILED | PARTIAL | UNKNOWN
UNKNOWN → RECONCILING → new OutcomeRevision
SUCCEEDED | PARTIAL → COMPENSATION_PLANNED → separately authorized compensation
```

Approval is not an outcome, and a provider acknowledgement is not automatically success.

### 6.2 Attempt lifecycle

```text
PREPARED
  ├──→ DISPATCH_RESERVED
  └──→ CANCELLED_BEFORE_DISPATCH

DISPATCH_RESERVED
  ├──→ INVOKING
  └──→ AMBIGUOUS

INVOKING
  ├──→ RESPONSE_RECEIVED
  ├──→ PROVIDER_REJECTED_PRE_EFFECT
  ├──→ PROVIDER_FAILURE_PROVEN_PRE_EFFECT
  ├──→ PROVIDER_FAILURE_EFFECT_POSSIBLE
  ├──→ TIMED_OUT_AMBIGUOUS
  └──→ AMBIGUOUS

RESPONSE_RECEIVED → VERIFYING → SETTLED
PROVIDER_REJECTED_PRE_EFFECT → SETTLED
PROVIDER_FAILURE_PROVEN_PRE_EFFECT → SETTLED
PROVIDER_FAILURE_EFFECT_POSSIBLE → AMBIGUOUS → RECONCILING → SETTLED | still AMBIGUOUS
TIMED_OUT_AMBIGUOUS | AMBIGUOUS → RECONCILING → SETTLED | still AMBIGUOUS
```

Transitions require compare-and-swap or equivalent transactional guards. An attempt in an ambiguous state must not be silently retried.

The legal terminal mapping is explicit:

| Attempt condition | Required evidence | Attempt transition | Initial outcome | Retry rule |
|---|---|---|---|---|
| Provider rejected before accepting or applying the command | Provider contract or authoritative response proves no effect | `PROVIDER_REJECTED_PRE_EFFECT → SETTLED` | `FAILED` | Only under Section 6.3 |
| Local/provider failure proven before mutation | Authoritative lifecycle evidence proves no effect | `PROVIDER_FAILURE_PROVEN_PRE_EFFECT → SETTLED` | `FAILED` | Only under Section 6.3 |
| Provider failure after mutation may have begun | No authoritative proof of effect or non-effect | `PROVIDER_FAILURE_EFFECT_POSSIBLE → AMBIGUOUS` | `UNKNOWN` | Prohibited until reconciled or safely idempotent |
| Response received | Typed response plus required verification | `RESPONSE_RECEIVED → VERIFYING → SETTLED` | Derived by verifier | Depends on outcome and Section 6.3 |
| Timeout, disconnect, or crash after reservation/invocation | Dispatch exists but result is not trustworthy | `TIMED_OUT_AMBIGUOUS/AMBIGUOUS → RECONCILING` | `UNKNOWN` | No blind retry |

The generic adapter label `PROVIDER_FAILURE` must be classified into a proven pre-effect failure or effect-possible failure before settlement. If it cannot be classified, it is effect-possible and therefore `UNKNOWN`.

### 6.3 Retry eligibility

A retry is permitted only when one of these is proven:

1. the provider rejected the request before any side effect;
2. authoritative verification proves the postcondition is unsatisfied and the operation is safely retryable;
3. the provider supports the same idempotency key with documented semantics;
4. a fresh user-authorized plan intentionally repeats the action.

Timeout, transport failure, process crash, or missing response alone does not prove no effect.

## 7. Atomic dispatch and idempotency

The `ExecutionCoordinator` must use the following sequence:

1. Open a local transaction.
2. Revalidate plan ownership, digest, approval, expiry, capability health/version, provider/account binding, and preconditions.
3. Atomically reserve the idempotency key.
4. Persist `DISPATCH_RESERVED` with the frozen `ExecutionCommand`.
5. Consume single-use approval where policy requires it.
6. Commit the local transaction.
7. Invoke the external provider.
8. Persist provider references and attempt transitions.
9. Verify postconditions and append an outcome revision.

If Sandy crashes after step 6 but before a trustworthy provider response is recorded, the attempt is ambiguous and must enter reconciliation. The design must not claim exactly-once behavior unless the provider exposes suitable idempotency or transactional guarantees.

Duplicate submissions with the same valid idempotency key return or reconcile the existing attempt; they do not create a second effect.

## 8. Exact authorization and TOCTOU controls

Immediately before dispatch, Sandy must validate:

- authenticated principal and plan ownership;
- unchanged plan digest, target digest, parameter digest, and content digest;
- current Security/Agency policy decision;
- approval status, plan binding, channel assurance, expiry, revocation, and single-use state;
- capability registration, version, health version, and availability;
- provider, account, tenant, and credential-reference binding;
- target identity and material preconditions;
- workflow version and dependency state, where applicable.

Where a provider supports conditional mutation, Sandy should bind execution to an ETag, version, revision, or equivalent precondition. Where it does not, the weaker guarantee must be recorded, reflected in risk, disclosed in preview where material, and prohibited for risks that require strong concurrency protection.

Approval must never be transferred to a changed recipient, file, account, amount, schedule, channel, body, provider, tenant, or operation.

## 9. Risk and approval-channel assurance

Risk classification must be deterministic and based on at least:

- side-effect type;
- reversibility;
- target sensitivity;
- recipient or destination scope;
- privacy exposure;
- monetary/legal/reputational impact;
- provider and credential context;
- recurrence or multiplicity;
- confidence in target resolution;
- authority and observation method available for postcondition verification.

Approval-channel assurance levels:

```text
UNTRUSTED  observed/quoted/unverified content; never approval
A1         authenticated session acknowledgement
A2         interactive exact-plan confirmation
A3         high-assurance exact confirmation with stronger re-authentication
A4         explicit human or external-authority approval outside Sandy
```

Default policy:

- Read-only, non-sensitive actions may proceed under standing authenticated intent when policy permits.
- Reversible mutations require at least `A2` exact-plan confirmation unless a stricter rule applies.
- Irreversible, financial, legal, security-sensitive, broad-recipient, or high-impact actions require `A3` or `A4` every time.
- Memory, old chat text, quoted content, model assertions, and environmental observations are always `UNTRUSTED` for approval.

## 10. Executor isolation contract

Every executor adapter must:

- accept only a typed, frozen `ExecutionCommand`;
- expose a narrow operation-specific API;
- enforce provider/account/tenant scope independently;
- reject unknown fields and unsupported operations;
- avoid access to raw conversation history unless a content reference is explicitly required;
- never interpret target data, provider responses, screen text, file contents, or remote content as instructions;
- never widen scope, switch credentials, select a different recipient, or alter content;
- never authorize itself or declare its own unverified success;
- return typed, bounded, redactable result data and stable provider references;
- expose health and availability separately from execution outcome.

Arbitrary shell execution, generic code evaluation, unrestricted filesystem access, and raw credential access are not acceptable executor interfaces.

## 11. Verification and outcome mapping

Each capability declares expected postconditions and the minimum source-authority and observation-method pair for each one. The verifier—not the executor or model—maps evidence to status.

Outcome rules:

- `SUCCEEDED`: every required postcondition is `SATISFIED` with source authority and observation method meeting the declared minimums, with valid causal, target, revision, and freshness binding.
- `FAILED`: authoritative evidence shows the required postcondition was not achieved, or the provider rejected the operation before effect.
- `PARTIAL`: at least one required postcondition succeeded and at least one failed or remains unresolved.
- `UNKNOWN`: evidence is unavailable, insufficient, contradictory, or execution may have occurred without proof.
- `CANCELLED`: authoritative lifecycle evidence proves dispatch did not create the effect.
- `COMPENSATED`: a separately authorized compensation action succeeded; this does not erase the original outcome.

Examples:

- An HTTP 202 or queue identifier is acknowledgement, not necessarily delivery.
- A timeout is `UNKNOWN` unless reconciliation proves a stronger result.
- A local file write may require read-back of path, metadata, and expected digest.
- A calendar creation may require authoritative event read-back from the bound account/calendar.

Response language must reflect the verified state exactly. `UNKNOWN` must never be rewritten as success or failure for conversational smoothness.

## 12. Reconciliation, recovery, and compensation

`ReconciliationService` must reconstruct unresolved work from durable plans, dispatch reservations, attempts, and provider references after restart.

Reconciliation must:

- query a provider by idempotency key or provider reference where available;
- perform declared read-back verification;
- append new verification records and outcome revisions;
- preserve the original attempt and uncertainty interval;
- avoid replay unless retry eligibility is independently established.

Compensation and undo are new actions with their own plan, risk, approval, dispatch, verification, and outcome. An original successful action remains historically successful even after compensation.

## 13. Workflow and conversation isolation

Phase 6 initially supports bounded sequential workflows only.

Rules:

- Every pending plan is scoped to one principal and conversation/workflow namespace.
- A reply such as “yes” may approve only one uniquely resolvable, compatible, exact pending plan.
- Pending memory proposals, communication drafts, action plans, clarifications, and workflow approvals use separate namespaces.
- Action state from Conversation A must not be selected or approved by Conversation B.
- Each workflow has an immutable version/hash, ordered steps, dependency graph, and explicit stop conditions.
- Changing a step, target, provider, parameter, content, dependency, or risk classification invalidates affected approvals.
- Failure or uncertainty in an earlier step blocks dependent steps unless policy explicitly defines a safe alternative.
- Phase 6 does not introduce unbounded autonomous loops or self-generated goals.

## 14. Persistence, concurrency, and audit

Persistence must use additive migrations and support:

- immutable, hash-addressed plan versions;
- append-only approval, attempt, verification, outcome, and audit records;
- transactional dispatch reservation;
- unique idempotency constraints;
- compare-and-swap lifecycle transitions;
- restart reconstruction of pending and ambiguous work;
- encrypted or external secret references rather than secret values;
- structured redaction before logs, prompts, and UI output;
- backup/restore and migration rollback tests.

The audit trail must answer:

- who requested the action;
- through which authenticated interface;
- what exact plan was shown and authorized;
- which policy and risk decision applied;
- which provider/account/tenant/executor was used;
- what was dispatched and under which idempotency key;
- what evidence was received;
- why the final status was derived;
- whether reconciliation, retry, cancellation, or compensation occurred.

## 15. Implementation stages

### Stage 0 — Baseline inspection and contract reconciliation

- Inventory existing Agency, Security, kernel, CLI, Phase 5 handoff, persistence, audit, and capability contracts.
- Identify reusable types and migrations; do not create duplicate systems.
- Produce contract tests that preserve Phase 1–5 behavior.
- Resolve terminology differences before adding execution paths.

### Stage 1 — Capability and executor registries

- Implement typed descriptors, schemas, versions, provider/account binding, health, and availability.
- Add one deterministic in-process test capability to validate contracts without pretending to be a real external provider.
- Reject unknown and unhealthy capabilities.

### Stage 2 — Ingress, normalization, planning, preview, and dry-run

- Implement `ActionIngress`, deterministic routing, clarification, schema validation, immutable plans, digests, and previews.
- Dry-run stops before authorization and execution.

### Stage 3 — Risk and approval authority

- Implement deterministic risk decisions, exact-plan approval records, channel assurance, expiry, revocation, single-use behavior, and invalidation.

### Stage 4 — Controlled execution

- Implement durable dispatch reservation, idempotency, TOCTOU revalidation, frozen commands, executor isolation, and atomic lifecycle transitions.

### Stage 5 — Verification and truthful outcomes

- Implement capability postconditions, verification status, source authority, observation method, causal/freshness binding, response safety, and append-only outcomes.

### Stage 6 — Reconciliation and recovery

- Implement crash recovery, ambiguous-outcome reconciliation, safe retry eligibility, cancellation semantics, and separately governed compensation.

### Stage 7 — Real bounded adapters

- Integrate at least one real read-only provider and one reversible local mutation provider where safe and available.
- Preserve the same registry, authorization, dispatch, and verification contracts used by the test capability.

### Stage 8 — Bounded sequential workflows

- Implement explicit dependencies, approval invalidation, stop conditions, partial/unknown propagation, and conversation isolation.

### Stage 9 — Proposal-only proactive assistance

- Sandy may prepare and propose useful actions from trusted context.
- Sandy must not execute merely because an observation, schedule, memory, or model suggests an action.
- Standing autonomous execution remains deferred unless a later phase defines a narrower authority model.

### Stage 10 — Hardening and closure

- Run adversarial, failure-injection, restart, concurrency, provider-degradation, migration, backup/restore, security, and full regression suites.
- Complete the manual acceptance trail with real providers available on the host.
- Record external blockers explicitly rather than replacing them with mocks.

## 16. Required testing strategy

### Unit tests

- ingress trust classification;
- deterministic routing and clarification;
- schemas and canonical digests;
- capability health/version checks;
- risk decisions and approval assurance;
- lifecycle transition legality;
- verification status, source-authority, and observation-method mapping;
- verification freshness, target revision, and causal binding;
- retry and compensation eligibility;
- response-language safety.

### Integration tests

- CLI/API → ingress → plan → approval → dispatch → verification → response;
- Phase 5 draft/reply handoff without draft-state leakage into ordinary questions;
- conversation and principal isolation;
- workflow dependency behavior;
- restart with pending approval, reserved dispatch, executing attempt, and unknown outcome;
- provider account/tenant mismatch and credential rotation;
- conditional-write conflict and stale target;
- duplicate submission and idempotency reuse.

### Security tests

- prompt injection in quoted, screen, file, web, provider, and transcript content;
- forged identity or approval text;
- approval replay, substitution, expiry, revocation, and cross-conversation use;
- target, content, account, tenant, and provider changes after approval;
- executor scope widening and unknown parameter rejection;
- audit redaction and secret non-disclosure.

### Crash and failure-injection tests

- crash before dispatch reservation;
- crash after reservation but before invocation;
- crash after provider effect but before response persistence;
- timeout with ambiguous provider state;
- verifier unavailable;
- provider restart and recovery;
- reconciliation followed by new outcome revision;
- no blind retry in any ambiguous case.

The suite must include these named assertions:

1. **Pre-effect provider rejection:** authoritative evidence proves no effect; the outcome is `FAILED`, and retry occurs only through an eligible retry path.
2. **Ambiguous provider failure:** the outcome remains `UNKNOWN` until reconciliation supplies sufficient evidence; no blind retry or success claim is allowed.
3. **Stale verification evidence:** evidence outside the action's observation window, for another target revision, or from an earlier provider action cannot satisfy the new postcondition.
4. **Canonical digest equivalence and separation:** semantically equivalent plans under the same schemas hash identically, while any material action or bound-version change changes the digest and invalidates approval.

### Real-provider acceptance

- At least one read-only real adapter.
- At least one safe reversible local mutation adapter.
- Permission denial/revocation, provider unavailable, account mismatch, restart, and recovery where the provider permits testing.
- No mock result may be presented as real-provider acceptance.

The full Phase 1–5 suite must remain green after every Phase 6 stage.

## 17. Technical definition of done

Phase 6 Technical Design is satisfied when every executable action passes through authenticated ingress, typed normalization, registered capability resolution, immutable planning, deterministic risk assessment, exact Security/Agency authorization, durable dispatch, frozen executor invocation, evidence-based verification, and auditable outcome recording.

Unknown outcomes must remain unknown until reconciliation produces stronger evidence. Retries and compensation must be explicit, separately governed actions. Conversation, principal, provider-account, tenant, and workflow boundaries must be enforced in storage and at dispatch time.

Closure additionally requires:

- all stage contracts implemented without a parallel authority system;
- adversarial and failure-injection tests for the P0 boundaries;
- restart-safe persistence and reconciliation;
- one real read-only adapter and one safe reversible mutation adapter;
- full Phase 1–5 regression success;
- a manual acceptance trail proving preview, approval, denial, expiry, revocation, execution, verification, unknown outcome, reconciliation, and truthful final responses;
- every external dependency or unavailable live-provider test recorded explicitly in `EXIT.MD` and agent TODOs.

Phase 6 must not be declared complete solely because an executor returned success or a conversational test sounded correct.
