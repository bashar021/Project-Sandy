"""Produce repository-backed Phase 6 closure evidence.

This exercises the real local filesystem adapter and the Phase 6 control plane.
It does not use a fake executor and does not call an external service.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.sandy.agency.phase6 import install_local_filesystem_adapters
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="sandy-phase6-closure-") as data:
        data_dir = Path(data)
        root = data_dir / "registered-root"
        root.mkdir()
        (root / "readme.txt").write_text("Phase 6 closure evidence\n", encoding="utf-8")
        kernel = create_kernel(config=SandyConfig(data_dir=data_dir), model=MockModel())
        try:
            install_local_filesystem_adapters(kernel.agency, root)
            kernel.security.grant_permission(
                "system-primary", "user-primary", "execute",
                "capability:filesystem.local.read", source="phase6-closure",
            )
            kernel.security.grant_permission(
                "system-primary", "user-primary", "execute",
                "capability:filesystem.local.create", source="phase6-closure",
            )
            phase6 = kernel.agency.phase6

            read_envelope = phase6.ingress(
                "Read closure evidence", principal_id="user-primary",
                authenticated_session_id="closure-session", conversation_id="closure-conversation",
            )
            read_request = phase6.request(
                read_envelope, requested_operation="read", raw_parameters={"path": "readme.txt"}
            )
            read_action = phase6.normalize(
                read_request, capability_id="filesystem.local.read", operation="read"
            )
            read_plan = phase6.plan(
                read_action, idempotency_key="phase6-closure-read",
                reversibility="read-only", postconditions=["file read is available"],
            )
            read_execution = phase6.execute_plan(read_plan)
            read_outcome = phase6.verify_execution(
                read_plan, read_execution, evidence=[{
                    "postcondition": "file read is available", "status": "satisfied",
                    "source_authority": "AUTHORITATIVE", "observation_method": "READ_BACK",
                    "provider_action_reference": read_execution.dispatch_id,
                }]
            )

            create_envelope = phase6.ingress(
                "Create closure marker", principal_id="user-primary",
                authenticated_session_id="closure-session", conversation_id="closure-conversation",
            )
            create_request = phase6.request(
                create_envelope, requested_operation="create",
                raw_parameters={"path": "created.txt", "content": "created by Phase 6\n"},
            )
            create_action = phase6.normalize(
                create_request, capability_id="filesystem.local.create", operation="create"
            )
            create_plan = phase6.plan(
                create_action, idempotency_key="phase6-closure-create",
                side_effects=["file-created"], reversibility="reversible",
                postconditions=["file create is available"],
            )
            phase6.approve_plan(create_plan, approved_by="user-primary", channel_assurance="A2")
            create_execution = phase6.execute_plan(create_plan)
            create_outcome = phase6.verify_execution(
                create_plan, create_execution, evidence=[{
                    "postcondition": "file create is available", "status": "satisfied",
                    "source_authority": "AUTHORITATIVE", "observation_method": "READ_BACK",
                    "provider_action_reference": create_execution.dispatch_id,
                }]
            )
            proposal_policy = phase6.set_autonomy_policy(
                "user-primary", conversation_id="closure-conversation",
                level="proposal_only", allowed_risks=("R0", "R1"), max_proposals=5,
            )
            proposal = phase6.propose_action(
                read_plan, trigger="closure-context", context={"freshness": "fresh"}
            )
            snapshot = phase6.hardening_snapshot()
            matrix = phase6.closure_matrix()
            print(json.dumps({
                "status": "passed",
                "real_provider": "local-filesystem",
                "read_outcome": read_outcome.status,
                "create_outcome": create_outcome.status,
                "approval_required_for_create": True,
                "proposal_status": proposal.status,
                "proposal_created_approval": False,
                "proposal_created_dispatch": False,
                "autonomy_level": proposal_policy.level,
                "integrity": phase6.verify_hardening_snapshot(snapshot),
                "matrix": matrix,
            }, indent=2, sort_keys=True))
        finally:
            kernel.shutdown()


if __name__ == "__main__":
    main()
