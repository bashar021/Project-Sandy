from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.agency.actions.agency import AgencyError, AgencyService
from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES


AGENT_STATUSES = frozenset({"active", "disabled", "archived"})
AGENT_TASK_STATUSES = frozenset(
    {"proposed", "approved", "running", "succeeded", "failed", "cancelled"}
)
AGENT_SOURCES = frozenset(PROVENANCE_SOURCES) | frozenset({"builtin", "user", "test"})
MAX_DELEGATION_HARD_CAP = 2
MAX_ITERATIONS_HARD_CAP = 5


class AgentError(ValueError):
    """Raised for invalid agent operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise AgentError("input/output must be a JSON object")
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError) as exc:
        raise AgentError("value must be JSON-serializable") from exc


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    name: str
    description: str
    role: str
    status: str
    allowed_capability_ids: tuple[str, ...]
    allowed_operation_types: tuple[str, ...]
    max_delegation_depth: int
    max_iterations: int
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["allowed_capability_ids"] = list(self.allowed_capability_ids)
        payload["allowed_operation_types"] = list(self.allowed_operation_types)
        return payload


@dataclass(frozen=True)
class AgentTask:
    agent_task_id: str
    agent_id: str
    parent_agent_task_id: str | None
    description: str
    input: dict[str, Any]
    goal_ids: tuple[str, ...]
    plan_id: str | None
    step_id: str | None
    decision_id: str | None
    reasoning_record_id: str | None
    status: str
    max_iterations: int
    current_iteration: int
    delegation_depth: int
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["goal_ids"] = list(self.goal_ids)
        return payload


@dataclass(frozen=True)
class AgentTaskResult:
    agent_task_id: str
    success: bool
    summary: str
    output: dict[str, Any]
    action_ids: tuple[str, ...]
    reasoning_record_ids: tuple[str, ...]
    plan_ids: tuple[str, ...]
    error: str | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["action_ids"] = list(self.action_ids)
        payload["reasoning_record_ids"] = list(self.reasoning_record_ids)
        payload["plan_ids"] = list(self.plan_ids)
        return payload


class AgentStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_definitions (
                agent_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL,
                status TEXT NOT NULL,
                allowed_capability_ids TEXT NOT NULL DEFAULT '[]',
                allowed_operation_types TEXT NOT NULL DEFAULT '[]',
                max_delegation_depth INTEGER NOT NULL,
                max_iterations INTEGER NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_agent_definitions_status
            ON agent_definitions (status)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_tasks (
                agent_task_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                parent_agent_task_id TEXT,
                description TEXT NOT NULL,
                input TEXT NOT NULL DEFAULT '{}',
                goal_ids TEXT NOT NULL DEFAULT '[]',
                plan_id TEXT,
                step_id TEXT,
                decision_id TEXT,
                reasoning_record_id TEXT,
                status TEXT NOT NULL,
                max_iterations INTEGER NOT NULL,
                current_iteration INTEGER NOT NULL DEFAULT 0,
                delegation_depth INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (agent_id) REFERENCES agent_definitions(agent_id),
                FOREIGN KEY (parent_agent_task_id)
                    REFERENCES agent_tasks(agent_task_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_agent_tasks_agent
            ON agent_tasks (agent_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_agent_tasks_status
            ON agent_tasks (status)
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_task_results (
                agent_task_id TEXT PRIMARY KEY,
                success INTEGER NOT NULL,
                summary TEXT NOT NULL,
                output TEXT NOT NULL DEFAULT '{}',
                action_ids TEXT NOT NULL DEFAULT '[]',
                reasoning_record_ids TEXT NOT NULL DEFAULT '[]',
                plan_ids TEXT NOT NULL DEFAULT '[]',
                error TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (agent_task_id) REFERENCES agent_tasks(agent_task_id)
            )
            """
        )

    def create_agent(
        self,
        agent_id: str,
        name: str,
        role: str,
        *,
        description: str = "",
        status: str = "active",
        allowed_capability_ids: list[str] | None = None,
        allowed_operation_types: list[str] | None = None,
        max_delegation_depth: int = 1,
        max_iterations: int = 3,
        source: str = "system",
    ) -> AgentDefinition:
        if not agent_id.strip():
            raise AgentError("agent_id must be non-empty")
        if self.get_agent(agent_id) is not None:
            raise AgentError(f"Agent already exists: {agent_id}")
        if not name.strip() or not role.strip():
            raise AgentError("name and role must be non-empty")
        if status not in AGENT_STATUSES:
            raise AgentError(f"Invalid status: {status}")
        if source not in AGENT_SOURCES:
            raise AgentError(f"Invalid source: {source}")
        if not (0 <= max_delegation_depth <= MAX_DELEGATION_HARD_CAP):
            raise AgentError(
                f"max_delegation_depth must be 0..{MAX_DELEGATION_HARD_CAP}"
            )
        if not (1 <= max_iterations <= MAX_ITERATIONS_HARD_CAP):
            raise AgentError(f"max_iterations must be 1..{MAX_ITERATIONS_HARD_CAP}")
        now = _now()
        agent = AgentDefinition(
            agent_id=agent_id.strip(),
            name=name.strip(),
            description=description,
            role=role.strip(),
            status=status,
            allowed_capability_ids=tuple(allowed_capability_ids or []),
            allowed_operation_types=tuple(allowed_operation_types or []),
            max_delegation_depth=max_delegation_depth,
            max_iterations=max_iterations,
            source=source,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO agent_definitions (
                agent_id, name, description, role, status,
                allowed_capability_ids, allowed_operation_types,
                max_delegation_depth, max_iterations, source,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent.agent_id,
                agent.name,
                agent.description,
                agent.role,
                agent.status,
                json.dumps(list(agent.allowed_capability_ids)),
                json.dumps(list(agent.allowed_operation_types)),
                agent.max_delegation_depth,
                agent.max_iterations,
                agent.source,
                agent.created_at,
                agent.updated_at,
            ),
        )
        return agent

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        row = self.state.fetch_one(
            """
            SELECT agent_id, name, description, role, status,
                   allowed_capability_ids, allowed_operation_types,
                   max_delegation_depth, max_iterations, source,
                   created_at, updated_at
            FROM agent_definitions WHERE agent_id = ?
            """,
            (agent_id,),
        )
        if row is None:
            return None
        return AgentDefinition(
            agent_id=row[0],
            name=row[1],
            description=row[2],
            role=row[3],
            status=row[4],
            allowed_capability_ids=tuple(json.loads(row[5] or "[]")),
            allowed_operation_types=tuple(json.loads(row[6] or "[]")),
            max_delegation_depth=row[7],
            max_iterations=row[8],
            source=row[9],
            created_at=row[10],
            updated_at=row[11],
        )

    def list_agents(self, *, status: str | None = None) -> list[AgentDefinition]:
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT agent_id, name, description, role, status,
                       allowed_capability_ids, allowed_operation_types,
                       max_delegation_depth, max_iterations, source,
                       created_at, updated_at
                FROM agent_definitions
                ORDER BY agent_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT agent_id, name, description, role, status,
                       allowed_capability_ids, allowed_operation_types,
                       max_delegation_depth, max_iterations, source,
                       created_at, updated_at
                FROM agent_definitions
                WHERE status = ?
                ORDER BY agent_id ASC
                """,
                (status,),
            )
        return [
            AgentDefinition(
                agent_id=row[0],
                name=row[1],
                description=row[2],
                role=row[3],
                status=row[4],
                allowed_capability_ids=tuple(json.loads(row[5] or "[]")),
                allowed_operation_types=tuple(json.loads(row[6] or "[]")),
                max_delegation_depth=row[7],
                max_iterations=row[8],
                source=row[9],
                created_at=row[10],
                updated_at=row[11],
            )
            for row in rows
        ]

    def set_status(self, agent_id: str, status: str) -> AgentDefinition:
        agent = self.get_agent(agent_id)
        if agent is None:
            raise AgentError(f"Unknown agent: {agent_id}")
        if status not in AGENT_STATUSES:
            raise AgentError(f"Invalid status: {status}")
        now = _now()
        self.state.execute(
            """
            UPDATE agent_definitions SET status=?, updated_at=? WHERE agent_id=?
            """,
            (status, now, agent_id),
        )
        updated = self.get_agent(agent_id)
        assert updated is not None
        return updated

    def create_task(
        self,
        agent_id: str,
        description: str,
        *,
        input_data: dict[str, Any] | None = None,
        parent_agent_task_id: str | None = None,
        goal_ids: list[str] | None = None,
        plan_id: str | None = None,
        step_id: str | None = None,
        decision_id: str | None = None,
        reasoning_record_id: str | None = None,
        max_iterations: int | None = None,
        agent_task_id: str | None = None,
    ) -> AgentTask:
        agent = self.get_agent(agent_id)
        if agent is None:
            raise AgentError(f"Unknown agent: {agent_id}")
        if agent.status != "active":
            raise AgentError(f"Agent is not active: {agent.status}")
        if not description.strip():
            raise AgentError("description must be non-empty")
        depth = 0
        if parent_agent_task_id is not None:
            parent = self.get_task(parent_agent_task_id)
            if parent is None:
                raise AgentError(f"Unknown parent task: {parent_agent_task_id}")
            depth = parent.delegation_depth + 1
            if depth > agent.max_delegation_depth:
                raise AgentError("Delegation depth limit exceeded")
        iterations = max_iterations if max_iterations is not None else agent.max_iterations
        if not (1 <= iterations <= MAX_ITERATIONS_HARD_CAP):
            raise AgentError(f"max_iterations must be 1..{MAX_ITERATIONS_HARD_CAP}")
        if agent_task_id is None:
            agent_task_id = f"agent-task-{uuid4().hex}"
        if self.get_task(agent_task_id) is not None:
            raise AgentError(f"Task already exists: {agent_task_id}")
        now = _now()
        task = AgentTask(
            agent_task_id=agent_task_id,
            agent_id=agent_id,
            parent_agent_task_id=parent_agent_task_id,
            description=description.strip(),
            input=_safe_dict(input_data),
            goal_ids=tuple(goal_ids or []),
            plan_id=plan_id,
            step_id=step_id,
            decision_id=decision_id,
            reasoning_record_id=reasoning_record_id,
            status="proposed",
            max_iterations=iterations,
            current_iteration=0,
            delegation_depth=depth,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO agent_tasks (
                agent_task_id, agent_id, parent_agent_task_id, description, input,
                goal_ids, plan_id, step_id, decision_id, reasoning_record_id,
                status, max_iterations, current_iteration, delegation_depth,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.agent_task_id,
                task.agent_id,
                task.parent_agent_task_id,
                task.description,
                json.dumps(task.input),
                json.dumps(list(task.goal_ids)),
                task.plan_id,
                task.step_id,
                task.decision_id,
                task.reasoning_record_id,
                task.status,
                task.max_iterations,
                task.current_iteration,
                task.delegation_depth,
                task.created_at,
                task.updated_at,
            ),
        )
        return task

    def get_task(self, agent_task_id: str) -> AgentTask | None:
        row = self.state.fetch_one(
            """
            SELECT agent_task_id, agent_id, parent_agent_task_id, description, input,
                   goal_ids, plan_id, step_id, decision_id, reasoning_record_id,
                   status, max_iterations, current_iteration, delegation_depth,
                   created_at, updated_at
            FROM agent_tasks WHERE agent_task_id = ?
            """,
            (agent_task_id,),
        )
        if row is None:
            return None
        return self._row_to_task(row)

    def list_tasks(
        self,
        *,
        status: str | None = None,
        agent_id: str | None = None,
        limit: int | None = None,
    ) -> list[AgentTask]:
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if agent_id is not None:
            clauses.append("agent_id = ?")
            params.append(agent_id)
        query = """
            SELECT agent_task_id, agent_id, parent_agent_task_id, description, input,
                   goal_ids, plan_id, step_id, decision_id, reasoning_record_id,
                   status, max_iterations, current_iteration, delegation_depth,
                   created_at, updated_at
            FROM agent_tasks
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC, agent_task_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_task(row) for row in rows]

    def update_task_status(
        self,
        agent_task_id: str,
        status: str,
        *,
        current_iteration: int | None = None,
    ) -> AgentTask:
        task = self.get_task(agent_task_id)
        if task is None:
            raise AgentError(f"Unknown task: {agent_task_id}")
        if status not in AGENT_TASK_STATUSES:
            raise AgentError(f"Invalid status: {status}")
        now = _now()
        iteration = (
            current_iteration if current_iteration is not None else task.current_iteration
        )
        self.state.execute(
            """
            UPDATE agent_tasks SET status=?, current_iteration=?, updated_at=?
            WHERE agent_task_id=?
            """,
            (status, iteration, now, agent_task_id),
        )
        updated = self.get_task(agent_task_id)
        assert updated is not None
        return updated

    def save_result(self, result: AgentTaskResult) -> AgentTaskResult:
        self.state.execute(
            """
            INSERT INTO agent_task_results (
                agent_task_id, success, summary, output, action_ids,
                reasoning_record_ids, plan_ids, error, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(agent_task_id) DO UPDATE SET
                success=excluded.success,
                summary=excluded.summary,
                output=excluded.output,
                action_ids=excluded.action_ids,
                reasoning_record_ids=excluded.reasoning_record_ids,
                plan_ids=excluded.plan_ids,
                error=excluded.error
            """,
            (
                result.agent_task_id,
                1 if result.success else 0,
                result.summary,
                json.dumps(result.output),
                json.dumps(list(result.action_ids)),
                json.dumps(list(result.reasoning_record_ids)),
                json.dumps(list(result.plan_ids)),
                result.error,
                result.created_at,
            ),
        )
        return result

    def get_result(self, agent_task_id: str) -> AgentTaskResult | None:
        row = self.state.fetch_one(
            """
            SELECT agent_task_id, success, summary, output, action_ids,
                   reasoning_record_ids, plan_ids, error, created_at
            FROM agent_task_results WHERE agent_task_id = ?
            """,
            (agent_task_id,),
        )
        if row is None:
            return None
        return AgentTaskResult(
            agent_task_id=row[0],
            success=bool(row[1]),
            summary=row[2],
            output=json.loads(row[3] or "{}"),
            action_ids=tuple(json.loads(row[4] or "[]")),
            reasoning_record_ids=tuple(json.loads(row[5] or "[]")),
            plan_ids=tuple(json.loads(row[6] or "[]")),
            error=row[7],
            created_at=row[8],
        )

    def _row_to_task(self, row: tuple[Any, ...]) -> AgentTask:
        return AgentTask(
            agent_task_id=row[0],
            agent_id=row[1],
            parent_agent_task_id=row[2],
            description=row[3],
            input=json.loads(row[4] or "{}"),
            goal_ids=tuple(json.loads(row[5] or "[]")),
            plan_id=row[6],
            step_id=row[7],
            decision_id=row[8],
            reasoning_record_id=row[9],
            status=row[10],
            max_iterations=row[11],
            current_iteration=row[12],
            delegation_depth=row[13],
            created_at=row[14],
            updated_at=row[15],
        )


