# Phase 8 Exit — Verification and Manual Acceptance

**Status:** Verification procedure defined; Phase 8 is not complete.

## Setup and regression

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase8-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Manual trail

```text
You: Research the best approach for Project Orion.
Sandy: I will define the question, gather reliable sources, compare claims,
       cite evidence, and identify what remains uncertain.

You: What is confirmed and what is your inference?
Sandy: [Separate source-backed facts, inferences, conflicts, and gaps.]

You: Teach me the most important parts.
Sandy: [Personalized lesson, practice question, and assessment.]

You: Create three concepts based on this research.
Sandy: [Versioned concepts with rationale, source/inspiration boundaries, and
       no claim that generated ideas are established facts.]

You: Save the main conclusion.
Sandy: I can propose supported information for memory, but it must follow the
       normal provenance and confirmation process.

You: quit
Sandy: Goodbye.
```

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–7 regression | ☐ |
| Source and claim contracts | ☐ |
| Research strategy | ☐ |
| Evidence extraction/synthesis | ☐ |
| Contradiction and citation handling | ☐ |
| Research monitoring | ☐ |
| Learning profile/path/practice | ☐ |
| Mastery and retention evidence | ☐ |
| Creative provenance/versioning | ☐ |
| Privacy/copyright/safety | ☐ |
| Memory and action boundaries | ☐ |
| Provider failure matrix | ☐ |
| Manual trail | ☐ |

## Capability statement

After a pass, Sandy can research with sources, distinguish evidence from
inference, teach and assess learning, and support creative work with continuity,
provenance, and user control. It cannot fabricate sources, claim mastery or
authorship without evidence, or execute external actions directly.
