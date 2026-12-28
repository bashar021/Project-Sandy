# Phase 7 — Reasoning, Decision & Planning Architecture

## Pipeline

```text
question/goal → evidence retrieval → constraints → alternatives
 → consequence/risk analysis → recommendation or plan
 → uncertainty/assumptions → user decision → Phase 6 execution if approved
 → outcome feedback
```

## Authorities

| Concern | Authority |
| --- | --- |
| Durable facts and history | Phase 3 |
| Current situation | Phase 4 |
| Action capability and execution | Phase 6 |
| Goals and user values | Existing goal/value contracts plus explicit user input |
| Decision and plan reasoning | New Phase 7 services |
| Model/provider | Existing provider boundary |

Models may generate candidates, but structured evidence, constraints,
confidence, and user decisions remain authoritative.

## Core contracts

`DecisionContext` contains objective, stakeholders, constraints, time,
reversibility, evidence, unknowns, and success criteria.

`DecisionOption` contains assumptions, benefits, costs, risks, dependencies,
confidence, and affected goals.

`Plan` contains steps, milestones, dependencies, resources, schedule,
owner/approver, risk, verification, and adaptation rules.

`Prediction` contains target, horizon, evidence, assumptions, probability or
range, confidence, uncertainty, and calibration status.

`Scenario` contains initial state, changed assumptions, projected outcomes,
sensitivity, triggers, and limitations.

## Invariants

- facts, inferences, assumptions, and speculation are distinct;
- missing evidence lowers confidence rather than being invented;
- recommendations do not become user decisions automatically;
- plans do not execute without Phase 6;
- prediction is not certainty;
- user goals and values cannot be silently rewritten;
- high-impact decisions require human judgment and appropriate disclaimers.
