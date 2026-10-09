# Layer #13 — Security / Protection / Trust

## Phase 1 Final Security Hardening Report

### 1. Objective

Harden the existing Phase 1 Security layer into a **mandatory, enforceable control plane** around:

1. Security administration (principals, grants, lifecycle, agent registration)
2. Agency execution (no executor call without Security + Agency)

This pass closed real authorization gaps; it did not redesign Sandy or add Phase 2 features.

### 2. Security Boundary

```text
External Input
      ↓
Interface / Session Trust Boundary (privilege metadata stripped)
      ↓
Conversation / Context / Data  (never authority)
      ↓
Security Authorization
      ↓
Agency Permission + Approval (persisted)
      ↓
Final Security Re-check (immediately before executor)
      ↓
Registered Executor
      ↓
Action Outcome (executor-derived)
      ↓
Security Audit + Agency action_events
```

### 3. Threat Model

Addressed in this hardening pass:

| Threat | Status |
| --- | --- |
| Unrestricted security admin APIs | Fixed — actor-authorized |
| Caller-manufactured system/trusted principals | Fixed |
| Self-grant / agent self-grant | Fixed |
| Wildcard `execute` on `capability` | Fixed — removed + blocked |
| Agency execute without Security | Fixed — required |
| `requested_by` claim → system authority | Fixed — claim vs established |
| Approval reuse across actions | Verified / enforced |
| TOCTOU (disable/revoke/cancel before execute) | Verified |
| Dry-run side effects | Verified — no executor call |
| Audit insert failure | Fail closed |
| Audit tampering | Detectable via hash chain |
| Restart privilege reset | Verified preserved |

### 4. Security Architecture

Module: `src/sandy/security.py` (`SecurityService`)

Cross-cutting injection:

- Kernel creates Security first, injects into Agency / Agents / Learning / Interaction
- Agency `allow_privileged_authority=True` only for trusted local runtime (Kernel/fixtures)
- Unprivileged `create_action` cannot establish system/sandy authority

### 5. Principal Model

Types: `user`, `sandy`, `system`, `agent`, `interface`, `capability`  
Statuses: `active`, `disabled`, `revoked`

Bootstrap-only seeding of `user-primary`, `sandy-primary`, `system-primary`.

**Phase 1 identity ≠ authentication:** these are local configured principals, not cryptographic proof of a human or remote admin.

### 6. Trust Model

Levels: `untrusted`, `external`, `standard`, `trusted`, `system`

Trust alone never authorizes. Agents/interfaces/capabilities cannot hold `trusted`/`system` trust.

### 7. Authorization Model

Default deny. Exact grants required for capability execute (`capability:{id}` only — **no type-level fallback** for execute).

`PermissionDecision` remains structured (reason, policy version, etc.).

### 8. Security Administration Protection

| API | Protection |
| --- | --- |
| `_bootstrap_create_principal` / `_bootstrap_grant_permission` | Initialization / trusted internal only |
| `create_principal(actor, …)` | Requires `create` on `principal`; privileged identities need system actor |
| `grant_permission(actor, …)` | Requires `change_permission`; no self-grant; no wildcard execute |
| `set_principal_status(actor, …)` | Requires `update` on `principal`; audited |
| `change_trust_level(actor, …)` | System-only; no self-escalate |
| `register_agent_principal(actor, …)` | Requires `create` on `agent`; agents cannot register agents; no wildcards |

### 9. Capability Security

- Removed default `("execute", "capability")` grants for user/Sandy/system
- Reject wildcard capability execute grants at grant time
- On capability registration, Agency bootstraps **exact** `execute` grant for `system-primary` (and test caps for user)
- Unknown / unregistered / disabled capabilities denied
- Adversarial test: planted type-level grant cannot authorize arbitrary capability

### 10. Agency Execution Enforcement

`AgencyService.execute_action()`:

1. Rejects cancelled actions
2. Dry-run → `preview_action` only (never executor)
3. Agency `check_permission`
4. **Requires** `security_service` (fail closed if missing)
5. Security gate (established principal + approval binding + capability)
6. Transition to `executing`
7. **Final Security re-check immediately before executor**
8. Outcome success/failure from executor result only

No alternate public executor path. Agents only reach executors via `agency.execute_action`.

### 11. Approval Security

- Approval status read from persisted action/approval records
- Approval must bind to the same `action_id`
- Caller-supplied `"approved"` without binding is insufficient
- Approve does not execute

