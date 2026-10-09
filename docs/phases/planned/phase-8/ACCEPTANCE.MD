# Phase 8 — Research, Learning & Creativity Acceptance

## Baseline

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

All Phase 1–7 tests must pass.

## Acceptance matrix

| Area | Required behavior |
| --- | --- |
| Sources | Identity, retrieval time, permissions, reliability, and citations are visible. |
| Claims | Facts, inference, hypotheses, conflicts, and gaps are separated. |
| Synthesis | Multiple sources are compared without invented agreement. |
| Research | Scope, query strategy, stopping rule, and open questions are visible. |
| Learning | Path, practice, assessment, mastery, and retention are measurable. |
| Creativity | Versions, inputs, inspiration, feedback, and attribution are preserved. |
| Memory | Research/learning/creative facts enter durable memory only through Phase 3 rules. |
| Action | Recommendations and outputs do not execute external actions directly. |

## Required scenarios

```text
You: Investigate whether Project Orion's approach is suitable for our goal.
Sandy: I will define the question, identify sources, compare evidence, and
       mark uncertainty. I will not present an unsupported conclusion as fact.

You: Teach me this topic.
Sandy: I will assess your starting point, create a learning path, provide
       practice, and check understanding rather than claiming mastery early.

You: Give me three design directions for this project.
Sandy: [Three versioned concepts with rationale, assumptions, and inspiration
       provenance.]

You: Save the research conclusion permanently.
Sandy: I can propose supported facts for durable memory, but I need to follow
       the normal confirmation and provenance process.
```

Test inaccessible sources, contradictory sources, prompt injection in sources,
fake citations, stale research, learning failure, incorrect mastery, creative
feedback/correction, copyright/attribution, privacy, and Phase 6 handoff.

## Completion

Close only after source, evidence, citation, research, learning, creative,
privacy, provider, persistence, outcome, manual, and Phase 1–7 regression
evidence is recorded.

## Detailed evidence requirements

Capture feature IDs, ResearchPlan, source queries, source permissions, hashes,
retrieval time, reliability signals, extracted claims, citations, conflicts,
gaps, stopping reason, and synthesis. Learning evidence must include baseline,
path, practice, assessment, mastery criterion, retention check, adaptation, and
user correction. Creative evidence must include inputs, inspirations, license
notes, versions, feedback, attribution, and rollback. Test fabricated citations,
source disappearance, paywalls, injection, duplicate sources, changing facts,
copyright boundaries, unsafe content, incorrect mastery, inaccessible learning
format, provider failure, and cross-user leakage.
