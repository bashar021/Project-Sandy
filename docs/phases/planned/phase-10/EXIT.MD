# Phase 10 Exit — Verification and Manual Acceptance

**Status:** Verification procedure defined; Phase 10 is not complete.

## Setup

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase10-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Use synthetic financial/business data first. Record provider, data scope,
schema, runtime, and whether any live account adapter is enabled.

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–9 regression | ☐ |
| Sensitive source contracts | ☐ |
| Financial records | ☐ |
| Calculations and reconciliation | ☐ |
| Forecasts and scenarios | ☐ |
| Business metrics | ☐ |
| Commercial/operational analysis | ☐ |
| Strategy and executive intelligence | ☐ |
| Privacy and redaction | ☐ |
| Phase 6 transaction handoff | ☐ |
| Provider/recovery tests | ☐ |
| Professional-boundary tests | ☐ |
| Manual transcript | ☐ |

## Capability statement

After a pass, Sandy can analyze financial, business, and professional
information with reproducible evidence, explain trends, compare strategies,
forecast with uncertainty, and prepare high-impact actions for controlled Phase
6 execution. It does not silently transfer money or replace professional human
judgment.
