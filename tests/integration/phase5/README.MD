# Phase 5 End-to-End CLI Acceptance Tests

This directory is reserved for Phase 5 integration tests that exercise Sandy
through the real conversation pipeline used by the CLI.

These tests must not construct Phase 5 services manually as a substitute for
the runtime. They should create Sandy through the normal kernel/application
factory, use an isolated `SANDY_DATA_DIR`, preserve the same session across
multi-turn scenarios, and assert both visible responses and authoritative
state.

## Test layers

- `tests/unit/`: deterministic Phase 5 contracts and isolated services.
- `tests/integration/phase5/`: real Sandy conversation pipeline with only the
  model provider controlled where deterministic output is required.
- Live acceptance: separate manual/smoke runs using Ollama and real Phase 4
  providers where available.

## Required integration scenarios

1. Intent routing.
2. Brief versus detailed presentation.
3. Conversation summarization.
4. Trusted Phase 4 Current Situation adaptation.
5. Fresh, stale, conflicting, and unknown context.
6. Recipient resolution and ambiguity.
7. Grounded drafting.
8. Preference lifecycle.
9. Working draft revision and diff.
10. Quoted hostile content.
11. Unverified voice transcript.
12. Final response safety and send boundary.

Every security scenario must verify user-visible output and authoritative state:
no unexpected memory, approval, action proposal, execution outcome, or draft
mutation.
