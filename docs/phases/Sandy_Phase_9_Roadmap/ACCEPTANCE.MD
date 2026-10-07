# Phase 9 — Life Intelligence Acceptance

## Baseline

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

All Phase 1–8 tests must pass.

## Acceptance matrix

| Area | Required behavior |
| --- | --- |
| Routine | Pattern, confidence, trigger, exception, and user control are visible. |
| Personal state | Signals expire and remain non-diagnostic. |
| Capacity | Plans adapt without inventing health facts. |
| Relationships | Canonical entities, boundaries, uncertainty, and privacy are preserved. |
| Operations | Proposals hand off exact actions to Phase 6. |
| Travel | Timing, documents, and contingencies are evidence-backed. |
| Goals | User values and changes remain authoritative. |
| Archive | History is inspectable, correctable, exportable, and privacy-scoped. |
| Proactivity | Suggestions do not silently execute. |

## Required manual scenarios

```text
You: I usually review project work every Friday evening.
Sandy: I have observed a possible routine. Should I save it as a routine?

You: yes
Sandy: Saved as a flexible Friday review routine. You can pause or change it.

You: I am exhausted today. What should I do?
Sandy: I can help reduce or reprioritize today's plan, but I cannot diagnose
       your health. Here are lower-load options and what evidence they use.

You: What should I remember before visiting Deepak?
Sandy: [Confirmed relationship context and user-approved preparation, without
       exposing unrelated private information.]

You: Order the missing household items.
Sandy: I can prepare the order, but purchasing requires a registered capability,
       exact items, cost, and the required Phase 6 approval.

You: Review my life progress this month.
Sandy: [Evidence-backed summary of routines, goals, events, and lessons,
       clearly separating facts from interpretation.]
```

Test routine correction, sensitive relationship data, false health inference,
stale travel data, failed delivery, changed goals, archive deletion/export,
cross-user isolation, and proactive suppression.

## Completion

Close only after all automated, privacy, persistence, recovery, provider,
action-handoff, manual, and Phase 1–8 regression evidence is recorded.

## Detailed evidence requirements

Capture feature IDs and evidence for routine observations, confirmation state,
exceptions, confidence, changes, and user controls. Personal-state tests must
record source, expiry, sensitivity, uncertainty, non-diagnostic language, and
plan adaptation. Relationship scenarios must show canonical entity, scope,
boundaries, uncertainty, and no unrelated disclosure. Operations must preserve
exact Phase 6 proposals and outcomes. Archive tests must cover correction,
export, retention, deletion, restoration limits, and summaries that separate
facts from interpretation. Include long-running routines, travel disruption,
shared-household conflicts, changed relationships, crisis escalation, and
proactive suppression tests.
