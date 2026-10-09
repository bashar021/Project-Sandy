# Phase 11 Exit — Verification and Manual Acceptance

**Status:** Verification procedure defined; Phase 11 is not complete.

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase11-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–10 regression | ☐ |
| Capability registry | ☐ |
| Specialist isolation | ☐ |
| Team planning/delegation | ☐ |
| Evidence/critique/verification | ☐ |
| Resource/cost controls | ☐ |
| Metacognition | ☐ |
| Improvement experiments | ☐ |
| Approval/rollout/rollback | ☐ |
| Security and privacy | ☐ |
| Manual trail | ☐ |

## Capability statement

After a pass, Sandy can coordinate specialized intelligence, measure quality
and resources, understand limitations, and adopt only tested, approved,
reversible improvements. It cannot self-modify authority or safety controls.
