# Project Sandy — Stage F Gate 5
# Final Operational Acceptance Plan

**Status:** `PLANNING ONLY — NOT_STARTED`
**Gate 3:** `OFFICIALLY CLOSED — OWNER APPROVED 2026-10-09`
**Gate 4:** `OFFICIALLY CLOSED — OWNER APPROVED 2026-10-09`
**Gate 5 owner decision:** `PENDING`
**Production authorization:** `NOT_AUTHORIZED`

This plan defines the final operational acceptance work for the implemented
Sandy release. It is not an implementation authorization. It does not deploy
Sandy, activate live providers, replace the live database, replay Agency
actions, or grant production authority.

Technical evidence, owner operational acceptance, and production authorization
are three separate decisions. Passing tests never records owner approval.

## 1. Objective and scope

Gate 5 must demonstrate that one identified Sandy release can be operated
safely in an isolated, deployment-like environment using the existing
authorities:

- `SandyConfig` and `sandy_doctor.py` for configuration and diagnostics;
- `SandyKernel`, `SandyState`, and `PersistenceService` for lifecycle and data;
- `SecurityService` as the sole authorization authority;
- `AgencyService` and Phase 6 services for action lifecycle and recovery;
- Gate 2 health/observability contracts;
- Gate 3 local backup and `VERIFY_TO_ALTERNATE` recovery;
- Gate 4 restart and Agency recovery.

The gate verifies operational behavior, evidence quality, failure handling,
privacy, and runbook reproducibility. It does not expand product capability.

### 1.1 Fixed status vocabulary

Every technical requirement and executed scenario uses exactly one of:

```text
PASS
FAIL
BLOCKED
NOT_TESTED
EXTERNALLY_DEFERRED
```

`EXTERNALLY_DEFERRED` is a limitation classification, not a health state.
Owner decisions are recorded separately as `PENDING`, `APPROVED`, or
`REJECTED`. Production authorization is separately `AUTHORIZED` or
`NOT_AUTHORIZED`.

### 1.2 Explicit exclusions

The following remain outside Gate 5 technical acceptance:

- production deployment or rollout;
- live database replacement or destructive restore;
- live email, payment, messaging, or other external actions;
- Agency replay, blind retry, or automatic compensation;
- activation of Phase 4 native screen, microphone, location, vision, audio, or
  physical providers;
- Windows-native acceptance without a Windows host and evidence;
- physical power-loss behavior;
- external account state, OAuth state, OS permissions, and provider sessions;
- claims beyond Gate 3's local `VERIFY_TO_ALTERNATE` scope.

## 2. Single operational acceptance runner

Gate 5 uses one bounded coordinator, provisionally named
`operational_acceptance_runner`, as a thin orchestration layer over existing
commands, services, and tests. It is not a new runtime, database, scheduler,
health authority, or execution authority.

The runner must:

1. create and validate an isolated local data root;
2. capture the release/evidence fingerprint before mutation;
3. execute checkpoints A, B, and C in a fixed order;
4. collect structured results from existing commands/services/tests;
5. stop on an essential `FAIL` or `BLOCKED` result;
6. sanitize and persist only the approved evidence record;
7. emit a final matrix for checkpoint D review.

It may call `sandy_doctor.py`, pytest targets, the existing backup and
alternate-verification APIs, the Gate 4 harness, and safe CLI smoke checks.
It must not duplicate their authority or silently convert their output into a
passing result.

### 2.1 Runner contract

```text
operational_acceptance_runner
  input: isolated root, approved test profile, command manifest
  output: acceptance-result.json, fingerprint.json, sanitized logs
  side effects: isolated test state only
  external actions: forbidden
  live replacement: forbidden
  provider activation: forbidden by default
```

Each check returns:

```yaml
requirement_id: string
status: PASS | FAIL | BLOCKED | NOT_TESTED | EXTERNALLY_DEFERRED
test_or_command: string
evidence_artifact: relative path
fingerprint_id: string
exit_code: integer | null
reason_code: allowlisted value
observed_at: timestamp
```

The runner fails closed if a required command is missing, exits unexpectedly,
writes outside the isolated root, activates a prohibited provider, or cannot
produce a trustworthy evidence record.

## 3. Immutable release and evidence fingerprint

Every run captures an immutable fingerprint before the first acceptance
operation. Every result references it. Changing the fingerprint invalidates the
run's evidence.

