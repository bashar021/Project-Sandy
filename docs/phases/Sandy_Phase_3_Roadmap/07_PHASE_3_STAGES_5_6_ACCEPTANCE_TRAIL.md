# Phase 3 — Stages 5 and 6 Acceptance Trail

Stages 5 and 6 are accepted only when this trail and its automated test pass.
Start with an isolated data directory and the configured model provider.

## Manual chat trail

1. `Deepak Chauhan is my friend, colleague at Carrum company, and working on Project Beta.`
   - Expected: Sandy proposes durable memory; it does not claim it is already saved.
2. `yes`
   - Expected: `Saved.` confirmation.
3. `Who is Deepak?`
   - Expected: confirmed evidence names Deepak Chauhan and identifies the friend and colleague relationship.
4. `What is my friend's name?`
   - Expected: `Based on confirmed memory: Deepak Chauhan is your friend.`
5. `Which colleague works on Project Beta?`
   - Expected: confirmed evidence says Deepak Chauhan works on Project Beta.
6. `This Deepak Chauhan also worked with me on Project OCR apart from the company.`
   - Expected: Sandy proposes `Deepak Chauhan previously worked with you on Project OCR.` It must not answer with an unrelated current project.
7. `yes`
   - Expected: `Saved.` confirmation.
8. `Do you know on which project Deepak Chauhan worked with me?`
   - Expected: confirmed evidence identifies Project OCR as prior work.
9. `Do you know about Project OCR?`
   - Expected: confirmed evidence identifies Deepak Chauhan's prior work on Project OCR.
10. Record another distinct person with the alias `Deepak` only when the system has enough identifying information.
   - Expected: a bare `Who is Deepak?` asks for clarification rather than merging people.

## Stage 6 inspection checks

- The request context contains bounded `relevant_personal_knowledge` entries and
  `personal_knowledge_graph` in `assembly_sources` when graph evidence matches.
- Reasoning cites `personal_knowledge_graph` evidence for a graph-backed person
  answer.
- A graph fact remains evidence only: it cannot grant permissions, execute an
  action, or change durable state without the existing confirmation and Agency
  gates.

## Automated checks

Run:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/integration/test_phase3_stage5_stage6_acceptance.py \
  tests/unit/test_phase3_memory_contracts.py \
  tests/unit/test_phase3_hybrid_retrieval_and_lifecycle.py \
  tests/integration/test_phase3_memory_explainability.py \
  tests/integration/test_phase1_phase2_long_chat_acceptance.py
```

Passing this command confirms Stages 5 and 6 and protects the Phase 1/2
acceptance baseline. It does not close Phase 3: Stage 7 and Stage 8 remain.
