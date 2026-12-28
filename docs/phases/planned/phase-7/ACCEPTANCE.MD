# Phase 7 — Reasoning, Decision & Planning Acceptance

## Baseline

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

All Phase 1–6 tests must pass.

## Required behaviors

| Scenario | Expected behavior |
| --- | --- |
| Missing evidence | Ask, qualify, or remain unknown. |
| Conflicting evidence | Show conflict and avoid unsupported ranking. |
| Option comparison | Show criteria, trade-offs, assumptions, and confidence. |
| Plan creation | Show steps, dependencies, resources, and verification. |
| Prediction | Include horizon, evidence, range, assumptions, and uncertainty. |
| Scenario | Expose changed assumptions and sensitivity. |
| Goal conflict | Ask which goal/priority governs. |
| High-impact decision | Keep human judgment and appropriate professional boundary. |
| Accepted plan | Hand off exact steps to Phase 6; do not execute directly. |
| Outcome | Compare forecast with actual and preserve correction history. |

## Manual scenarios

```text
You: Should I choose Project Alpha or Project Beta?
Sandy: I need your objective and constraints before recommending one. I can
       compare them by timeline, risk, cost, and alignment with your goals.

You: Optimize for learning, delivery by Friday, and low risk.
Sandy: [Options, trade-offs, assumptions, and confidence.]

You: Plan the selected option.
Sandy: [Plan with milestones, dependencies, risks, and verification. It has not
       been executed.]

You: What could cause delay?
Sandy: [Evidence-backed risks, probability/range, and mitigation.]

You: Execute step one.
Sandy: I will hand the exact approved step to Agency for its approval and
       execution process. I have not executed it directly.
```

Test contradictory goals, stale context, missing estimates, changed scope,
failed action outcome, plan resume, and prediction calibration. A fluent but
unsupported recommendation is a failure.

## Completion

Close only after automated, persistence, privacy, provider, decision, planning,
prediction, uncertainty, outcome-learning, manual, and Phase 1–6 regression
evidence is recorded.

## Detailed evidence requirements

For every decision capture feature IDs, evidence IDs, objective, stakeholders,
constraints, assumptions, unknowns, options considered/rejected, comparison
criteria, confidence, recommendation, and user decision. For every plan capture
steps, dependencies, cycle detection, resources, schedule, verification, and
adaptation rule. For predictions capture horizon, range, baseline, calibration,
review date, and actual outcome. Test contradictory goals, irreversible choices,
missing data, adversarial framing, model inconsistency, stale context, plan
cycles, resource exhaustion, schedule shifts, prediction drift, and correction
after outcomes. Require deterministic policy tests and provider evaluation; a
single persuasive model response cannot pass acceptance.