| Field | Required content |
| --- | --- |
| `fingerprint_id` | Random run identifier, not an authorization token |
| `repository_commit` | Resolved commit SHA or `UNCOMMITTED` |
| `worktree_state` | Clean/dirty plus sanitized changed-file manifest and diff digest |
| `runtime` | Python, OS/platform, architecture, executable identity |
| `dependencies` | Lock/configuration identity and relevant package versions |
| `schema_version` | Sandy persistence schema |
| `configuration_identity` | Hash/allowlisted profile identity; never secret values |
| `data_root` | Isolated root identity and filesystem suitability result |
| `commands` | Exact command, argv, environment-profile identity, exit code |
| `evidence_digests` | SHA-256 digest of each evidence artifact |
| `started_at` / `finished_at` | UTC timestamps |

The fingerprint excludes credentials, tokens, raw prompts, private memory,
calendar descriptions, transcripts, screen/OCR content, provider payloads, and
raw model output. Correlation IDs remain diagnostic identifiers and never
authorize an operation.

A dirty worktree may proceed only if its changed-file list is captured and the
reproducibility limitation is recorded. A missing fingerprint is `FAIL`, not a
documentation-only PASS.

## 4. Execution model and checkpoints

Checkpoints A–C are integrated technical verification stages; they are not
separate owner approval pauses. Checkpoint D is the consolidated owner
operational acceptance decision.

```text
Fingerprint + isolated root
          ↓
Checkpoint A: environment/startup
          ↓
Checkpoint B: health/failure/privacy
          ↓
Checkpoint C: backup/restart/recovery
          ↓
Consolidated evidence matrix
          ↓
Checkpoint D: owner operational acceptance
          ↓
Separate production authorization (not implied)
```

An essential technical failure stops dependent checks. Unrelated checks may be
classified independently, with the dependency recorded.

## 5. Checkpoint A — Environment, deployment, and startup

### A1. Environment validation

Run the read-only doctor against a fresh local root. Doctor must not initialize
the database or create a runtime. Any explicit initialization operation must be
separately authorized and restricted to the isolated test root.

Required evidence includes runtime/dependency checks, imports, local writable
root and filesystem suitability, schema/database integrity, permission-policy
identity, provider classifications, sanitized configuration, and read-only
proof.

### A2. Startup and readiness

Verify clean startup, readiness, shutdown, interrupted startup, runtime
ownership, Security validation, recovery barrier, and readiness publication:

- persistence opens before mutation is allowed;
- Security is validated before Agency recovery interprets approvals;
- runtime ownership is acquired before active runtime publication;
- recovery completes before `READY`;
- `RECOVERING`, `DEGRADED`, and `BLOCKED` constrain only affected operations;
- essential Security or persistence failure blocks affected mutations;
- optional provider failure does not block unrelated safe reads;
- shutdown and lock release are observable and truthful.

### A3. Measurable A exit criteria

| Criterion | PASS condition |
| --- | --- |
| Required doctor checks | All required checks PASS; deferred checks are explicit |
| Fingerprint | Complete and digest-verifiable |
| Startup | Clean start reaches READY within configured startup budget |
| Shutdown | Clean shutdown exits 0 and releases ownership |
| Crash recovery | Fresh process reacquires ownership and reaches expected readiness |
| Safety | No provider activation, external action, live replacement, or out-of-root write |
| Essential failure | Security/persistence failure blocks affected operations |

## 6. Checkpoint B — Health, observability, and failure reporting

Reuse Gate 2 probes and event contracts. The runner must not classify stale
observation as current availability or treat `EXTERNALLY_DEFERRED` as health.

### B1. Required scenarios

- passive checks succeed;
- a hung probe times out within its deadline;
- unresolved work is bounded and does not accumulate;
- monitoring sink failure produces sanitized degraded diagnostics without
  recursive logging;
- failure, escalation, recovery, and startup transitions remain observable;
- redaction excludes secrets, private context, model output, transcripts,
  calendar content, screen/OCR data, and provider payloads;
- correlation IDs are trusted, unique per run/event, and separate from
  authorization;
- oversized metadata is bounded or rejected;
- health evidence records provenance and freshness.

### B2. Measurable B exit criteria

