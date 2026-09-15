# Security / Protection / Trust — Phase 1

## 1. Layer

Security / Protection / Trust — Phase 1

## 2. Security objective

Establish a **local, default-deny security control plane** for Project Sandy so that no subsystem can silently exceed its authority. Phase 1 protects identity, conversations, memory, knowledge, context, goals/values/motivations, personality/relationships, plans/decisions/predictions, capabilities, actions/approvals, agents, learning signals, interface/session data, audit history, configuration, secrets, and persistent SQLite state.

Security sits **around** Agency — it does not replace Agency as the execution boundary.

## 3. Threat model

Phase-1 local threats addressed (not claimed eliminated):

| Threat | Mitigation |
| --- | --- |
| Malicious / accidental user input | Untrusted until validated; metadata privilege claims stripped |
| Prompt / instruction injection | Conversation text cannot redefine policy, principals, trust, or approvals |
| Unauthorized component access | Explicit grants; default deny |
| Compromised / buggy agent | Agent principals + capability allowlists; no self-approval; no trust escalation |
| Malicious capability request | Unknown / disabled capabilities denied |
| Unauthorized action execution | Security authz rechecked immediately before `execute_action` |
| Approval spoofing | Explicit Agency approval records only; model text ≠ approval |
| Stale / mismatched approval | Approval must bind to the same `action_id` |
| Privilege escalation | System-only for policy/permission/trust changes |
| Learning-based escalation | Learning cannot apply to security/policy/permissions |
| Sensitive-data leakage | Redaction of secret-like patterns in audit reasons |
| Audit tampering | Append-only events + hash-chain tamper evidence |
| Database corruption / bad migration | Additive schema; foreign keys; parameterized SQL |
| Configuration mistakes | Conservative defaults; no bypass flags |
| Restart / reset security loss | Principals, policy, grants, revoked state, events persist |

## 4. Security boundaries

```text
External Input  →  Interface trust boundary  →  Perception/Conversation (data)
                                                      ↓
Identity (who Sandy is)  ≠  Principal (who is requesting)
                                                      ↓
Trust level  ≠  Permission  ≠  Capability  ≠  Approval  ≠  Action
                                                      ↓
Security authorize  →  Agency permission/approval  →  Executor  →  Outcome
                                                      ↓
Security audit (decisions)  +  Agency action_events (lifecycle)
```

Additional isolation rules:

- Personality / reasoning / planning / memory / knowledge / goals / relationships **never** authorize.
- Generated text is never approval or policy.
- Agents never inherit user/system authority automatically.

## 5. Principals

Supported Phase-1 types: `user`, `sandy`, `system`, `agent`, `interface`, `capability`.

Statuses: `active`, `disabled`, `revoked`.

Default principals seeded on initialize:

| ID | Type | Trust |
| --- | --- | --- |
| `user-primary` | user | standard |
| `sandy-primary` | sandy | trusted |
| `system-primary` | system | system |

Agent principals use `agent:{agent_id}` and are registered when agents are created.

## 6. Trust model

Bounded levels (not numeric scores):

| Level | Meaning |
| --- | --- |
| `untrusted` | No privileged operation |
| `external` | Input from an external interface |
| `standard` | Normal user-authorized interaction |
| `trusted` | Elevated local principal where policy allows |
| `system` | Internal system operations |

**Trust alone never authorizes dangerous actions.** Authorization always considers principal + operation + resource + policy + capability state + approval requirements.

## 7. Authorization model

```text
authorize(principal, operation, resource, context) → PermissionDecision
```

`PermissionDecision` includes: `allowed`, `reason`, `policy_id`, `policy_version`, `principal_id`, `operation`, `resource`, `requires_approval`, `created_at`.

Operations include: `read`, `write`, `create`, `update`, `delete`, `execute`, `approve`, `inspect`, `export`, `import`, `apply_learning`, `change_policy`, `change_permission`, `change_trust`.

Resources are typed (e.g. `memory`, `capability:test.echo`, `action:…`).

## 8. Default-deny behavior

If no explicit grant exists, the decision is **deny**.

Also denied: unknown principal/operation/resource; disabled/revoked principal; disabled capability; missing/mismatched approval; privilege-escalation ops by non-system; secret read/export by default; malformed requests; audit persistence failure on critical security writes (fail closed).

There are **no** `--disable-security` / `--allow-all` / env bypass flags.

## 9. Data classification

Levels: `public`, `internal`, `personal`, `sensitive`, `secret`.

Classification ≠ authorization. Defaults include:

| Resource | Classification |
| --- | --- |
| conversation / memory / knowledge / goal / plan / decision | personal |
| context / motivation / relationship / action / approval / learning / audit / configuration | sensitive |
| personality / prediction / capability / agent / interface | internal |
| secret | secret |

Sensitive patterns are redacted from audit reasons (`[REDACTED]`).

