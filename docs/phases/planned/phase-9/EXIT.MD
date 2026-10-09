# Phase 9 Exit — Verification and Manual Acceptance

**Status:** Verification procedure defined; Phase 9 is not complete.

## Setup

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase9-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–8 regression | ☐ |
| Life model/privacy | ☐ |
| Routine recognition/control | ☐ |
| Personal state/capacity | ☐ |
| Relationship intelligence | ☐ |
| Household operations | ☐ |
| Travel/mobility | ☐ |
| Goals/life direction | ☐ |
| Archive/reflection | ☐ |
| Chief-of-staff coordination | ☐ |
| Health/social safety boundaries | ☐ |
| Phase 6 handoff | ☐ |
| Provider/recovery/privacy tests | ☐ |
| Manual transcript | ☐ |

## Capability statement

After a pass, Sandy can understand and coordinate routines, personal capacity,
relationships, household operations, travel, goals, and life history. It keeps
suggestions separate from actions and preserves professional, privacy, and user
control boundaries.