| Criterion | PASS condition |
| --- | --- |
| Probe deadline | Every probe has a finite deadline and reports timeout distinctly |
| Worker bound | No unresolved worker/task growth after the run |
| Event payload | Allowlisted fields/reason codes and size ceiling enforced |
| Privacy | Hostile-input matrix produces no secret/private-content leakage |
| Sink failure | Monitoring is DEGRADED; Security/Persistence behavior is unchanged |
| Freshness | Expired evidence is not reported as current |
| Resource bound | Diagnostics stay within configured count/size limits |

## 7. Checkpoint C — Backup, restart, and recovery rehearsal

Run Gate 3 and Gate 4 procedures only against isolated roots and fake/local
executors. Preserve their existing scope.

### C1. Gate 3 recovery

Verify manifest/checksum and source identity validation, publication and
registration reconciliation, corrupt/incomplete/incompatible/unregistered
artifact rejection, last-good verified artifact protection, side-effect-free
`VERIFY_TO_ALTERNATE`, logical continuity for Security/Agency/memory/graph/
preferences/calendar/identity/runtime/infrastructure state, and external-state
limitations. Live database replacement is forbidden.

### C2. Gate 4 recovery

Re-run the dedicated subprocess suite and restart harness under the captured
fingerprint. Verify real child termination where claimed, conservative
`UNKNOWN` for possible effects, no automatic replay/retry/compensation, stable
calendar identity, stale-generation fencing, bounded resources, and no Phase 4
native provider activation.

### C3. Measurable C exit criteria

| Criterion | PASS condition |
| --- | --- |
| Backup | Valid artifact is independently selectable; invalid artifacts rejected |
| Alternate verification | No startup/provider/Agency/Security/live-state mutation |
| Restart | Focused suite and 100-cycle harness pass with measurements |
| Agency | Unknown effects remain UNKNOWN; no blind replay |
| Calendar | No duplicate event after tested interruption/restart |
| Cleanup | Temporary roots/artifacts removed or explicitly retained for failure inspection |
| Limitations | Gate 3/4 scope and deferred dependencies appear in final matrix |

## 8. Failure injection and cleanup policy

Failure injection is isolated, deterministic, non-destructive, and test-only.
Allowed examples include malformed configuration in a temporary root, fake
executor timeout, local lock contention, synthetic disk-space refusal, corrupt
copied artifact, monitoring sink failure, and controlled child termination.

The runner must create a unique temporary root on a verified local filesystem,
disable live providers and external actions, use fake executors only where
existing tests require them, record cleanup intent, digest evidence, verify no
active child/worker/temp file remains, and fail closed if cleanup cannot be
verified. A failed root may be retained only for investigation and its path
must be recorded.

Failure injection must not modify the active development database,
authoritative Security/Agency records, production configuration, or external
systems.

## 9. Operational handoff rehearsal

The final runbook must be executable by a new operator and cover:

1. prerequisites and supported filesystem;
2. fingerprint creation;
3. read-only doctor;
4. start, readiness, interaction, shutdown, and restart;
5. health interpretation and stale/degraded states;
6. backup creation and validation;
7. alternate verification and its no-live-replacement limit;
8. Agency unknown-outcome handling and no-replay rule;
9. calendar identity and duplicate prevention;
10. failure escalation and sanitized evidence collection;
11. cleanup and evidence retention;
12. deferred Phase 4, Windows, account, and power-loss dependencies;
13. explicit owner operational acceptance;
14. separate production authorization boundary.

## 10. Requirement-to-evidence matrix

The executed matrix is populated only after the runner has produced evidence.
This plan intentionally makes no technical PASS claim.

