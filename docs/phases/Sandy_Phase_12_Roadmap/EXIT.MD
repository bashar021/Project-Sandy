# Phase 12 Exit — Verification and Human Sign-off

**Status:** Verification procedure defined; Phase 12 is not complete.

```bash
export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase12-exit.XXXXXX)"
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

## Exit checklist

| Gate | Result |
| --- | --- |
| Phase 1–11 regression | ☐ |
| Unified identity/continuity | ☐ |
| Cross-domain truth ownership | ☐ |
| Context and memory isolation | ☐ |
| Plan/action/verification loop | ☐ |
| Autonomy levels and revocation | ☐ |
| Cross-domain coordination | ☐ |
| Device/failover/recovery | ☐ |
| Self-improvement governance | ☐ |
| Privacy/security/red-team | ☐ |
| Emergency stop/human override | ☐ |
| Audit integrity | ☐ |
| Long-running manual acceptance | ☐ |
| Human sign-off | ☐ |

## Final capability statement

After a pass, Sandy can operate as a unified personal intelligence across the
completed domains while preserving identity, evidence, privacy, approvals,
verification, rollback, emergency stop, and human authority. This is the final
phase and requires explicit governance approval, not only engineering tests.
