"""Test-only worker for Gate 4 fresh-process interruption evidence.

This module is intentionally a standalone test helper. It is never imported by
the runtime, model ingress, or production CLI. The parent test terminates this
process after the worker prints its synchronization marker.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from src.sandy.cognition.context.calendar import CalendarEvent
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.infrastructure.persistence import SandyState
from src.sandy.infrastructure.persistence.persistence import BackupFaultInjector
from src.sandy.agency.phase6 import install_local_filesystem_adapters
from src.sandy.providers.models import MockModel


class _CountingExecutor:
    name = "gate4-counting-executor"

    def __init__(self, path: Path) -> None:
        self.path = path

    def execute(self, command):
        self.path.write_text(self.path.read_text() + "entered\n" if self.path.exists() else "entered\n")
        return {"echo": command.parameters.get("message", "")}


class _BlockingExecutor(_CountingExecutor):
    def __init__(self, path: Path, marker: str = "agency-during-executor") -> None:
        super().__init__(path)
        self.marker = marker

    def execute(self, command):
        super().execute(command)
        _marker(self.marker)
        time.sleep(60)
        return {"echo": command.parameters.get("message", "")}


class _EffectBlockingExecutor(_CountingExecutor):
    def __init__(self, path: Path, marker: str = "agency-after-simulated-effect") -> None:
        super().__init__(path)
        self.marker = marker

    def execute(self, command):
        super().execute(command)
        effect = self.path.parent / "simulated-effect.txt"
        effect.write_text("effect-observed\n")
        _marker(self.marker)
        time.sleep(60)
        return {"echo": command.parameters.get("message", "")}


def _marker(name: str) -> None:
    print(f"GATE4_BOUNDARY:{name}", flush=True)


def _kernel(root: Path, test_boundary_hook=None):
    config = SandyConfig(data_dir=root)
    return create_kernel(config=config, model=MockModel(), test_boundary_hook=test_boundary_hook)


def _legacy_action(kernel, executor, action_id: str = "gate4-legacy-action"):
    kernel.agency.register_executor("test.echo", executor)
    intent = kernel.agency.create_intent(
        "Run deterministic legacy Gate 4 action", "echo", "test.echo",
        parameters={"message": "legacy-no-replay"}, intent_id="gate4-legacy-intent",
    )
    return kernel.agency.create_action(intent.intent_id, action_id=action_id)


def run(root: Path, scenario: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    if scenario == "runtime-after-create":
        kernel = _kernel(root)
        kernel.start()
        _marker(scenario)
        time.sleep(60)
        return

    if scenario == "calendar-after-commit":
        kernel = _kernel(root)
        kernel.start()
        event = CalendarEvent(
            event_id="gate4-subprocess-calendar-event",
            calendar_id="personal",
            title="subprocess crash boundary",
            starts_at="2026-10-10T10:00:00+00:00",
            ends_at="2026-10-10T11:00:00+00:00",
            provider_id="sandy-local",
        )
        committed = kernel.calendar.create_event(event)
        if committed.event_id != event.event_id:
            raise AssertionError("calendar commit returned a different event identity")
        _marker(scenario)
        time.sleep(60)
        return

    if scenario == "recovery-after-runtime-create":
        kernel = _kernel(root)
        kernel.start()
        _marker(scenario)
        time.sleep(60)
        return

    if scenario in {"legacy-before-executor", "legacy-during-executor", "legacy-after-outcome"}:
        kernel = _kernel(root)
        kernel.start()
        entered = root / "executor-entered.txt"
        executor = _BlockingExecutor(entered, marker=scenario) if scenario == "legacy-during-executor" else _CountingExecutor(entered)
        action = _legacy_action(kernel, executor)
        def hook(name: str, identifier: str) -> None:
            if (scenario == "legacy-before-executor" and name == "before_legacy_executor") or (
                scenario == "legacy-after-outcome" and name == "after_legacy_outcome_commit"
            ):
                _marker(scenario)
                time.sleep(60)
        kernel.agency.set_test_boundary_hook(hook)
        kernel.agency.execute_action(action.action_id)
        raise AssertionError("legacy child crossed the crash boundary")

    if scenario in {"compensation-after-reservation", "compensation-during-executor"}:
        kernel = _kernel(root)
        kernel.start()
        files_root = root / "compensation-files"
        files_root.mkdir(parents=True, exist_ok=True)
        install_local_filesystem_adapters(kernel.agency, files_root)
        phase6 = kernel.agency.phase6
        envelope = phase6.ingress("Create a reversible Gate 4 test file", principal_id="system-primary",
                                  authenticated_session_id="gate4-session", conversation_id="gate4-compensation")
        request = phase6.request(envelope, requested_operation="create", raw_parameters={})
        normalized = phase6.normalize(request, capability_id="filesystem.local.create", operation="create",
            parameters={"path": "created.txt", "content": "gate4"})
        plan = phase6.plan(normalized, risk_class="R2", side_effects=["local file"],
                           reversibility="reversible", idempotency_key="gate4-compensation-original",
                           postconditions=["file created"])
        phase6.approve_plan(plan, approved_by="system", channel_assurance="A3")
        execution = phase6.execute_plan(plan)
        outcome = phase6.verify_execution(plan, execution, evidence=[{
            "postcondition": "file created", "status": "satisfied", "source_authority": "AUTHORITATIVE",
            "observation_method": "READ_BACK", "provider_action_reference": "gate4-file-create",
        }])
        compensation, _ = phase6.prepare_compensation(plan, outcome=outcome)
        phase6.approve_plan(compensation, approved_by="system", channel_assurance="A3")
        entered = root / "compensation-executor-entered.txt"
        def compensation_hook(name: str, identifier: str) -> None:
            if name == "after_attempt_invoking_commit" and scenario == "compensation-after-reservation":
                _marker(scenario)
                time.sleep(60)
        phase6.store.set_test_boundary_hook(compensation_hook)
        original = outcome
        if scenario == "compensation-during-executor":
            # The real local executor is deliberately replaced only in this
            # isolated worker; the production registry is untouched.
            class BlockingCompensation:
                name = "gate4-blocking-compensation"
                def execute(self, command):
                    return {"created": True}
                def compensate(self, command, recorded):
                    entered.write_text("entered\n")
                    _marker(scenario)
                    time.sleep(60)
            kernel.agency.register_executor("filesystem.local.create", BlockingCompensation())
        if scenario == "compensation-after-reservation":
            phase6.store.set_test_after_reservation_hook(lambda dispatch, attempt: (_marker(scenario), time.sleep(60)))
        phase6.execute_compensation(compensation, original_outcome=original)
        raise AssertionError("compensation child crossed the crash boundary")

    if scenario in {"calendar-before-commit", "agency-calendar-after-commit"}:
        kernel = _kernel(root)
        kernel.start()
        event_id = "gate4-agency-calendar-event"
        if scenario == "calendar-before-commit":
            def calendar_hook(name: str, identifier: str) -> None:
                if name == "before_create_commit":
                    _marker(scenario)
                    time.sleep(60)
            kernel.calendar._local_provider().set_test_boundary_hook(calendar_hook)
            event = CalendarEvent(
                event_id=event_id, calendar_id="personal", title="precommit crash",
                starts_at="2026-10-10T12:00:00+00:00", ends_at="2026-10-10T13:00:00+00:00",
                provider_id="sandy-local",
            )
            kernel.calendar.create_event(event)
        else:
            def calendar_hook(name: str, identifier: str) -> None:
                if name == "after_create_commit":
                    _marker(scenario)
                    time.sleep(60)
            kernel.calendar._local_provider().set_test_boundary_hook(calendar_hook)
            phase6 = kernel.agency.phase6
            envelope = phase6.ingress("Create the approved local calendar event", principal_id="user-primary",
                                      authenticated_session_id="gate4-session", conversation_id="gate4-calendar")
            request = phase6.request(envelope, requested_operation="create", raw_parameters={})
            normalized = phase6.normalize(request, capability_id="calendar.sandy.local.mutate", operation="create",
                parameters={"operation": "create", "event_id": event_id, "calendar_id": "personal",
                            "title": "agency calendar crash", "starts_at": "2026-10-10T12:00:00+00:00",
                            "ends_at": "2026-10-10T13:00:00+00:00", "provider_id": "sandy-local"})
            plan = phase6.plan(normalized, risk_class="R2", side_effects=["calendar mutation"],
                               reversibility="reversible", idempotency_key="gate4-calendar-dispatch")
            phase6.approve_plan(plan, approved_by="system", channel_assurance="A3")
            phase6.execute_plan(plan)
        raise AssertionError("calendar child crossed the crash boundary")

    if scenario in {"backup-before-publication", "backup-after-publication", "alternate-verification"}:
        kernel = _kernel(root)
        kernel.start()
        if scenario.startswith("backup-"):
            point = "before_publication" if scenario == "backup-before-publication" else "after_publication"
            def backup_fault(name: str) -> None:
                if name == point:
                    _marker(scenario)
                    time.sleep(60)
            kernel.persistence.fault_injector = BackupFaultInjector(backup_fault)
            destination = root / "backups" / "gate4-crash-backup"
            kernel.persistence.create_backup(destination, actor_principal_id="system-primary")
        else:
            destination = root / "backups" / "gate4-verification-source"
            result = kernel.persistence.create_backup(destination, actor_principal_id="system-primary")
            if not result.success:
                raise AssertionError(result.error or "could not create source backup")
            alternate = root / "alternate-gate4.db"
            alternate.write_bytes((destination / "sandy.db").read_bytes())
            kernel.persistence._test_boundary_hook = lambda name, identifier: (
                (_marker(scenario), time.sleep(60)) if name == "during_alternate_verification" else None
            )
            kernel.persistence.verify_alternate(alternate, source_backup=destination)
        raise AssertionError("persistence child crossed the crash boundary")

    if scenario == "startup-recovery-reconciliation":
        def startup_hook(name: str, identifier: str) -> None:
            if name == "during_recovery_reconciliation":
                _marker(scenario)
                time.sleep(60)
        first = _kernel(root)
        first.start()
        first.persistence._release_runtime_lock()
        kernel = _kernel(root, startup_hook)
        kernel.start()
        raise AssertionError("startup child crossed the crash boundary")

    if scenario in {
        "agency-reservation-before-invocation",
        "agency-after-invocation-marker",
        "agency-during-executor",
        "agency-after-simulated-effect",
        "agency-after-outcome-commit",
        "agency-after-plan-commit",
        "agency-after-approval-commit",
    }:
        kernel = _kernel(root)
        kernel.start()
        entered = root / "executor-entered.txt"
        if scenario == "agency-during-executor":
            executor = _BlockingExecutor(entered)
        elif scenario == "agency-after-simulated-effect":
            executor = _EffectBlockingExecutor(entered)
        else:
            executor = _CountingExecutor(entered)
        kernel.agency.register_executor("test.echo", executor)
        phase6 = kernel.agency.phase6
        if scenario == "agency-after-plan-commit":
            def after_plan(name: str, identifier: str) -> None:
                if name == "after_plan_commit":
                    _marker(scenario)
                    time.sleep(60)
            phase6.store.set_test_boundary_hook(after_plan)
        envelope = phase6.ingress(
            "Run the deterministic Gate 4 test action",
            principal_id="user-primary",
            authenticated_session_id="gate4-session",
            conversation_id="gate4-conversation",
        )
        request = phase6.request(
            envelope,
            requested_operation="echo",
            raw_parameters={"message": "must not execute"},
        )
        normalized = phase6.normalize(
            request, capability_id="test.echo", operation="echo"
        )
        plan = phase6.plan(
            normalized,
            risk_class="R3",
            side_effects=["deterministic test effect"],
            reversibility="reversible",
            idempotency_key="gate4-reservation-before-invocation",
            postconditions=([] if scenario != "agency-after-outcome-commit" else ["echo persisted"]),
        )
        if scenario == "agency-after-approval-commit":
            def after_approval(name: str, identifier: str) -> None:
                if name == "after_approval_commit":
                    _marker(scenario)
                    time.sleep(60)
            phase6.store.set_test_boundary_hook(after_approval)
        phase6.approve_plan(plan, approved_by="system", channel_assurance="A3")

        if scenario == "agency-reservation-before-invocation":
            def after_reservation(dispatch_id: str, attempt_id: str) -> None:
                _marker(scenario)
                time.sleep(60)
            phase6.store.set_test_after_reservation_hook(after_reservation)
        elif scenario == "agency-after-invocation-marker":
            def after_boundary(name: str, identifier: str) -> None:
                if name == "after_attempt_invoking_commit":
                    _marker(scenario)
                    time.sleep(60)
            phase6.store.set_test_boundary_hook(after_boundary)
        elif scenario == "agency-after-outcome-commit":
            def after_outcome(name: str, identifier: str) -> None:
                if name == "after_outcome_commit":
                    _marker(scenario)
                    time.sleep(60)
            phase6.store.set_test_boundary_hook(after_outcome)
        if scenario not in {"agency-after-plan-commit", "agency-after-approval-commit"}:
            phase6.execute_plan(plan)
        if scenario == "agency-after-outcome-commit":
            execution = phase6.execute_plan(plan)
            phase6.verify_execution(
                plan,
                execution,
                evidence=[
                    {
                        "postcondition": "echo persisted",
                        "status": "satisfied",
                        "source_authority": "AUTHORITATIVE",
                        "observation_method": "READ_BACK",
                        "provider_action_reference": "gate4-fake-provider-effect",
                    }
                ],
            )
        raise AssertionError("test child crossed the reserved-before-invocation boundary")

    raise SystemExit(f"unsupported test scenario: {scenario}")


def inspect(root: Path, scenario: str) -> None:
    state = SandyState(root / "sandy.db")
    state.initialize()
    if scenario == "calendar-after-commit":
        rows = state.fetch_all(
            "SELECT event_id, title FROM sandy_calendar_events WHERE event_id=?",
            ("gate4-subprocess-calendar-event",),
        )
        print(json.dumps({"event_count": len(rows), "event_ids": [row[0] for row in rows]}))
        return
    if scenario in {"runtime-after-create", "recovery-after-runtime-create"}:
        rows = state.fetch_all(
            "SELECT status FROM runtime_instances WHERE status='active'"
        )
        print(json.dumps({"active_runtime_rows": len(rows)}))
        return
    if scenario in {"legacy-before-executor", "legacy-during-executor", "legacy-after-outcome"}:
        rows = state.fetch_all("SELECT status FROM actions WHERE action_id=?", ("gate4-legacy-action",))
        outcomes = state.fetch_all("SELECT status FROM action_outcomes WHERE action_id=?", ("gate4-legacy-action",))
        entries = (root / "executor-entered.txt").read_text().splitlines() if (root / "executor-entered.txt").exists() else []
        print(json.dumps({"action_status": rows[0][0] if rows else None, "outcomes": len(outcomes), "executor_entries": len(entries)}))
        return
    if scenario in {"compensation-after-reservation", "compensation-during-executor"}:
        recovery_kernel = _kernel(root)
        recovery_kernel.start()
        attempts = state.fetch_all("SELECT attempt_id, state FROM phase6_execution_attempts")
        decisions = state.fetch_all("SELECT decision_state, payload FROM phase6_recovery_decisions")
        print(json.dumps({"attempts": len(attempts), "states": [row[1] for row in attempts],
                          "decisions": [json.loads(row[1]).get("recovery_decision", row[0]) for row in decisions],
                          "executor_entries": 1 if (root / "compensation-executor-entered.txt").exists() else 0,
                          "file_exists": (root / "compensation-files" / "created.txt").exists()}))
        return
    if scenario in {"calendar-before-commit", "agency-calendar-after-commit"}:
        if scenario == "agency-calendar-after-commit":
            recovery_kernel = _kernel(root)
            recovery_kernel.start()
        rows = state.fetch_all("SELECT event_id FROM sandy_calendar_events WHERE event_id=?", ("gate4-agency-calendar-event",))
        decisions = state.fetch_all("SELECT decision_state, payload FROM phase6_recovery_decisions")
        print(json.dumps({"event_count": len(rows), "event_ids": [row[0] for row in rows],
                          "decisions": [json.loads(row[1]).get("recovery_decision", row[0]) for row in decisions]}))
        return
    if scenario.startswith("backup-"):
        rows = state.fetch_all("SELECT backup_id, status FROM backup_records")
        print(json.dumps({"backup_records": len(rows), "statuses": [row[1] for row in rows],
                          "published": (root / "backups" / "gate4-crash-backup").is_dir()}))
        return
    if scenario == "alternate-verification":
        print(json.dumps({"live_db_exists": (root / "sandy.db").is_file(), "alternate_exists": (root / "alternate-gate4.db").is_file()}))
        return
    if scenario == "startup-recovery-reconciliation":
        rows = state.fetch_all("SELECT status FROM runtime_instances ORDER BY started_at DESC LIMIT 1")
        print(json.dumps({"runtime_status": rows[0][0] if rows else None}))
        return
    if scenario.startswith("agency-"):
        kernel = _kernel(root)
        kernel.start()
        attempts = state.fetch_all("SELECT attempt_id FROM phase6_execution_attempts")
        decisions = state.fetch_all(
            "SELECT decision_state, payload FROM phase6_recovery_decisions"
        )
        count = (root / "executor-entered.txt").read_text().splitlines() if (root / "executor-entered.txt").exists() else []
        outcomes = state.fetch_all("SELECT outcome_revision_id FROM phase6_outcome_revisions")
        plans = state.fetch_all("SELECT plan_id FROM phase6_action_plans")
        approvals = state.fetch_all("SELECT approval_id FROM phase6_approvals")
        print(json.dumps({
            "plans": len(plans),
            "approvals": len(approvals),
            "attempts": len(attempts),
            "decisions": [json.loads(row[1]).get("recovery_decision", row[0]) for row in decisions],
            "decision_rows": len(decisions),
            "executor_entries": len(count),
            "outcomes": len(outcomes),
            "effect_exists": (root / "simulated-effect.txt").exists(),
        }))
        kernel.shutdown()
        return
    raise SystemExit(f"unsupported inspection scenario: {scenario}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "inspect"))
    parser.add_argument("root", type=Path)
    parser.add_argument("scenario")
    args = parser.parse_args()
    if args.mode == "run":
        run(args.root, args.scenario)
    else:
        inspect(args.root, args.scenario)
    return 0


if __name__ == "__main__":
    sys.exit(main())