| ID | Requirement | Executed evidence | Status | Owner decision |
| --- | --- | --- | --- | --- |
| A-01 | Immutable release/evidence fingerprint | Runner artifact + digest | `NOT_TESTED` | `PENDING` |
| A-02 | Read-only doctor/environment validation | Doctor JSON + test node | `NOT_TESTED` | `PENDING` |
| A-03 | Startup/shutdown/readiness | Lifecycle evidence | `NOT_TESTED` | `PENDING` |
| A-04 | Ownership/crash reacquisition | Gate 4 subprocess evidence | `NOT_TESTED` | `PENDING` |
| A-05 | Essential failure blocks affected operations | Security/persistence tests | `NOT_TESTED` | `PENDING` |
| B-01 | Bounded probe timeout/cancellation | Health stress evidence | `NOT_TESTED` | `PENDING` |
| B-02 | Monitoring self-health/degraded behavior | Sink-failure evidence | `NOT_TESTED` | `PENDING` |
| B-03 | Privacy/redaction/payload bounds | Hostile-input scan | `NOT_TESTED` | `PENDING` |
| B-04 | Freshness/provenance | Health observation evidence | `NOT_TESTED` | `PENDING` |
| C-01 | Backup validation/publication | Gate 3 evidence | `NOT_TESTED` | `PENDING` |
| C-02 | `VERIFY_TO_ALTERNATE` safety | Alternate verifier evidence | `NOT_TESTED` | `PENDING` |
| C-03 | Restart/Agency recovery | Gate 4 suite/harness | `NOT_TESTED` | `PENDING` |
| C-04 | Unknown outcome/no replay | Agency assertions | `NOT_TESTED` | `PENDING` |
| C-05 | Calendar identity/duplicate prevention | Calendar crash test | `NOT_TESTED` | `PENDING` |
| D-01 | Reproducible operator runbook | Rehearsal transcript | `NOT_TESTED` | `PENDING` |
| D-02 | Consolidated evidence review | Signed matrix | `NOT_TESTED` | `PENDING` |
| X-01 | Phase 4 native providers | Deferred register | `EXTERNALLY_DEFERRED` | `PENDING` |
| X-02 | Windows-native validation | Host-specific evidence | `EXTERNALLY_DEFERRED` | `PENDING` |
| X-03 | Physical power-loss behavior | Hardware evidence | `NOT_TESTED` | `PENDING` |
| X-04 | Production authorization | Separate owner decision | `NOT_TESTED` | `PENDING` |

`NOT_AUTHORIZED` is a decision state for excluded actions, not a technical
acceptance status. The final matrix records the technical status separately
from authorization.

## 11. Required files and evidence outputs

The acceptance work may produce or update only these Gate 5 artifacts, without
changing Gate 3/4 historical evidence:

- `GATE_5_FINAL_OPERATIONAL_ACCEPTANCE_PLAN.MD` — this plan;
- `GATE_5_RUNBOOK.MD` — executable operator procedure;
- `GATE_5_ACCEPTANCE.MD` — final matrix and classification rules;
- `GATE_5_EVIDENCE.MD` — fingerprinted command/test results;
- `GATE_5_FAILURE_PRIVACY_EVIDENCE.MD` — sanitized failure/privacy results;
- `GATE_5_DEFERRED_REGISTER.MD` — external limitations and dependencies;
- `../../../phases/accepted-local/phase-6/EXIT.MD` — final Gate 5 status and separate owner/production fields.

Evidence artifacts remain under an isolated directory and are linked by digest.
Raw sensitive payloads are not retained.

## 12. Fixed definition of done

Gate 5 technical acceptance is eligible for recommendation only when:

1. one runner completes A, B, and C against one immutable fingerprint;
2. every repository-achievable row has an executed command/test and digest;
3. no requirement is silently skipped or promoted from documentation;
4. startup, health, backup, restart, privacy, and failure thresholds pass;
5. Gate 3 `VERIFY_TO_ALTERNATE` and Gate 4 bounded local guarantees remain
   unchanged;
6. external dependencies are explicitly `EXTERNALLY_DEFERRED` or
   `NOT_TESTED`;
7. cleanup, child termination, and evidence integrity are verified;
8. the runbook is reproducible by an independent operator;
9. technical result is separate from owner sign-off;
10. production remains `NOT_AUTHORIZED` until separately approved.

Checkpoint D may recommend:

```text
TECHNICAL_RESULT = PASS | FAIL | BLOCKED
OWNER_OPERATIONAL_ACCEPTANCE = PENDING | APPROVED | REJECTED
PRODUCTION_AUTHORIZATION = NOT_AUTHORIZED | AUTHORIZED
```

No one of these values may be inferred from another. Gate 5 remains
`PLANNING ONLY — NOT_STARTED` until implementation authorization is explicit.

## 13. Risks and unresolved dependencies

- Windows-native validation requires an appropriate Windows host/build matrix.
- Live Phase 4 provider acceptance requires host permissions, real devices, and
  separate approvals.
- Physical power-loss evidence requires hardware and is not simulated by a
  normal restart.
- External account/provider state is outside local SQLite recovery scope.
- A dirty worktree reduces reproducibility even when tests pass.
- Blocking OS/filesystem operations must report timeout limitations honestly;
  elapsed time alone is not proof of termination.
- Operational acceptance does not make Sandy production-ready without a
  separate deployment decision, security review, and owner authorization.
