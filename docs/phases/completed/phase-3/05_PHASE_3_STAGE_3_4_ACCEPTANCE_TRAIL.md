# Phase 3 — Stage 3 and 4 Acceptance Trail

## Automated verification

Run from the repository root:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase3_hybrid_retrieval_and_lifecycle.py \
  tests/integration/test_phase3_memory_explainability.py \
  tests/integration/test_phase2_conversational_memory_closure.py
```

Expected result: all tests pass.

For the complete regression baseline:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Manual isolated-data chat trail

Start with a fresh database:

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase3-stage3-4.XXXXXX)"

MODEL_PROVIDER=ollama \
MODEL_NAME=llama3:8b \
MODEL_TEMPERATURE=0.7 \
MODEL_MAX_TOKENS=1024 \
MODEL_TIMEOUT=30 \
MODEL_MAX_RETRIES=0 \
./.venv/bin/python -m src.sandy.interfaces.cli
```

Expected startup: `Schema version: 4`.

### A. Pending truth and typo tolerance

```text
You: I am working currenly on Project Orion.
Sandy: I can save that My current project is Project Orion. Should I save it as durable memory?

You: What is my current project?
Sandy: Project Orion has not been saved yet. I am waiting for your confirmation before creating durable memory.

You: Yes, save it.
Sandy: Saved. My current project is Project Orion.
```

Pass condition: the typo is understood, but no durable claim is made before
confirmation.

### B. Correction, history, and provenance explanation

```text
You: My current project is Project Alpha.
Sandy: [asks for confirmation]
You: Yes.
Sandy: Saved. My current project is Project Alpha.

You: My current project is Project Beta.
Sandy: [asks for confirmation]
You: Yes.
Sandy: Saved. My current project is Project Beta. Previous conflicting records were retained as superseded history.

You: What was my previous project?
Sandy: Previous confirmed project record(s):
- My current project is Project Alpha.

You: Why do you believe that?
Sandy: [identifies Alpha as explicitly confirmed durable memory, says its lifecycle is superseded, names the replacement record, and states it is a direct record]
```

Pass condition: Sandy must not reply with “I am Sandy,” invent a reason, or
expose hidden chain-of-thought.

### C. Hybrid semantic grounding

```text
You: My profession is software engineering.
Sandy: [asks for confirmation]
You: Yes.
Sandy: Saved. Your profession is software engineering.

You: What is my career?
Sandy: [returns the confirmed software-engineering fact or clearly grounds the answer in it]
```

Pass condition: this is a semantic/paraphrase retrieval, not an invented fact.
The automated Stage 3 test is the deterministic proof of the retrieval score
and sensitivity filter; provider phrasing may vary.

## Safety checks

- A restricted memory is excluded from normal model grounding.
- An invalidated or stale memory remains in history but is not active retrieval.
- A conflict is recorded and requires an explicit resolution; it is never
  silently erased.
- Derived semantic index data is rebuilt from durable memory and is never
  treated as authority.

