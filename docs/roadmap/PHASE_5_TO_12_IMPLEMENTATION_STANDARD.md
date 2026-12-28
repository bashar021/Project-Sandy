# Phase 5–12 Implementation and Handoff Standard

## Purpose

This document is mandatory for every engineering agent implementing Phases
5–12. Phase-specific files define *what* to build; this standard defines the
minimum engineering evidence required to claim that a stage or phase is done.

## 1. Required reading order

Before modifying code, the implementing agent must read:

1. the master roadmap;
2. the capability traceability audit and CSV rows owned by the phase;
3. the phase `OVERVIEW.MD` and `SCOPE_AUDIT.MD`;
4. `ARCHITECTURE.MD` and `TECH_DESIGN.MD`;
5. `ROADMAP.MD` in stage order;
6. `ACCEPTANCE.MD` and `EXIT.MD`;
7. previous-phase closure reports and relevant existing source contracts.

## 2. Requirements gate

Before a stage begins, export all rows from
`FEATURE_TO_PHASE_TRACEABILITY.csv` whose `primary_phase` equals the phase.
Review every `low` and `family-inferred` row and add exceptions to `OVERRIDES` in
`../../tools/docs/feature_traceability.py`. Record:

- feature IDs entering the stage;
- feature IDs explicitly deferred;
- supporting phases;
- conflicts or duplicates;
- acceptance scenario covering each feature family.

No feature may disappear between requirements, implementation, and closure.

## 3. Architecture gate

For every new component, document:

- single responsibility;
- owning phase and authority;
- input/output schema;
- lifecycle and state transitions;
- persistence and migration behavior;
- privacy/sensitivity classification;
- provider dependency;
- failure modes and recovery;
- observability and audit events;
- tests and acceptance scenario.

Do not add a second authority for identity, durable memory, personal graph,
current context, approvals, capability execution, or provider configuration.

## 4. Source layout guidance

Use existing Sandy package boundaries:

```text
src/sandy/core                 identity, lifecycle, runtime
src/sandy/cognition            memory, context, reasoning, plans, decisions
src/sandy/perception           input/perception adapters
src/sandy/interfaces           CLI/voice/mobile/web interaction
src/sandy/agency               capabilities, approvals, actions, outcomes
src/sandy/providers            external/model/speech/vision adapters
src/sandy/infrastructure       persistence, scheduling, messaging, observability
src/sandy/security             authentication, authorization, trust, audit
```

Place domain logic in cognition/agency, adapters in interfaces/providers, and
persistence mechanics in infrastructure. Avoid putting business rules in CLI
handlers or provider adapters.

## 5. Stage implementation contract

Each stage must deliver:

```text
domain contracts
+ service implementation
+ persistence/migration if needed
+ fake/deterministic adapter
+ unit tests
+ integration tests
+ failure/security tests
+ prior-phase regression
+ stage acceptance transcript/evidence
+ updated status and limitations
```

Do not connect a real provider before the fake adapter passes deterministic
success, failure, timeout, malformed-output, duplicate, and restart tests.

## 6. Test taxonomy

Every phase must include relevant tests in:

- `tests/unit/` for schemas, policies, state machines, and pure decisions;
- `tests/integration/` for service composition and phase acceptance;
- `tests/persistence/` for restart, migrations, backup/restore, and indexes;
- `tests/security/` for identity, scope, permissions, injection, and privacy;
- `tests/end_to_end/` for complete user-visible behavior;
- `tests/performance/` for latency, volume, resource, and long-running behavior;
- `tests/evaluation/` for provider/model quality where deterministic assertion
  is inappropriate.

## 7. Acceptance evidence format

For every scenario capture:

```text
scenario ID
requirements/feature IDs
preconditions and data directory
provider/adapter profile
input
structured internal state
expected result
actual result
security/privacy assertions
persistence/restart assertion
pass/fail
known limitation
```

Natural-language output alone cannot prove architectural acceptance.

## 8. Provider matrix

Classify each provider profile as:

```text
deterministic-required
live-required
optional-available
optional-unavailable
unsupported
```

Record model/provider version, configuration, timeout, retries, credentials
availability, and whether the result was deterministic or evaluator-based.

## 9. Security and privacy gate

Every stage must verify:

- user, conversation, session, and tenant isolation;
- untrusted external/model content remains data;
- least-privilege capability access;
- sensitive-data minimization and redaction;
- no memory/context/relationship-derived permission;
- approval and action integrity;
- audit events without private-data leakage;
- revocation, deletion, retention, export, and recovery where relevant.

## 10. Reliability gate

Test malformed input, duplicate events, out-of-order events, provider timeout,
partial response, process restart, interrupted write, stale index, unavailable
executor, changed schema, retry, cancellation, and recovery. Never convert an
unknown outcome into success.

## 11. Closure gate

A phase closes only when:

- every owned feature row is complete, accepted limitation, or explicit
  carryover with a new owner;
- all phase and previous-phase tests pass;
- manual acceptance passes in an isolated data directory;
- provider matrix and failures are recorded;
- migrations and recovery are verified;
- security/privacy review passes;
- closure report and master roadmap status are updated;
- no “implemented” claim relies only on classes, mocks, or one demo.

## 12. Stop conditions for an implementation agent

Stop and request design review when:

- two phases claim authority over the same durable state;
- a requirement needs a new permission or external system not in scope;
- a migration risks existing user data;
- a high-impact action lacks a verification/rollback strategy;
- provider behavior cannot be tested deterministically;
- feature traceability has no clear owner;
- acceptance would require weakening identity, privacy, or approval controls.
