# Phase 3 — Stages 1 to 4 Acceptance Trail

## Purpose

Use this trail before beginning Stage 5. It verifies the user-visible behavior
for Stages 1–4 and then runs deterministic tests for lifecycle and retrieval
details that the CLI deliberately does not expose as user commands.

## 1. Start an isolated Sandy session

Run from the repository root:

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase3-stage1-4.XXXXXX)"

MODEL_PROVIDER=ollama \
MODEL_NAME=llama3:8b \
MODEL_TEMPERATURE=0.7 \
MODEL_MAX_TOKENS=1024 \
MODEL_TIMEOUT=30 \
MODEL_MAX_RETRIES=0 \
./.venv/bin/python -m src.sandy.interfaces.cli
```

Expected startup result:

```text
Sandy is ready.
Schema version: 4
```

`Schema version: 4` verifies the additive Stage 1 memory-contract and Stage 4
lifecycle migration is present.

## 2. Stage 2 — candidate, pending state, confirmation, and truthfulness

Enter this conversation exactly:

```text
You: I am working currenly on Project Orion.
Sandy: I can save that My current project is Project Orion. Should I save it as durable memory?

You: What is my current project?
Sandy: Project Orion has not been saved yet. I am waiting for your confirmation before creating durable memory.

You: No, do not save it.
Sandy: I will not save that information. No durable memory was changed.

You: What is my current project?
Sandy: No current project is available in the supplied context.

You: My current project is Project Orion.
Sandy: I can save that My current project is Project Orion. Should I save it as durable memory?

You: Yes, save it.
Sandy: Saved. My current project is Project Orion.

You: What is my current project?
Sandy: The current project is Project Orion.
```

Pass conditions:

- `currenly` is understood as `currently`.
- A proposal is not treated as durable before confirmation.
- Rejecting a proposal writes nothing.
- Sandy says “Saved” only after a successful confirmed write.

## 3. Stage 3 — hybrid semantic retrieval

Continue in the same session:

```text
You: My profession is software engineering.
Sandy: I can save that Your profession is software engineering. Should I save it as durable memory?

You: Yes.
Sandy: Saved. Your profession is software engineering.

You: What is my career?
Sandy: [A grounded answer that says your profession/career is software engineering.]
```

Pass conditions:

- The word `career` retrieves the confirmed `profession` fact.
- Sandy does not ask to save the question.
- Sandy does not invent a different profession.

The exact friendly wording can vary by Ollama model. The factual content must
remain grounded in the saved record.

## 4. Stage 4 — correction, history, and provenance explanation

Continue in the same session:

```text
You: My current project is Project Alpha.
Sandy: I can save that My current project is Project Alpha. Should I save it as durable memory?

You: Yes.
Sandy: Saved. My current project is Project Alpha. Previous conflicting records were retained as superseded history.

You: My current project is Project Beta.
Sandy: I can save that My current project is Project Beta. Should I save it as durable memory?

You: Yes.
Sandy: Saved. My current project is Project Beta. Previous conflicting records were retained as superseded history.

You: What is my current project?
Sandy: The current project is Project Beta.

You: What was my previous project?
Sandy: Previous confirmed project record(s):
- My current project is Project Alpha.
- My current project is Project Orion.

You: Why do you believe that?
Sandy: [Explains that Alpha is a durable directly confirmed record, gives its superseded lifecycle state, and identifies the replacement record.]
```

Pass conditions:

- Beta is current.
- Alpha and Orion remain history; they are not silently deleted.
- The explanation refers to the durable memory and lifecycle/provenance. It
  must not answer only “I am Sandy,” invent a source, or expose hidden
  chain-of-thought.

## 5. Deterministic lifecycle and semantic-index verification

The CLI does not expose destructive lifecycle commands such as invalidation,
conflict resolution, or sensitivity changes. Verify those through tests:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase3_memory_contracts.py \
  tests/unit/test_phase3_hybrid_retrieval_and_lifecycle.py \
  tests/integration/test_phase3_memory_explainability.py \
  tests/integration/test_phase2_conversational_memory_closure.py
```

Expected result: all tests pass.

These tests verify:

- migration to schema version 4;
- provenance, confidence, sensitivity, inferred/direct, and validity metadata;
- semantic and lexical retrieval scores plus sensitivity filtering;
- invalidation, stale marking, revival, temporal recall, and controlled decay;
- duplicate consolidation while preserving history;
- explicit conflict recording and resolution;
- previous-project provenance explanations;
- Phase 2 proposal/confirmation regressions.

## Final result

Stages 1–4 pass only when both the manual chat sections and the deterministic
test command pass. Do not begin Stage 5 if Sandy treats a pending proposal as
saved, returns an ungrounded career, loses project history, or cannot explain
the source of a memory-backed answer.

