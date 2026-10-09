# Operations — start here

Stage F local operational acceptance is recorded closed on 2026-10-09 in
[Gate 5 acceptance](stage-f/gate-5/GATE_5_ACCEPTANCE.MD).
These records apply to their recorded local build and configuration.

| Gate | Purpose | Current entry point |
| --- | --- | --- |
| 1 | Deployment/startup diagnostics | [Evidence](stage-f/gate-1/GATE_1_DEPLOYMENT_STARTUP_EVIDENCE.MD) |
| 2 | Health, freshness and monitoring safety | [Final audit](stage-f/gate-2/GATE_2_FINAL_EVIDENCE_AUDIT.MD) |
| 3 | Backup and alternate verification | [Runbook](stage-f/gate-3/GATE_3_RUNBOOK.MD) · [Owner approval](stage-f/gate-3/GATE_3_OWNER_APPROVAL.MD) |
| 4 | Restart and Agency recovery | [Runbook](stage-f/gate-4/GATE_4_RUNBOOK.MD) · [Acceptance](stage-f/gate-4/GATE_4_ACCEPTANCE.MD) |
| 5 | Integrated local operational acceptance | [Runbook](stage-f/gate-5/GATE_5_RUNBOOK.MD) · [Acceptance](stage-f/gate-5/GATE_5_ACCEPTANCE.MD) |

Use a fresh isolated root for acceptance commands. Gate 3 is
`VERIFY_TO_ALTERNATE` only; normal kernel startup is not the alternate verifier.
No live replacement, external action replay or sensor activation is authorized
by an old runbook. Physical power-loss behavior remains NOT_TESTED and
Windows-native durability remains EXTERNALLY_DEFERRED.

Older gate documents retain historical next-gate authorization states. Read
the latest gate acceptance record for the current decision; historical test
counts are not supposed to match later regression runs.
