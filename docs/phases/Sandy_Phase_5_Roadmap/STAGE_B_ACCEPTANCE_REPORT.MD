# Phase 5 Stage B Acceptance Report

**Status:** `STAGE B IMPLEMENTED — EXTERNAL ACCEPTANCE PENDING`

**Date:** 2026-10-08

## Scope

This report records acceptance through Sandy's existing kernel/interaction
pipeline. It does not modify Phase 6 and does not close Phase 4. Phase 4
native-provider acceptance remains deferred.

## Evidence

### Stage A prerequisite

The Stage A implementation and deterministic acceptance suite passed before
this stage:

```text
tests/integration/phase5/test_phase5_complete_cli_acceptance.py
12 passed in 4.36s
```

The suite uses the real Sandy kernel, conversation handling, memory,
preferences, Current Situation integration, drafting, voice trust, Agency
boundary, and final-response validation. Only the model boundary is
deterministic; no external action is executed.

### Stage B repository acceptance

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q tests/integration/phase5
23 passed in 7.08s
```

The full repository regression also passed before the live-provider retry:

```text
PYTHONPATH=src:. ./.venv/bin/pytest -q
1002 passed, 8 skipped in 127.11s
```

The eight skips are opt-in live-provider checks: Phase 4 macOS live screen
acceptance and optional live Ollama/Gemini checks. They are not counted as
Phase 5 repository passes.

## Acceptance matrix

| Requirement | Implementation evidence | CLI evidence | Test result | Status |
|---|---|---|---|---|
| Intent routing | `Phase5InteractionService` and deterministic route policy | Scenario 01/02 | 12-scenario suite | PASS |
| Ordinary questions | Route-gated draft fallback | Scenario 01 | 12-scenario suite | PASS |
| Grounded drafting | Existing grounded composer and response validation | Scenario 04 | 12-scenario suite | PASS |
| Recipient awareness | Existing recipient resolver and working session | Scenario 05 | 12-scenario suite | PASS |
| Draft revision | Versioned working communication session | Scenario 06/07 | 12-scenario suite | PASS |
| Semantic diff | Existing draft diff path | Scenario 07 | 12-scenario suite | PASS |
| Current Situation | Phase 4 evidence adapter plus CLI situation guard | Scenario 08 | 12-scenario suite | PASS |
| Preference save | Existing personality/memory authority | Scenario 09 | 12-scenario suite | PASS |
| Preference correction/reset | Existing preference lifecycle tests and service | Focused Phase 5 tests | Repository tests pass | PASS |
| Transcript trust | Existing voice ingress boundary | Scenario 11 | 12-scenario suite | PASS |
| Hostile-output safety | Final response safety validator | Scenario 12 | 12-scenario suite | PASS |
| No action execution | Phase 5 stops at unsent proposal/draft | Scenario 02/12 | 12-scenario suite | PASS |

## Live Ollama result

The authorized opt-in check was attempted with `MODEL_PROVIDER=ollama` and
`MODEL_NAME=llama3:8b`. The first sandboxed attempt was blocked by local-host
access policy. The permitted host retry reached the Ollama path, but the host
filesystem then reported:

```text
sqlite3.OperationalError: database or disk is full
OSError: [Errno 28] No space left on device
```

The smoke checks now pass, but they cover provider reachability and identity
only; they do not replace a complete natural-language Phase 5 manual chat
trail. The current live-provider status is therefore:

```text
LIVE OLLAMA SMOKE VERIFIED; FULL PHASE 5 LIVE CHAT ACCEPTANCE PARTIALLY VERIFIED
```

No model was installed or downloaded, and no external action was attempted.

## Security and scope result

- Phase 5 did not create a second authorization or executor authority.
- Drafts remain distinct from sent/executed outcomes.
- Quoted content, transcripts, and model output remain untrusted.
- Phase 4 native-provider requirements remain deferred.
- Phase 6 implementation was not changed.

## Remaining action

Free sufficient host storage, then rerun the opt-in live Ollama acceptance
with the configured local model. Do not mark that external gate passed from
the deterministic suite.