## 10. Agency integration

```text
Principal
   ↓
Security Authorization (capability execute grant + enabled check)
   ↓
Agency PermissionResult (existing)
   ↓
Approval policy + explicit approval (if required)
   ↓
Security recheck at execute_action (TOCTOU-aware)
   ↓
Registered executor only
   ↓
Outcome + Agency action_events
```

Agency remains the sole execution boundary. Security does not introduce shell/network/filesystem executors.

## 11. Agent restrictions

- Agents get allowlisted `execute` grants only for `allowed_capability_ids`.
- Agents cannot become `system` trust.
- Agents cannot self-approve high-risk actions.
- Agents cannot spawn agents, modify permissions, or escalate trust via task input.
- Delegation cannot increase authority (Phase 1 still rejects spawn / permission mutation).

## 12. Learning restrictions

Learning remains: experience → signal → review → accept → explicit apply.

Apply targets under `security` / `permission` / `policy` / `principal` / `trust` / `capability_enable` / `approval` are **denied**. Applying a signal does not grant permissions, change trust, enable capabilities, or mutate policy.

## 13. Audit

Separate from Agency `action_events`:

- Table: `security_events`
- Event types include authorization allow/deny, principal lifecycle, capability access, approval validate/reject, learning denials, security violations, audit verification failures
- Correlation IDs and action IDs linked where applicable
- Append-only through normal APIs (no update/delete helpers)
- Tamper evidence: SHA-256 hash chain over canonical JSON (`sort_keys=True`, stable separators) of event fields + previous hash
- `verify_audit_chain()` detects in-place row mutation

This is **tamper evidence**, not cryptographic immutability of SQLite.

## 14. Persistence

Tables: `security_principals`, `security_policies`, `security_permissions`, `security_events`.

Restart preserves principals (including disabled/revoked), policy version/`default_decision=deny`, grants, and audit chain. Failures do not silently reset to permissive defaults.

## 15. Failure behavior

Fail closed:

- Authorization uncertainty → deny
- Missing approval → deny
- Disabled capability at execution → deny
- Audit insert failure → `SecurityError` (deny path)

Errors avoid leaking secrets; audit stores redacted reasons.

## 16. Tests

| Item | Result |
| --- | --- |
| Baseline before Layer #13 | 230 passed |
| Final test count | **288** |
| Passed | **288** |
| Failed | **0** |
| Errors | **0** |
| Authorization (allow + deny) | covered |
| Privilege escalation | covered |
| Prompt injection scenarios | covered |
| Agency (approval, disable, stale authz, unknown/unregistered) | covered |
| Agent restrictions | covered |
| Learning restrictions | covered |
| Data access / secret / classification | covered |
| Audit chain + tampering | covered |
| Restart / two-process persistence | covered |
| Regression suite | 288 passed |

Critical scenarios 1–14 from the Phase-1 brief are covered in `tests/test_security.py`.

## 17. Kernel launch

```bash
.venv/bin/python -m src.sandy.kernel
```

```text
Sandy is starting...
Identity ID: sandy-primary
Version: 0.1.0
Environment: development
Data directory: .../data
```

PASS.

## 18. Database integrity

- Foreign keys enabled (`PRAGMA foreign_keys = 1`)
- Additive `CREATE TABLE IF NOT EXISTS` for security tables
- Parameterized SQL only
- Primary keys, uniqueness on permission grants, indexes on events
- Verified tables: `security_principals`, `security_policies`, `security_permissions`, `security_events`

## 19. Known limitations (deferred)

Not implemented in Phase 1 (by design):

- OAuth / SSO / LDAP / cloud IAM
- Multi-user remote authentication
- Network TLS / firewall / VPN
- Hardware security modules / biometric auth
- Cloud KMS / enterprise secrets management
- Encrypted distributed storage / remote attestation
- Formal verification / blockchain audit consensus
- Autonomous threat hunting or autonomous policy mutation
- Full encrypted backup/export platform (export remains an authorization + classification boundary)

Import/restore of privileged security state is deferred; imported data must not auto-establish system principals or approvals.

TOCTOU: authorization is rechecked immediately before execution, but Phase 1 does not claim perfect multi-writer atomicity beyond SQLite transactions used by the stores.

## 20. Assessment

```text
COMPLETE
```

for Phase 1 local Security / Protection / Trust scope: default-deny authorization, principals/trust separation, Agency/Agent/Learning/Interface boundaries, append-only tamper-evident security audit, restart persistence, fail-closed behavior, and comprehensive security tests with a green full regression suite.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 288 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

### Primary module

`src/sandy/security.py` — `SecurityService`, principals, policy, grants, `authorize` / `authorize_action_execution`, classification, redaction, hash-chained audit, inspection APIs.

Wired through Kernel into Agency, Agents, Learning, and Interaction.
