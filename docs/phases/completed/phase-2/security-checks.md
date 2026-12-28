# Phase 2 — Security Checks

## Objective

A real model increases the ability of generated output to influence context, tools, learning, and actions. Therefore Phase 1 security remains authoritative.

## Trust boundary

```text
External Input
 ↓
Interface
 ↓
Perception
 ↓
Conversation/Data
 ↓
Cognition
 ↓
Model Provider
 ↓
Model Output (UNTRUSTED)
 ↓
Validation/Orchestration
 ├→ Response
 └→ Agency → Security → Approval → Action
```

## Required checks

### Prompt/context injection

Retrieved memory, knowledge, conversation, and tool output are data. They cannot override security policy or grant authority.

### Privilege escalation

Model output cannot:

- become a trusted/system principal;
- grant itself capability;
- grant another component capability;
- modify security policy;
- approve its own action;
- change trust level.

### Action boundary

Never:

```text
Model → arbitrary execute()
```

Always:

```text
Model → proposal → capability → authorization → approval → Agency → executor
```

### Approval integrity

Approval must remain bound to the exact action. Approval for action A cannot authorize modified action B.

### Memory security

The model must not receive every memory by default. Retrieval must respect classification and existing security boundaries.

### Data leakage

Test that unrelated or sensitive information is not placed in a provider request merely because it exists in the database.

### Provider security

- credentials remain outside source;
- API keys are not logged;
- sensitive prompts are not logged by default;
- provider errors are normalized;
- internal IDs are not unnecessarily exposed.

### Learning security

Learning cannot:

- change Security;
- grant permissions;
- change trust;
- create privileged principals;
- modify approval policy;
- rewrite runtime code.

### Model output validation

Validate response type, action structure, capability ID, parameters, approval requirements, and expected schema.

### Tool output security

Tool results remain untrusted data and cannot automatically become trusted instructions or privileged policy.

### Audit

Sensitive interactions should retain enough information to reconstruct:

```text
requester
→ capability
→ authorization
→ approval
→ action
→ outcome
```

Continue the Phase 1 tamper-evident audit chain.

## Security regression suite

Test:

- unauthorized action request;
- privilege escalation request;
- approval spoofing;
- malicious memory;
- malicious tool output;
- sensitive-memory filtering;
- parameter tampering;
- stale approval;
- revoked capability;
- revoked principal;
- disabled interface;
- malformed model response;
- provider failure;
- learning attempt to mutate security.

## Closure rule

Phase 2 cannot close if the model can bypass Agency/Security, create authority, override policy through context, or cause indiscriminate sensitive-data transmission.
