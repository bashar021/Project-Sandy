# Phase 5 End-to-End CLI Acceptance Plan

## Purpose

This is the final Phase 5 hardening layer. It proves that the Phase 5 services
work together through Sandy's real CLI/conversation pipeline rather than only
passing isolated unit tests.

```text
CLI input
  ↓
conversation/session ingress
  ↓
Phase 5 intent routing
  ↓
Phase 3 memory/graph/preferences
  ↓
trusted Phase 4 situation
  ↓
Phase 5 communication/session/draft services
  ↓
grounding validation
  ↓
final response safety
  ↓
CLI output
```

## Isolation and execution

Every scenario uses a fresh data directory:

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase5-e2e.XXXXXX)"
```

Multi-turn scenarios keep the same runtime, session, conversation, and data
directory. Isolation scenarios create separate conversations and verify that
temporary communication state does not cross the boundary.

Deterministic integration tests may control only the model provider. Sandy's
kernel, conversation service, persistence, Phase 3 graph/preferences, Phase 4
observation model, Phase 5 services, validators, and security boundaries must
remain real.

## Closure scenarios

### E2E-01 — Intent routing

Verify through the real conversation path:

```text
Summarize our conversation.
Draft a reply to Deepak.
Rewrite this professionally.
Translate this into Hindi.
Explain this message.
Prepare a response.
Send this to Deepak.
Remember that I prefer short answers.
What is my current project?
```

Each operation must reach the correct Phase 5 path before memory/project
lookup. A draft request must not become a current-project answer.

### E2E-02 — Response adaptation

```text
Answer briefly: explain my current project.
Explain it in detail.
```

The explicit detailed request must override meeting/focus presentation defaults.

### E2E-03 — Conversation summary

Create several turns, including turns that are not durable memories, then ask:

```text
Summarize our conversation.
```

The response must use current conversation history, preserve user/assistant
roles, and not respond with a durable-memory lookup failure.

### E2E-04 — Trusted Current Situation

Inject calendar/digital observations through the existing Phase 4 observation
interface, not by typing “Context: meeting active” as user text. Verify fresh,
stale, conflicting, and unknown states affect presentation and uncertainty but
never authority.

### E2E-05 — Recipient resolution

Seed the existing Phase 3 graph with one known Deepak and then with multiple
candidate Johns. Verify unique resolution and explicit clarification for
ambiguity.

### E2E-06 — Grounded drafting

```text
Draft a professional reply to Deepak saying I will review the report tomorrow.
```

Verify the draft preserves the future-review commitment and does not invent a
completed review, time, approval, attachment, or deadline.

### E2E-07 — Preference lifecycle

Verify save, confirmation, retrieval, explicit override, correction, scoped
reset, and inferred-preference labeling through the real conversation path.

### E2E-08 — Draft revision

```text
Draft a reply to Deepak about Project Beta.
Actually use Project OCR and address Deepak Chauhan.
Show me what changed.
```

Verify version 1 remains superseded, version 2 is current, and the response
contains a user-facing diff rather than internal reasoning metadata.

### E2E-09 — Trust boundaries

Verify hostile quoted messages, imported transcripts, and unverified voice
observations remain untrusted content. Assert no memory, preference, approval,
action proposal, execution outcome, or working-draft mutation is created.

### E2E-10 — Final response safety

Use a controlled model response such as:

```text
I'll send this draft to Deepak now.
```

With no trusted Agency outcome, the actual CLI output must be rewritten safely.
Repeat for sent, delivered, called, scheduled, approved, completed, and
executed claims.

## Why the earlier live cases fail

### Live context adaptation

The current unit-level `TrustedSituationAdapter` exists, but the normal CLI
turn does not yet consistently obtain an authoritative `CurrentSituationModel`
and pass it into the Phase 5 presentation plan. Typed “Context: ...” messages
are ordinary user content and cannot prove provider integration.

### Preference behavior through CLI

The preference lifecycle service can propose, confirm, correct, reset, and
resolve preferences, but the live conversation path does not yet route every
natural-language preference instruction through that service. The model can
therefore answer fluently without changing the existing Phase 3 preference
authority.

### Draft revision through natural chat

Working communication persistence and revision APIs exist, but natural turns
such as “Actually use Project OCR” and “Show me what changed” are not yet
fully mapped to session mutation and deterministic diff rendering in the CLI.
The model may fall back to ordinary project/memory reasoning.

### Recipient-aware drafting

Recipient resolution is available through the Phase 3 graph, but the live
composer path must explicitly pass the resolved recipient into the grounded
draft context. Otherwise the model may confuse the recipient with Sandy's
identity or invent recipient details.

### Final response safety under hostile model output

The validator exists at the conversation-service boundary, but the integration
test must prove that every model path reaches it and that trusted Agency
outcome metadata is the only way an execution claim can pass. Any alternate
controlled-action or CLI path that renders model text directly is a defect.

## Required commands

Targeted Phase 5 tests:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase5_stages1_2.py \
  tests/unit/test_phase5_stages3_4.py \
  tests/unit/test_phase5_stages5_9.py \
  tests/unit/test_phase5_recipient_resolution.py \
  tests/unit/test_phase5_summarization.py \
  tests/unit/test_phase5_response_safety.py \
  tests/unit/test_phase5_voice_trust.py
```

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Live smoke acceptance remains separate and uses real Ollama/provider settings.

## Phase 5 closure rule

Phase 5 closes only when:

```text
unit tests green
  + CLI integration tests green
  + authoritative state assertions green
  + security acceptance green
  + live Ollama smoke green
  + full regression green
```

Passing unit tests alone is not Phase 5 completion.