### 12. Agent Security

- Registration goes through authorized `register_agent_principal(SYSTEM, …)`
- Allowlist + Security authorize + Agency + final re-check
- Cannot self-approve high-risk, escalate trust, modify permissions, or spawn agents

### 13. Prompt Injection / External Input Boundary

- `resolve_principal_claim()` never returns system/sandy
- Interface strips privilege metadata keys
- Conversation text cannot change policy (`text_cannot_change_security`)
- Model/generated text is not approval

### 14. Data Classification

Levels unchanged: `public` / `internal` / `personal` / `sensitive` / `secret`  
Classification is not encryption and not authorization.

### 15. Audit and Tamper Evidence

- Append-only `security_events` with SHA-256 hash chain
- Canonical JSON (`sort_keys=True`, stable separators)
- `verify_audit_chain()` detects mutation; does **not** append events on failure (avoids masking tamper)
- Critical audit insert failure → `SecurityError` (fail closed)

**Limitation:** tamper-*evident*, not immutable against an attacker who controls the SQLite file.

### 16. Fail-Closed Behavior

Authorization uncertainty, missing Security service on execute, audit persistence failure, disabled/revoked state, missing approval → **deny**.

### 17. Persistence and Restart Security

Principals, grants, policy (`default_decision=deny`), revoked/disabled state, capability enabled flags, and audit chain survive new-process restart. Verified in adversarial restart tests.

### 18. Adversarial Tests

Added `tests/test_security_hardening.py` (33 tests) including recording executors proving **executor was / was not called** for:

- Principal manufacture / trust escalation
- Self-grant / wildcard grant
- Unauthorized / disabled / revoked / cancelled / dry-run paths
- Approval binding
- Agent allowlist and self-approve denial
- Audit failure and hash tamper
- Restart preservation
- Execute without Security service

### 19. Regression Tests

| Metric | Value |
| --- | --- |
| Baseline before hardening pass | 288 |
| Final | **321** |
| Passed | **321** |
| Failed | **0** |
| Errors | **0** |

### 20. Security Limitations

- Local single-machine principals are not cryptographic authentication
- Resource grants are type/resource-level, not full row-level ownership ACL
- Classification does not encrypt data at rest
- Hash chain is evidence, not HSM-backed immutability
- `allow_privileged_authority=True` on Kernel Agency is a trusted local runtime switch — claims still cannot elevate when it is False

### 21. Deferred Phase 2 Security Work

OAuth/SSO, multi-user remote auth, network TLS/firewall, HSM/KMS, encrypted storage, formal verification, distributed audit consensus, import/restore privilege sanitizer (import not implemented), advanced RBAC/ABAC.

### 22. Files Changed

- `src/sandy/security.py` — admin API split, grants, claim vs established, audit verify
- `src/sandy/agency.py` — mandatory Security gate, final re-check, capability grant hook, authority normalize
- `src/sandy/agents.py` — authorized agent principal registration
- `src/sandy/kernel.py` — `allow_privileged_authority=True`
- `tests/conftest.py` — same Agency flag
- `tests/test_security.py` — API signature updates
- `tests/test_security_hardening.py` — new adversarial suite
- `tests/test_agency_actions.py` — cancel message match
- `docs/SECURITY_PROTECTION_TRUST_REPORT.md` — this report

### 23. Test Results

```bash
.venv/bin/python -m pytest tests -q
# 321 passed
```

### 24. Launch Verification

```bash
.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

PASS.

### 25. Final Assessment

```text
Assessment: COMPLETE
```

All hardening criteria from the Phase 1 brief are implemented and adversarially verified: protected security administration, no caller-manufactured privileged principals, no self-grant, controlled agent registration, no capability wildcards, mandatory Security around Agency execution, action-bound approvals, final pre-executor re-check, retry/cancel/dry-run safety, executor-derived outcomes, fail-closed audit, tamper detection, restart persistence, green full suite, Kernel launch.

### 26. Remaining Risks

1. Process with filesystem write access can still edit SQLite offline (tamper evidence detects; does not prevent).
2. Code holding `AgencyService` with `allow_privileged_authority=True` can establish system authority for actions — acceptable for local Phase 1 Kernel, not a multi-tenant boundary.
3. No row-level memory/conversation ACL yet (single-user Phase 1).
4. No at-rest encryption for classified data.
