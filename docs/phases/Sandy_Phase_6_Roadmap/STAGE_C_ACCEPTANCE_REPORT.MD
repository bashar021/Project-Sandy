# Phase 6 Stage C — Recovery, Security, and Acceptance Evidence

**Status:** `STAGE C IMPLEMENTED — REPOSITORY EVIDENCE RECORDED`

**Date:** 2026-10-08

**Scope:** Existing Phase 6 Agency architecture only. No Phase 4 native
provider work, live external action, or Phase 6 architecture replacement was
performed.

## Prerequisite gate

Stage B was verified through the existing Sandy kernel and Phase 5 integration
suite. Stage B evidence is recorded in:

`docs/phases/Sandy_Phase_5_Roadmap/STAGE_B_ACCEPTANCE_REPORT.MD`

The Phase 5 deterministic CLI suite passed 12 scenarios and the Phase 5
integration suite passed 20 tests. Phase 4 remains implementation-partial with
native acceptance deferred.

## Phase 6 implementation inventory

| Requirement | Existing owner | Evidence |
|---|---|---|
| Trusted ingress and typed normalization | `src/sandy/agency/phase6.py` — `Phase6Agency.ingress`, `request`, `normalize` | `test_phase6_stages1_2.py` |
| Capability and executor registration | `src/sandy/agency/phase6.py` — `ExecutorRegistry`; `src/sandy/agency/actions/agency.py` — `CapabilityService`, `ExecutorRegistry` | `test_phase6_stages1_2.py` |
| Immutable plans and exact hashes | `src/sandy/agency/phase6.py` — `plan`, `ActionPlan` | Stage 1–2 tests |
| Deterministic risk and approval | `src/sandy/agency/phase6.py` — `approve_plan`, approval hash checks | `test_phase6_stages3_4.py` |
| Durable dispatch reservation | `src/sandy/agency/phase6.py` — `execute_plan`, dispatch persistence | `test_phase6_stages3_4.py`, `test_phase6_stages5_6.py` |
| Frozen executor and idempotency | `src/sandy/agency/phase6.py` — execution command and lifecycle checks | Stage 3–4 tests |
| Evidence-based verification | `src/sandy/agency/phase6.py` — `verify_execution` | `test_phase6_stages5_6.py` |
| Unknown-effect reconciliation | `src/sandy/agency/phase6.py` — `reconcile`, `recover_after_restart` | Stage 5–6 tests |
| Append-only outcome revisions | `src/sandy/agency/phase6.py` — outcome revision persistence | Stage 5–6 tests |
| Compensation and undo | `src/sandy/agency/phase6.py` — `prepare_compensation`, `execute_compensation` | `test_phase6_stages7_8.py` |
| Bounded workflows | `src/sandy/agency/phase6.py` — workflow creation, revision, pause/resume/cancel | `test_phase6_stages7_8.py` |
| Proposal-only autonomy | `src/sandy/agency/phase6.py` — autonomy policy and proposal suppression | Stage 7–8 tests |
| Integrity snapshot and closure matrix | `src/sandy/agency/phase6.py` — `hardening_snapshot`, `closure_matrix` | Stage 7–8 tests and closure harness |
| Backup and restore | `src/sandy/infrastructure/persistence/persistence.py` — `create_backup`, `restore_backup` | persistence/security/Agency evidence |

## Provider and adapter capability matrix

| Capability | Executor/provider | Operations | Approval/risk | Verification/recovery | Validation status |
|---|---|---|---|---|---|
| `test.echo` | deterministic `EchoExecutor` | bounded test echo | registered test capability; deterministic low-risk path | executor result and Agency outcome | deterministic tests passed; not a real external provider |
| `filesystem.local.read` | `LocalFileReadExecutor` | scoped read | registered capability; read-only | read-back evidence; scope and traversal rejection | real temporary filesystem harness passed |
| `filesystem.local.create` | `LocalFileCreateExecutor` | atomic create, no overwrite | exact approval required; reversible local mutation | read-back evidence and separately approved compensation | real temporary filesystem harness passed |
| `filesystem.local.create` compensation | existing Phase 6 compensation path | approved removal of the created artifact | separate exact approval | artifact absence/read-back evidence | deterministic tests passed |
| Email, messaging, calendar mutation, remote devices | no registered provider | unsupported in frozen scope | denied closed | no executor available | not implemented by design; not claimed as verified |

No fake executor result is represented as real external-provider success.

## Recovery and persistence evidence

Previously recorded repository evidence:

```text
Persistence/security/Agency hardening suite: 122 passed
Phase 6 focused stages 1–8 suite: 33 passed
Full repository regression before the later host-capacity failure:
999 passed, 8 skipped
```

Covered behaviors include:

- durable dispatch before executor invocation;
- duplicate and idempotency protection;
- timeout and possible-effect states remaining unknown;
- no blind retry after ambiguous effects;
- restart reconstruction and reconciliation;
- immutable attempt history with appended outcome revisions;
- backup integrity and isolated restore;
- corrupt/incomplete backup rejection;
- security principal, approval, audit, and cross-scope persistence;
- workflow pause/resume/cancel and per-step approval;
- executor failure, partial outcome, and truthful user response.

## Manual acceptance trail

The deterministic manual trail is represented by the real Agency API and the
closure harness at `scripts/phase6_closure.py`:

1. Read through a registered local provider succeeds with read-back evidence.
2. Create is denied before exact approval.
3. Exact approval permits the bounded create operation.
4. Read-back evidence promotes the result to verified success.
5. Compensation requires a separate approval and removes only the created
   artifact.
6. Proposal-only autonomy creates a proposal without approval, dispatch,
   executor invocation, memory mutation, or success outcome.
7. Unknown/timeout outcomes remain unresolved and cannot be blindly retried.
8. Unsupported capabilities fail closed.

The harness uses a temporary local filesystem only. It does not contact an
external service or perform an unapproved real-world action.

## Security and privacy audit result

- Model output cannot authorize or execute an action.
- Memory, context, drafts, transcripts, and provider output cannot create
  approval.
- Approval is bound to the exact plan hash and expires/revokes through the
  existing Security/Agency authority.
- Executor identity is registered and frozen before dispatch.
- Unknown external effects are not retried blindly.
- Outcome claims are limited to stored verification evidence.
- Sensitive execution output is redacted by the existing persistence/audit
  path.
- Phase 5 drafts remain preparation and cannot execute independently.
- No second authorization system, executor pipeline, or persistence authority
  was introduced.

## Current environment limitation — resolved

The latest attempt to rerun the combined Stage C security/Phase 6 suite was
blocked by the host filesystem reaching capacity:

```text
sqlite3.OperationalError: disk I/O error
OSError: [Errno 28] No space left on device
```

This was an environment validation blocker, not a Phase 6 assertion failure.
Storage became available and the focused combined validation subsequently
passed with `175 passed`; the full repository regression passed with `999
passed, 8 skipped`. The local closure harness also passed. Owner sign-off is
still required before official closure.

## Decision

Repository-achievable Phase 6 recovery and security implementation is present
and evidence-backed. Phase 6 is not being marked officially closed in this
stage because the final rerun is blocked by host capacity and owner sign-off
is still required. Phase 4 remains deferred.
