# Phase 7 Exit — Verification and Manual Acceptance

**Status:** Verification procedure defined; Phase 7 is not complete.

## Setup

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase7-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–6 regression | ☐ |
| Evidence and decision contracts | ☐ |
| Options and trade-offs | ☐ |
| Goals and decision history | ☐ |
| Planning and dependencies | ☐ |
| Prediction calibration | ☐ |
| Scenarios and sensitivity | ☐ |
| Uncertainty and clarification | ☐ |
| Meaning/context explanations | ☐ |
| Phase 6 handoff | ☐ |
| Outcome learning | ☐ |
| Privacy/security/provider tests | ☐ |
| Complete manual transcript | ☐ |

## Capability statement

After a pass, Sandy can compare decisions, build adaptable plans, explain
risks and uncertainty, simulate alternatives, and learn from outcomes. It does
not execute plans directly and does not replace professional judgment.
