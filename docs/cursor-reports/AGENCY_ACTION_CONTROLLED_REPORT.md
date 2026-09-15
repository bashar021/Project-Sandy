# Sandy Phase 1 — Agency / Action — Controlled Report

## Executive Summary

| Item                    | Result                                    |
| ----------------------- | ----------------------------------------- |
| Layer                   | **Agency / Action — Controlled**          |
| Baseline before changes | 173 passed                                |
| Final test count        | 196                                       |
| Passed                  | 196                                       |
| Failed                  | 0                                         |
| Kernel launch           | PASS (`python -m src.sandy.kernel`)       |
| Two-process restart     | PASS                                      |
| SQLite integrity        | PASS                                      |
| Assessment              | **COMPLETE** for Phase 1 controlled scope |

This layer establishes a controlled, auditable boundary between Sandy’s decisions and real execution. Creating intents, actions, or approvals never executes. Only explicit `execute_action()` invokes a registered safe executor.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 196 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...

# Two-process restart: PROCESS_ONE_OK → PROCESS_TWO_OK → RESTART_TEST_PASS
```

---

## Scope

Implemented:

- Capability registry with risk levels, enable/disable, approval flags
- ActionIntent (never executes)
- ActionRequest with explicit lifecycle
- Deterministic approval policy + approval records
- Permission checks returning structured `PermissionResult`
- Safe executor abstraction (`EchoExecutor`, `FailExecutor`)
- Dry-run / preview (would_execute vs executed)
- ActionOutcome + audit `action_events`
- Idempotency keys + bounded explicit retries
- Cancellation (pre-execution)
- Explain/inspect APIs
- ContextSnapshot agency slice
- Planning / Decision / Goal / Reasoning references without auto-execution
- Personality isolation from authorization
- Kernel + config wiring + SQLite persistence

---

## Architecture

```text
Intent
  ↓
Action Request
  ↓
Permission
  ↓
Approval
  ↓
Execution
  ↓
Outcome
```

Kernel exposes:

- `kernel.agency` (`AgencyService`)
- `kernel.capability_store`

---

## Capability Registry

Table: `capabilities`

Fields: `capability_id`, `name`, `description`, `category`, `risk_level`, `enabled`, `requires_approval`, `source`, timestamps.

Risk levels: `low | medium | high | critical`

Default Phase 1 safe capabilities (no dangerous tools):

- `test.echo` — enabled, low risk, no approval
- `test.fail` — enabled, low risk, no approval (structured failure testing)

No shell, filesystem, network, messaging, or payment capabilities are registered.

---

## Action Lifecycle

Statuses: `proposed`, `awaiting_approval`, `approved`, `denied`, `cancelled`, `executing`, `succeeded`, `failed`

Legal transitions are enforced. Example rejection: `succeeded → executing`.

Observable meaning:

| Status            | Meaning                               |
| ----------------- | ------------------------------------- |
| proposed          | Sandy intends to do X                 |
| awaiting_approval | Permission needed                     |
| approved          | Permission granted (not yet executed) |
| executing         | Attempt in progress                   |
| succeeded         | Executor reported success             |
| failed            | Executor attempted and failed         |
| denied            | Not permitted                         |
| cancelled         | Cancelled before execution            |

---

## Approval

Policy (conservative):

- disabled capability → deny
- critical → approval required
- high → approval required (config)
- medium → capability flag and/or config
- low → capability `requires_approval`

`approval_required=true` ≠ `approval_status=approved`.

`approve_action()` does **not** execute. Separate `execute_action()` is required.

---

## Execution

`ActionExecutor` protocol; Phase 1 adapters:

- `EchoExecutor` (`test.echo`)
- `FailExecutor` (`test.fail`)

Agency never contains arbitrary side effects. Unregistered capabilities cannot execute.

---

## Dry Run

`dry_run=true` validates permission/capability/parameters and records a preview outcome:

- `would_execute` may be true
- `executed = false`
- `success = false`
- status is **not** treated as successful execution

---

## Idempotency

Optional `idempotency_key` with unique SQLite index.

- Duplicate create rejected
- Successful execute returns existing outcome (no second side effect)

---

## Outcomes & Audit

Tables: `action_outcomes`, `action_events`

Events include: created, approval_requested/granted/denied, permission_checked, preview_completed, execution_started/succeeded/failed, cancelled, retry_requested.

---

## Context Integration

Additive `ContextSnapshot` fields:

- `pending_actions`
- `awaiting_approval_actions`
- `recent_action_outcomes`
- `recent_action_failures`

Context construction never executes actions.

Config: `recent_action_limit`, `agency_enabled`, `require_approval_for_high_risk`, `require_approval_for_medium_risk`, `max_action_attempts`.

---

## Planning / Decision / Goal / Reasoning Integration

Intents may reference `goal_ids`, `plan_id`, `step_id`, `decision_id`, `reasoning_record_id`.

Verified:

- PlanStep → ActionIntent without execution
- Decision selection → no automatic execution
- Goals do not create actions
- Reasoning refs are traceable; no chain-of-thought stored

---

## Security Boundaries

Agency **cannot**:

- execute arbitrary shell / Python
- invoke unregistered capabilities
- execute disabled capabilities
- bypass approval
- fabricate successful outcomes or approvals
- auto-execute from goals/plans/decisions/intents/approvals
- let personality change authorization
- silently retry indefinitely
- claim success without executor result

---

## Testing

| Item       | Result     |
| ---------- | ---------- |
| Baseline   | 173 passed |
| Final      | 196 passed |
| Failed     | 0          |
| Restart    | PASS       |
| Kernel     | PASS       |
| Regression | PASS       |

Added tests:

- `tests/test_agency_capabilities.py`
- `tests/test_agency_actions.py`
- `tests/test_agency_approval.py`
- `tests/test_agency_integration.py`

---

## Known Limitations

Deferred:

- real external tools / shell / browser / messaging / email / payments / device control
- scheduling / background workers / cron
- autonomous agent loops / replanning / multi-agent orchestration
- learning from outcomes
- advanced permission systems / distributed execution
- forced interruption of in-flight `executing` actions
- capability marketplace / plugins

---

## Files

**Added**

- `src/sandy/agency.py`
- `tests/test_agency_capabilities.py`
- `tests/test_agency_actions.py`
- `tests/test_agency_approval.py`
- `tests/test_agency_integration.py`
- `docs/AGENCY_ACTION_CONTROLLED_REPORT.md`

**Modified**

- `src/sandy/config.py`
- `src/sandy/context.py`
- `src/sandy/kernel.py`
- `tests/conftest.py`

**Tables**

- `capabilities`
- `action_intents`
- `actions`
- `action_approvals`
- `action_outcomes`
- `action_events`

---

## Definition of Done

- [x] Capability model/registry/risk/enable-disable
- [x] ActionIntent / ActionRequest / lifecycle
- [x] Approval model + deterministic permission checks
- [x] Safe executor abstraction + mock/test executors
- [x] Dry-run, outcomes, audit history
- [x] Idempotency + bounded retries + cancellation
- [x] Explain/inspection APIs
- [x] Context / planning / decision / goal / reasoning integration
- [x] Personality cannot affect authorization
- [x] No arbitrary code/shell; no unregistered/disabled/bypass execution
- [x] No automatic execution from plans/decisions/intents
- [x] No hidden chain-of-thought
- [x] SQLite + restart + full regression + kernel launch
- [x] Agency report created

**Final assessment: COMPLETE** for Phase 1 Agency / Action — Controlled.
