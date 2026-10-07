# Phase 10 Technical Design — Financial, Business & Professional Intelligence

## Implementation objective

Build reproducible, provenance-preserving financial and business analysis with
strict privacy and human control over high-impact actions.

## Components

```text
SourceAdapters → RecordNormalizer → ReconciliationService
 → FinancialModel / BusinessModel → MetricsService
 → Forecast/ScenarioService → Briefing/DecisionService
 → Phase 6 TransactionProposal
```

## Required data model

`FinancialRecord`: account scope, source, period, currency, amount, category,
sensitivity, reconciliation, and correction history.

`BusinessMetric`: definition, formula, period, source IDs, actual/forecast
status, assumptions, confidence, and calculation version.

`Forecast`: baseline, horizon, assumptions, range, scenarios, sources,
uncertainty, and review date.

`BusinessDecision`: objective, alternatives, risks, stakeholders,
recommendation, approval, and outcome.

`ProfessionalBriefing`: priorities, blockers, commitments, decisions, risks,
opportunities, evidence, freshness, and redaction policy.

## Implementation order

Synthetic source contracts; financial records/currency/periods; reconciliation;
cashflow/net worth/forecasting; business metrics; commercial/operations;
strategy; executive intelligence; transaction handoff; audit/closure.

## Agent constraints

Never invent balances, calculations, sources, forecasts, approvals, or
transactions. Do not expose sensitive records in ordinary conversation. Use
Phase 6 for every consequential transaction and preserve professional review.

## Required tests

Duplicate records, period/currency errors, missing data, reconciliation,
formula reproducibility, forecast range, stale sources, redaction, prompt
injection in documents, revoked approval, transaction timeout, and audit
correction.

## Definition of done

Every metric is reproducible, every claim has source evidence, every forecast
exposes uncertainty, and no transaction can execute outside Phase 6 controls.
