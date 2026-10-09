# Phase 10 — Financial, Business & Professional Intelligence Architecture

## Pipeline

```text
financial/business source
 → normalized records and provenance
 → privacy/permission filter
 → accounting/business model
 → metrics, trends, forecasts, scenarios
 → explanation or recommendation
 → human review / Phase 6 action handoff
```

## Authorities

| Concern | Authority |
| --- | --- |
| User identity and access | Phase 1–3 security/identity |
| Durable personal and project knowledge | Phase 3 |
| Current context | Phase 4 |
| Actions and transactions | Phase 6 |
| Decisions and plans | Phase 7 |
| Research/evidence | Phase 8 |
| Life and professional coordination | Phase 9/10 |

## Core contracts

`FinancialRecord` includes source, account scope, period, currency, amount,
category, confidence, sensitivity, and reconciliation status.

`BusinessMetric` includes definition, formula, period, source records,
assumptions, actual/forecast status, and confidence.

`Forecast` includes horizon, baseline, assumptions, range, scenarios, evidence,
uncertainty, and review date.

`BusinessDecision` includes objective, alternatives, constraints, stakeholders,
risks, recommendation, approvals, and outcome.

`ProfessionalBriefing` includes priorities, blockers, commitments, decisions,
risks, opportunities, sources, and freshness.

## Invariants

- financial records retain source and reconciliation status;
- calculations are reproducible and explainable;
- forecast is not fact;
- sensitive data is minimized and scoped;
- recommendations do not execute transactions;
- approval cannot be inferred from financial memory;
- high-impact decisions retain human/professional review;
- corrections preserve audit history.