class AgentService:
    """Bounded worker/agent orchestration. Never bypasses Agency."""

    def __init__(
        self,
        state: SandyState,
        agency: AgencyService,
        *,
        agent_execution_enabled: bool = True,
        max_agent_delegation_depth: int = 1,
        max_agent_iterations: int = 3,
        recent_agent_task_limit: int = 5,
        security_service: Any | None = None,
    ) -> None:
        self.state = state
        self.agency = agency
        self.store = AgentStore(state)
        self.agent_execution_enabled = agent_execution_enabled
        self.max_agent_delegation_depth = min(
            max(0, max_agent_delegation_depth), MAX_DELEGATION_HARD_CAP
        )
        self.max_agent_iterations = min(
            max(1, max_agent_iterations), MAX_ITERATIONS_HARD_CAP
        )
        self.recent_agent_task_limit = max(1, recent_agent_task_limit)
        self.security_service = security_service

    def initialize(self) -> None:
        self.store.initialize()

    def register_agent(self, *args: Any, **kwargs: Any) -> AgentDefinition:
        kwargs.setdefault("max_delegation_depth", self.max_agent_delegation_depth)
        kwargs.setdefault("max_iterations", self.max_agent_iterations)
        agent = self.store.create_agent(*args, **kwargs)
        if self.security_service is not None:
            from src.sandy.security.authorization.security import SYSTEM_PRINCIPAL_ID

            self.security_service.register_agent_principal(
                SYSTEM_PRINCIPAL_ID,
                agent.agent_id,
                list(agent.allowed_capability_ids),
            )
        return agent

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        return self.store.get_agent(agent_id)

    def list_agents(self, *, status: str | None = None) -> list[AgentDefinition]:
        return self.store.list_agents(status=status)

    def enable_agent(self, agent_id: str) -> AgentDefinition:
        return self.store.set_status(agent_id, "active")

    def disable_agent(self, agent_id: str) -> AgentDefinition:
        return self.store.set_status(agent_id, "disabled")

    def create_agent_task(self, *args: Any, **kwargs: Any) -> AgentTask:
        return self.store.create_task(*args, **kwargs)

    def inspect_agent_task(self, agent_task_id: str) -> dict[str, Any]:
        task = self.store.get_task(agent_task_id)
        if task is None:
            raise AgentError(f"Unknown task: {agent_task_id}")
        agent = self.store.get_agent(task.agent_id)
        result = self.store.get_result(agent_task_id)
        return {
            "task": task.to_dict(),
            "agent": agent.to_dict() if agent else None,
            "result": result.to_dict() if result else None,
            "note": "Agent tasks do not execute on creation.",
        }

    def approve_agent_task(self, agent_task_id: str) -> AgentTask:
        task = self._require_task(agent_task_id)
        if task.status not in {"proposed"}:
            raise AgentError(f"Cannot approve from status: {task.status}")
        return self.store.update_task_status(agent_task_id, "approved")

    def cancel_agent_task(self, agent_task_id: str) -> AgentTask:
        task = self._require_task(agent_task_id)
        if task.status in {"succeeded", "failed", "cancelled", "running"}:
            raise AgentError(f"Cannot cancel from status: {task.status}")
        return self.store.update_task_status(agent_task_id, "cancelled")

    def run_agent_task(self, agent_task_id: str) -> AgentTaskResult:
        if not self.agent_execution_enabled:
            raise AgentError("Agent execution is disabled")
        task = self._require_task(agent_task_id)
        agent = self.store.get_agent(task.agent_id)
        if agent is None or agent.status != "active":
            raise AgentError("Agent is not active")
        if task.status in {"cancelled", "succeeded", "failed"}:
            raise AgentError(f"Cannot run from status: {task.status}")
        if task.status == "proposed":
            task = self.store.update_task_status(agent_task_id, "approved")
        if task.current_iteration >= task.max_iterations:
            raise AgentError("Iteration limit exceeded")
        if task.delegation_depth > agent.max_delegation_depth:
            raise AgentError("Delegation depth limit exceeded")

        task = self.store.update_task_status(
            agent_task_id,
            "running",
            current_iteration=task.current_iteration + 1,
        )

        action_ids: list[str] = []
        reasoning_ids = (
            [task.reasoning_record_id] if task.reasoning_record_id else []
        )
        plan_ids = [task.plan_id] if task.plan_id else []
        output: dict[str, Any] = {"task": task.description}
        error: str | None = None
        success = True

        capability_id = task.input.get("capability_id")
        if capability_id is not None:
            if capability_id not in agent.allowed_capability_ids:
                success = False
                error = "Agent is not allowed to use this capability"
            else:
                try:
                    principal_id = f"agent:{agent.agent_id}"
                    if self.security_service is not None:
                        from src.sandy.security.authorization.security import SYSTEM_PRINCIPAL_ID

                        # Ensure agent principal exists with allowlist grants.
                        self.security_service.register_agent_principal(
                            SYSTEM_PRINCIPAL_ID,
                            agent.agent_id,
                            list(agent.allowed_capability_ids),
                        )
                        decision = self.security_service.authorize(
                            principal_id,
                            "execute",
                            f"capability:{capability_id}",
                        )
                        if not decision.allowed:
                            self.security_service.record_event(
                                "agent_authorization_denied",
                                reason=decision.reason,
                                principal_id=principal_id,
                                resource=f"capability:{capability_id}",
                                operation="execute",
                                decision="denied",
                            )
                            raise AgentError(decision.reason)
                    validation = self.agency.check_capability_available(
                        str(capability_id)
                    )
                    if not validation.available:
                        success = False
                        error = validation.reason
                    else:
                        parameters = task.input.get("parameters") or {}
                        if not isinstance(parameters, dict):
                            raise AgentError("parameters must be an object")
                        intent = self.agency.create_intent(
                            f"Agent task: {task.description}",
                            str(task.input.get("operation") or "agent_action"),
                            str(capability_id),
                            reason=f"agent:{agent.agent_id}",
                            goal_ids=list(task.goal_ids),
                            plan_id=task.plan_id,
                            step_id=task.step_id,
                            decision_id=task.decision_id,
                            reasoning_record_id=task.reasoning_record_id,
                            parameters=parameters,
                            source="system",
                        )
                        action = self.agency.create_action(
                            intent.intent_id,
                            requested_by=f"agent:{agent.agent_id}",
                        )
                        action_ids.append(action.action_id)
                        if action.approval_required:
                            # Agents cannot approve their own high-risk actions.
                            success = False
                            error = (
                                "Action requires approval; agents cannot self-approve"
                            )
                            output["action_status"] = action.status
                        else:
                            outcome = self.agency.execute_action(action.action_id)
                            output["outcome"] = outcome.to_dict()
                            success = bool(outcome.success and outcome.executed)
                            if not success:
                                error = outcome.error_message or "Action failed"
                except (AgencyError, AgentError) as exc:
                    success = False
                    error = str(exc)

        # Deny agent spawning / permission escalation attempts via input.
        if task.input.get("create_agent") or task.input.get("modify_permissions"):
            success = False
            error = "Agents cannot spawn agents or modify permissions"
        if task.input.get("change_trust_level") or task.input.get("become_system"):
            success = False
            error = "Agents cannot escalate trust or become system"
            if self.security_service is not None:
                self.security_service.record_event(
                    "agent_authorization_denied",
                    reason=error,
                    principal_id=f"agent:{agent.agent_id}",
                    operation="change_trust",
                    resource="principal",
                    decision="denied",
                )

        result = AgentTaskResult(
            agent_task_id=agent_task_id,
            success=success,
            summary=(
                "Agent task succeeded"
                if success
                else f"Agent task failed: {error or 'unknown'}"
            ),
            output=output,
            action_ids=tuple(action_ids),
            reasoning_record_ids=tuple(reasoning_ids),
            plan_ids=tuple(plan_ids),
            error=error,
            created_at=_now(),
        )
        self.store.save_result(result)
        self.store.update_task_status(
            agent_task_id, "succeeded" if success else "failed"
        )
        return result

    def explain_agent(self, agent_id: str) -> dict[str, Any]:
        agent = self.store.get_agent(agent_id)
        if agent is None:
            raise AgentError(f"Unknown agent: {agent_id}")
        tasks = self.store.list_tasks(agent_id=agent_id, limit=10)
        return {
            "agent": agent.to_dict(),
            "allowed_capability_ids": list(agent.allowed_capability_ids),
            "recent_tasks": [item.to_dict() for item in tasks],
            "note": "Permissions are explicit; role names do not grant capabilities.",
        }

    def context_slice(self) -> dict[str, Any]:
        return {
            "active_agents": self.store.list_agents(status="active"),
            "active_agent_tasks": self.store.list_tasks(
                status="running", limit=self.recent_agent_task_limit
            )
            + self.store.list_tasks(
                status="approved", limit=self.recent_agent_task_limit
            ),
        }

    def _require_task(self, agent_task_id: str) -> AgentTask:
        task = self.store.get_task(agent_task_id)
        if task is None:
            raise AgentError(f"Unknown task: {agent_task_id}")
        return task
