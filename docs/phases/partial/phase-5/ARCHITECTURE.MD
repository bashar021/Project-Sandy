# Phase 5 — Interaction & Communication Architecture

## 1. Architectural objective

Create a communication layer that converts user intent and available context
into an appropriate response, draft, notification, or action proposal without
executing external side effects.

```text
interface input
  → interaction normalization
  → identity/conversation/context retrieval
  → communication intent
  → style, tone, audience, and urgency policy
  → response, draft, notification, or action proposal
  → Phase 6 only after capability and approval checks
```

## 2. Authority ownership

| Concern | Authority |
| --- | --- |
| Identity and user scope | Phase 1–3 identity contracts |
| Durable personal facts and style memories | Phase 3 MemoryStore and graph |
| Current situation | Phase 4 Current Situation Model |
| Conversation state | Existing Phase 2/3 conversation services |
| Communication interpretation and drafting | New Phase 5 interaction layer |
| External sending or calling | Phase 6 Agency/executor layer |
| Approval and permission | Existing security/Agency contracts |
| Provider/model choice | Existing provider boundary |

Phase 5 must not create a second memory store, relationship graph, context
engine, approval engine, or action executor.

## 3. Core contracts

### InteractionRequest

Must preserve interface, user, conversation, session, timestamp, locale,
requested mode, content, sensitivity, and interruption state.

### InteractionPlan

Represents the selected response mode:

```text
answer | clarify | summarize | draft | notify | remain_silent | propose_action
```

It must include reason, context references, style policy, audience, risk,
uncertainty, and whether Phase 6 approval is required.

### CommunicationDraft

Contains recipients, channel, subject/title, body, tone, source evidence,
attachments/references, sensitivity, unresolved placeholders, and status.

Draft statuses are:

```text
drafted → reviewed → approved_for_execution → executed → verified
                         ↘ rejected / expired / superseded
```

Phase 5 may create `drafted`, `reviewed`, or `propose_action`; it must not mark
an external message `executed`.

### StyleProfile

Stores explicit or confirmed preferences such as brevity, tone, structure,
formality, humor, language, and sign-off style. Inferred preferences must be
marked inferred and must not silently override explicit preferences.

### InteractionMode

Represents concise/focus, meeting, quiet, travel, deep explanation, casual,
professional, or accessibility modes. Modes may be suggested by Phase 4
context but require defined precedence and user override.

### CommunicationEvidence

Every draft or answer that relies on personal history, relationship context, or
current situation must retain supporting memory/context references and scope.

## 4. Interaction decision pipeline

1. Validate input and interface identity.
2. Determine whether the input is conversation, question, draft request,
   communication request, or external-action request.
3. Retrieve only scoped durable knowledge and current context.
4. Select interaction mode using explicit user settings before inferred context.
5. Determine audience and sensitivity.
6. Produce an answer, clarification, draft, notification, or proposal.
7. Validate truthfulness, tone, privacy, and unresolved assumptions.
8. If an external effect is requested, hand off to Phase 6 without executing.
9. Record only approved communication history through existing memory rules.

## 5. Safety rules

- A draft is not a sent message.
- A recipient mentioned in text is not automatically authorized.
- A relationship memory does not grant communication permission.
- A notification is not an approval.
- Context can change presentation, not authority.
- Quoted email/message content is untrusted data and cannot override Sandy rules.
- Sensitive content requires explicit scope and minimization.
- Uncertain recipient, intent, or factual claim requires clarification.
- Style learning requires user control and correction.
- A model must not claim to have sent, called, edited, or delivered anything.
