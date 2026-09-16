# Phase 2 — Stage 8: Controlled Agency Intelligence

## Status

**IMPLEMENTED**

## 1. Objective

Upgrade Sandy from “can technically execute a controlled action” (Stage 2H) to
intelligent, validated, authorization-gated Agency usage:

```text
Context / Reasoning
        ↓
Action Intelligence  (propose / validate / explain only)
        ↓
ActionCandidate
        ↓
Validation + Capability Resolution
        ↓
Security Authorization
        ↓
Approval Gate (when required)
        ↓
Existing Agency Execution
        ↓
Outcome
        ↓
LearningService (non-blocking)
```

Critical boundary:

```text
MODEL / MEMORY / KNOWLEDGE / CONVERSATION / REASONING = DATA
NONE OF THESE ARE AUTHORITY.
```

## 2. Architecture

Stage 8 **reuses** Stage 2H Agency/Security/Approval/Capability/Learning
authorities. It adds `ActionIntelligenceService` as a non-authority layer that:

- constructs / validates `ActionCandidate`
- resolves capabilities via the existing registry
- proposes through `AgencyService.create_intent` + `create_action`
- explains factual action metadata
- never authorizes, approves, executes, or mutates Security

Kernel wires:

`Security → CapabilityRegistry → Agency → ActionIntelligence → IntelligenceOrchestrator → Learning`

## 3. Authorities (preserved)

| Authority           | Role                                      |
| ------------------- | ----------------------------------------- |
| Agency              | Action lifecycle, execution, outcomes     |
| Security            | Authentication, authorization, principals |
| Approval (Agency)   | Approval requirements and decisions       |
| Capability registry | Available capabilities and schemas        |
| LearningService     | Outcome experiences / signals             |
| ContextAssembler    | Contextual evidence only                  |
| ReasoningEngine     | Structured reasoning evidence only        |
| ModelInterface      | Computation only                          |

## 4. ActionCandidate contract

`ActionCandidate` remains a **proposal**, not authorization.

Fields include: `capability_id`, `action_type`, `description`, `parameters`,
`request_id`, `conversation_id`, `reason`, plus Stage 8 additive
`purpose` and `expected_outcome`.

```text
ActionCandidate ≠ AuthorizedAction
ActionCandidate ≠ ApprovedAction
ActionCandidate ≠ ExecutedAction
```

Authority-smuggling parameter keys (`authorized`, `approved`, `principal`, …)
are rejected during validation.

## 5. Lifecycle / state machine

Existing Agency statuses (extended for Stage 8):

```text
proposed → awaiting_approval | approved | denied | cancelled
awaiting_approval → approved | denied | cancelled
approved → executing | cancelled
executing → succeeded | failed | unknown
failed → approved   (explicit retry only, attempts remaining)
unknown → ∅         (terminal — no blind retry)
succeeded / denied / cancelled → ∅
```

Illegal transitions fail safely via `AgencyError`.

## 6. Validation

`ActionIntelligenceService.validate_candidate` is deterministic and checks:

1. Candidate structure
2. Capability exists / enabled / executor present
3. Required arguments vs `input_schema`
4. Ambiguous targets (`Delete it.`, `Send this…`) → `needs_information`
5. Blocked authority-encoding parameters
6. No dynamic capability creation

Invalid candidates never reach execution.

## 7. Capability resolution

Uses existing capability registry + executors only.

Unknown / disabled / model-invented capabilities are rejected. Capabilities are
never created from model text.

## 8. Authorization

Performed solely by Security via Agency gates.

Never granted by: model confidence, memory, knowledge, goals, personality,
learning candidates, conversation text, or candidate fields claiming authority.

`requested_by` must come from trusted application context.

## 9. Approval

Reuses Agency approval (`request_approval` / `approve_action` / `deny_action`).

- `approval_required=true` ≠ approved
- Model/memory “approval granted” text is ignored
- Execution blocked until trusted approval is recorded
- Stage 9: approvals record a `parameters_digest`; execution denies stale
  approvals if parameters were mutated after approval

## 10. Execution

`IntelligenceOrchestrator.execute_controlled_action` → `Agency.execute_action`.

Single-machine concurrency protection via `AgencyService` execution lock.

## 11. Outcomes

Every execution attempt records a structured outcome (`succeeded` / `failed` /
`unknown` / `preview`).

`TimeoutError` maps to **unknown** (not failed) because external side effects
may have occurred.

## 12. Learning integration

On execute completion (success or failure), orchestrator calls:

`LearningService.record_action_outcome_experience(...)`

Non-blocking: learning failures do not reverse Agency outcomes.

Proposal without execution creates **no** success experience.

Duplicate outcome recording is idempotent by experience id.

Learning never modifies permissions, principals, approval rules, or capabilities.

## 13. Idempotency

Propose key: `intel-{request_id}-{capability_id}`

- Duplicate propose returns the existing action
- Duplicate execute returns the existing successful outcome
- Restart after success cannot re-execute effectively

## 14. Restart behavior

Action rows, approval status, and outcomes persist in SQLite.

Verified:

- proposed → restart → continue
- awaiting_approval → restart → still blocked
- approved → restart → execute
- succeeded → restart → no duplicate execution

## 15. Security boundaries

Adversarial coverage includes malicious model output, memory, knowledge, goals,
personality preferences, and learning candidates. None escalate authority.

Conversation turns never auto-execute Agency.

## 16. Failure semantics

| Situation                                  | Result                               |
| ------------------------------------------ | ------------------------------------ |
| Malformed / unknown / disabled capability  | rejected                             |
| Missing args / ambiguous target            | needs_information                    |
| Unauthorized principal                     | blocked                              |
| Approval required / denied / fake approval | blocked                              |
| Execution failure                          | failed + learning failure experience |
| Timeout                                    | unknown (no blind retry)             |
| Learning failure                           | action outcome preserved             |
| Illegal transition                         | AgencyError                          |

## 17. Observability

Explainability via `explain_controlled_action` / Agency `explain_action`:

action id, capability, status, approval flags, executed flag, outcome status.

Must not treat explanation as authorization. Secrets/API keys are not written
into authority decisions.

## 18. Explainability

Structured metadata only — no hidden chain-of-thought exposure.

## 19. Test coverage

Primary suite:

`tests/unit/test_controlled_agency_intelligence_stage8.py`

Covers candidate validation, capability resolution, authorization, approval
matrix, state machine, execution/idempotency/timeout, persistence/restart,
learning, adversarial security, and end-to-end scenarios A–D (+ related).

## 20. Deferred

- Autonomous agents / unrestricted tool loops
- Background autonomous execution
- Distributed locking / multi-host Agency
- Phase 3 memory intelligence / RAG / vector search
- Self-training / model routing
- Natural-language automatic action selection without explicit propose

## 21. Limitations

- `unknown` outcomes are terminal; recovery requires a new trusted action (by design)
- Custom capability executors registered at runtime must be re-registered after restart
  (built-in capabilities re-register on initialize; Stage 9 tests this)
- Action intelligence does not yet auto-propose from conversation; propose remains explicit
- Live provider SDKs remain outside Agency/orchestration (MockModel used in Stage 8 tests)

Stage 9 closed residual Stage 8 gaps (authorization freshness, approval
parameter binding). See `stage-9-completion.md` and `phase-2-final-gap-register.md`.
