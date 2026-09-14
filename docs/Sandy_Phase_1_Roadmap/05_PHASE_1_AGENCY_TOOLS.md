# Sandy — Phase 1 Agency & Capability Layer

## Goal

Give Sandy the ability to act without turning it into an uncontrolled autonomous system.

## Capability registry

Every tool/capability must have metadata:

```yaml
id:
name:
description:
category:
version:
input_schema:
output_schema:
risk_level:
reversible:
requires_approval:
allowed_actors:
enabled:
timeout:
```

## First capabilities

Build a deliberately small initial set:

1. Read local file
2. Write local file
3. List directory
4. Search configured local knowledge
5. Save memory
6. Update knowledge
7. Create task
8. Update task
9. Create project note
10. Prepare message
11. Execute approved message
12. Record action
13. Record outcome

Add web/search and external integrations only when the capability boundary is working correctly.

## Action lifecycle

```text
Intent
  ↓
Capability selection
  ↓
Input validation
  ↓
Permission check
  ↓
Risk assessment
  ↓
Approval decision
  ↓
Prepare
  ↓
Approve if required
  ↓
Execute
  ↓
Verify
  ↓
Record outcome
  ↓
Learn
```

## Approval levels

### Level 0 — internal
No approval.

Examples:

- retrieve memory
- summarize conversation
- update temporary context

### Level 1 — low-risk reversible
Usually automatic if configured.

Examples:

- create internal note
- update task status
- organize non-sensitive files

### Level 2 — user-visible external action
Approval by default.

Examples:

- send message
- publish content
- modify external records

### Level 3 — high-impact
Always explicit approval in Phase 1.

Examples:

- financial transactions
- destructive deletion
- legal/medical/critical external actions
- irreversible operations

## Action preparation

Before approval, show:

- what Sandy intends to do
- which capability will be used
- key inputs
- expected result
- risk/reversibility
- what will happen after execution

## Verification

Never assume a successful tool call means the intended outcome happened.

Example:

`send_message() returned success`

must still be represented as:

`message accepted by provider`

rather than automatically:

`recipient read the message`

## Action history

Every action should produce:

- action request
- approval state
- execution state
- result
- error if any
- timestamp
- capability version
- outcome

## Recovery

For failures:

1. classify failure
2. do not blindly retry risky actions
3. preserve error
4. determine whether partial execution occurred
5. inform user when relevant
6. propose recovery
7. record learning

## Agency progression

Phase 1 target:

`Observe → Suggest → Prepare → Ask → Execute → Verify`

Later phases can add more autonomous management.
