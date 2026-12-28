# Phase 8 — Research, Learning & Creativity Architecture

## Pipeline

```text
question/goal/idea → research or learning plan
 → sources/evidence or practice material
 → extraction and evaluation
 → synthesis/lesson/creative output
 → critique and user feedback
 → memory only through Phase 3 rules
```

## Authorities

| Concern | Authority |
| --- | --- |
| Personal history and knowledge | Phase 3 |
| Current situation | Phase 4 |
| Decisions and plans | Phase 7 |
| External action | Phase 6 |
| Research, learning, creative orchestration | New Phase 8 services |
| Source/provider access | Registered provider boundary |

## Core contracts

`ResearchPlan` contains question, scope, stopping rule, source policy,
queries, claims, and evidence requirements.

`SourceRecord` contains source identity, type, author/publisher, retrieval
time, provenance, reliability signals, permissions, and citation.

`ClaimRecord` separates quoted/extracted fact, inference, hypothesis, conflict,
confidence, supporting sources, and unresolved gaps.

`LearningPlan` contains objective, prior knowledge, pathway, practice,
assessment, retention method, and success criteria.

`CreativeWork` contains user goal, inputs, inspirations, generated variants,
provenance, license/copyright notes, feedback, and version history.

Models may propose claims, lessons, and creative variations, but cannot declare
unsupported truth or silently overwrite user knowledge and creative history.
