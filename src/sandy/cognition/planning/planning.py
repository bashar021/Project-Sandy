from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES


PLAN_STATUSES = frozenset(
    {"draft", "active", "paused", "blocked", "completed", "cancelled", "archived"}
)
STEP_STATUSES = frozenset(
    {"pending", "ready", "in_progress", "blocked", "completed", "cancelled"}
)
DECISION_STATUSES = frozenset({"open", "decided", "deferred", "cancelled"})
PREDICTION_STATUSES = frozenset(
    {"active", "confirmed", "disconfirmed", "expired", "cancelled"}
)
PREDICTION_TYPES = frozenset(
    {"outcome", "completion", "risk", "dependency", "decision", "plan"}
)
PREDICTION_HORIZONS = frozenset(
    {"immediate", "short_term", "medium_term", "long_term", "specific_date"}
)


class PlanningError(ValueError):
    """Raised for invalid planning/decision/prediction operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp_int(value: int, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise PlanningError(f"{label} must be an integer")
    if value < 0 or value > 100:
        raise PlanningError(f"{label} must be between 0 and 100")
    return value


def _clamp_confidence(value: float) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError) as exc:
        raise PlanningError("confidence must be a number") from exc
    if confidence < 0.0 or confidence > 1.0:
        raise PlanningError("confidence must be between 0.0 and 1.0")
    return confidence


def _json_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, str):
        data = json.loads(value)
    else:
        data = value
    if not isinstance(data, list):
        raise PlanningError("expected a JSON list")
    return list(data)


def _string_list(value: Any) -> list[str]:
    items = _json_list(value)
    if not all(isinstance(item, str) for item in items):
        raise PlanningError("expected a list of strings")
    return items


@dataclass(frozen=True)
class Plan:
    plan_id: str
    name: str
    description: str
    goal_ids: tuple[str, ...]
    status: str
    priority: int
    source: str
    constraints: tuple[str, ...]
    assumptions: tuple[str, ...]
    created_at: str
    updated_at: str
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["goal_ids"] = list(self.goal_ids)
        payload["constraints"] = list(self.constraints)
        payload["assumptions"] = list(self.assumptions)
        return payload


@dataclass(frozen=True)
class PlanStep:
    step_id: str
    plan_id: str
    name: str
    description: str
    status: str
    sequence: int
    priority: int
    related_goal_ids: tuple[str, ...]
    related_entity_ids: tuple[str, ...]
    constraints: tuple[str, ...]
    assumptions: tuple[str, ...]
    created_at: str
    updated_at: str
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["related_goal_ids"] = list(self.related_goal_ids)
        payload["related_entity_ids"] = list(self.related_entity_ids)
        payload["constraints"] = list(self.constraints)
        payload["assumptions"] = list(self.assumptions)
        return payload


@dataclass(frozen=True)
class Decision:
    decision_id: str
    question: str
    status: str
    goal_ids: tuple[str, ...]
    selected_option_id: str | None
    reasoning_record_id: str | None
    constraints: tuple[str, ...]
    assumptions: tuple[str, ...]
    confidence: float
    rationale: str
    conflicted: bool
    created_at: str
    updated_at: str
    resolved_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["goal_ids"] = list(self.goal_ids)
        payload["constraints"] = list(self.constraints)
        payload["assumptions"] = list(self.assumptions)
        return payload


@dataclass(frozen=True)
class DecisionOption:
    option_id: str
    decision_id: str
    name: str
    description: str
    priority_score: float
    advantages: tuple[str, ...]
    disadvantages: tuple[str, ...]
    risks: tuple[str, ...]
    constraints: tuple[str, ...]
    prediction_ids: tuple[str, ...]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["advantages"] = list(self.advantages)
        payload["disadvantages"] = list(self.disadvantages)
        payload["risks"] = list(self.risks)
        payload["constraints"] = list(self.constraints)
        payload["prediction_ids"] = list(self.prediction_ids)
        return payload


@dataclass(frozen=True)
class DecisionFactor:
    factor_id: str
    decision_id: str
    option_id: str
    factor_name: str
    weight: float
    option_value: float
    reason: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Prediction:
    prediction_id: str
    subject: str
    description: str
    prediction_type: str
    expected_outcome: str
    confidence: float
    horizon: str
    assumptions: tuple[str, ...]
    status: str
    created_at: str
    updated_at: str
    supporting_reasoning_record_id: str | None = None
    related_plan_id: str | None = None
    related_step_id: str | None = None
    related_decision_id: str | None = None
    horizon_date: str | None = None
    resolved_at: str | None = None
    actual_outcome: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["assumptions"] = list(self.assumptions)
        return payload


class PlanStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS plans (
                plan_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                goal_ids TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL,
                priority INTEGER NOT NULL,
                source TEXT NOT NULL,
                constraints TEXT NOT NULL DEFAULT '[]',
                assumptions TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS plan_steps (
                step_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                priority INTEGER NOT NULL,
                related_goal_ids TEXT NOT NULL DEFAULT '[]',
                related_entity_ids TEXT NOT NULL DEFAULT '[]',
                constraints TEXT NOT NULL DEFAULT '[]',
                assumptions TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY (plan_id) REFERENCES plans(plan_id) ON DELETE CASCADE,
                UNIQUE (plan_id, sequence)
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS plan_step_dependencies (
                dependency_id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                step_id TEXT NOT NULL,
                depends_on_step_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (plan_id) REFERENCES plans(plan_id) ON DELETE CASCADE,
                FOREIGN KEY (step_id) REFERENCES plan_steps(step_id) ON DELETE CASCADE,
                FOREIGN KEY (depends_on_step_id)
                    REFERENCES plan_steps(step_id) ON DELETE CASCADE,
                UNIQUE (step_id, depends_on_step_id)
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_plans_status ON plans (status)"
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_plan_steps_plan ON plan_steps (plan_id)"
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_plan_steps_status ON plan_steps (status)"
        )

    def create_plan(
        self,
        name: str,
        *,
        description: str = "",
        goal_ids: list[str] | None = None,
        status: str = "draft",
        priority: int = 50,
        source: str = "explicit",
        constraints: list[str] | None = None,
        assumptions: list[str] | None = None,
        plan_id: str | None = None,
    ) -> Plan:
        if not isinstance(name, str) or not name.strip():
            raise PlanningError("Plan name must be non-empty")
        if status not in PLAN_STATUSES:
            raise PlanningError(f"Invalid plan status: {status}")
        if source not in PROVENANCE_SOURCES:
            raise PlanningError(f"Invalid provenance source: {source}")
        priority = _clamp_int(priority, "priority")
        goal_ids = goal_ids or []
        constraints = constraints or []
        assumptions = assumptions or []
        if not all(isinstance(item, str) and item for item in goal_ids):
            raise PlanningError("goal_ids must be non-empty strings")
        if not all(isinstance(item, str) for item in constraints + assumptions):
            raise PlanningError("constraints/assumptions must be strings")
        if plan_id is None:
            plan_id = f"plan-{uuid4().hex}"
        if self.get_plan(plan_id) is not None:
            raise PlanningError(f"Plan already exists: {plan_id}")
        now = _now()
        plan = Plan(
            plan_id=plan_id,
            name=name.strip(),
            description=description,
            goal_ids=tuple(goal_ids),
            status=status,
            priority=priority,
            source=source,
            constraints=tuple(constraints),
            assumptions=tuple(assumptions),
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO plans (
                plan_id, name, description, goal_ids, status, priority, source,
                constraints, assumptions, created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                plan.plan_id,
                plan.name,
                plan.description,
                json.dumps(list(plan.goal_ids)),
                plan.status,
                plan.priority,
                plan.source,
                json.dumps(list(plan.constraints)),
                json.dumps(list(plan.assumptions)),
                plan.created_at,
                plan.updated_at,
                None,
            ),
        )
        return plan

    def get_plan(self, plan_id: str) -> Plan | None:
        row = self.state.fetch_one(
            """
            SELECT plan_id, name, description, goal_ids, status, priority, source,
                   constraints, assumptions, created_at, updated_at, completed_at
            FROM plans WHERE plan_id = ?
            """,
            (plan_id,),
        )
        if row is None:
            return None
        return self._row_to_plan(row)

    def require_plan(self, plan_id: str) -> Plan:
        plan = self.get_plan(plan_id)
        if plan is None:
            raise PlanningError(f"Unknown plan: {plan_id}")
        return plan

    def list_plans(self, *, status: str | None = None) -> list[Plan]:
        if status is not None and status not in PLAN_STATUSES:
            raise PlanningError(f"Invalid plan status: {status}")
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT plan_id, name, description, goal_ids, status, priority, source,
                       constraints, assumptions, created_at, updated_at, completed_at
                FROM plans
                ORDER BY priority DESC, updated_at DESC, plan_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT plan_id, name, description, goal_ids, status, priority, source,
                       constraints, assumptions, created_at, updated_at, completed_at
                FROM plans
                WHERE status = ?
                ORDER BY priority DESC, updated_at DESC, plan_id ASC
                """,
                (status,),
            )
        return [self._row_to_plan(row) for row in rows]

    def update_plan(self, plan_id: str, **kwargs: Any) -> Plan:
        plan = self.require_plan(plan_id)
        name = kwargs.get("name", plan.name)
        if not isinstance(name, str) or not name.strip():
            raise PlanningError("Plan name must be non-empty")
        description = kwargs.get("description", plan.description)
        status = kwargs.get("status", plan.status)
        if status not in PLAN_STATUSES:
            raise PlanningError(f"Invalid plan status: {status}")
        priority = _clamp_int(kwargs.get("priority", plan.priority), "priority")
        source = kwargs.get("source", plan.source)
        if source not in PROVENANCE_SOURCES:
            raise PlanningError(f"Invalid provenance source: {source}")
        goal_ids = kwargs.get("goal_ids", list(plan.goal_ids))
        constraints = kwargs.get("constraints", list(plan.constraints))
        assumptions = kwargs.get("assumptions", list(plan.assumptions))
        completed_at = plan.completed_at
        if status == "completed" and completed_at is None:
            completed_at = _now()
        if status != "completed":
            completed_at = None if "status" in kwargs else plan.completed_at
        updated_at = _now()
        self.state.execute(
            """
            UPDATE plans
            SET name=?, description=?, goal_ids=?, status=?, priority=?, source=?,
                constraints=?, assumptions=?, updated_at=?, completed_at=?
            WHERE plan_id=?
            """,
            (
                name.strip(),
                description,
                json.dumps(list(goal_ids)),
                status,
                priority,
                source,
                json.dumps(list(constraints)),
                json.dumps(list(assumptions)),
                updated_at,
                completed_at,
                plan_id,
            ),
        )
        return self.require_plan(plan_id)

    def delete_plan(self, plan_id: str) -> bool:
        self.require_plan(plan_id)
        self.state.execute("DELETE FROM plans WHERE plan_id = ?", (plan_id,))
        return True

    def add_step(
        self,
        plan_id: str,
        name: str,
        *,
        description: str = "",
        status: str = "pending",
        sequence: int | None = None,
        priority: int = 50,
        related_goal_ids: list[str] | None = None,
        related_entity_ids: list[str] | None = None,
        constraints: list[str] | None = None,
        assumptions: list[str] | None = None,
        step_id: str | None = None,
    ) -> PlanStep:
        self.require_plan(plan_id)
        if not isinstance(name, str) or not name.strip():
            raise PlanningError("Step name must be non-empty")
        if status not in STEP_STATUSES:
            raise PlanningError(f"Invalid step status: {status}")
        priority = _clamp_int(priority, "priority")
        if sequence is None:
            row = self.state.fetch_one(
                "SELECT COALESCE(MAX(sequence), 0) FROM plan_steps WHERE plan_id = ?",
                (plan_id,),
            )
            sequence = int(row[0]) + 1 if row else 1
        if not isinstance(sequence, int) or sequence < 1:
            raise PlanningError("sequence must be an integer >= 1")
        if step_id is None:
            step_id = f"step-{uuid4().hex}"
        if self.get_step(step_id) is not None:
            raise PlanningError(f"Step already exists: {step_id}")
        now = _now()
        step = PlanStep(
            step_id=step_id,
            plan_id=plan_id,
            name=name.strip(),
            description=description,
            status=status,
            sequence=sequence,
            priority=priority,
            related_goal_ids=tuple(related_goal_ids or []),
            related_entity_ids=tuple(related_entity_ids or []),
            constraints=tuple(constraints or []),
            assumptions=tuple(assumptions or []),
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO plan_steps (
                step_id, plan_id, name, description, status, sequence, priority,
                related_goal_ids, related_entity_ids, constraints, assumptions,
                created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                step.step_id,
                step.plan_id,
                step.name,
                step.description,
                step.status,
                step.sequence,
                step.priority,
                json.dumps(list(step.related_goal_ids)),
                json.dumps(list(step.related_entity_ids)),
                json.dumps(list(step.constraints)),
                json.dumps(list(step.assumptions)),
                step.created_at,
                step.updated_at,
                None,
            ),
        )
        self.update_plan(plan_id)  # touch updated_at
        return step

    def get_step(self, step_id: str) -> PlanStep | None:
        row = self.state.fetch_one(
            """
            SELECT step_id, plan_id, name, description, status, sequence, priority,
                   related_goal_ids, related_entity_ids, constraints, assumptions,
                   created_at, updated_at, completed_at
            FROM plan_steps WHERE step_id = ?
            """,
            (step_id,),
        )
        if row is None:
            return None
        return self._row_to_step(row)

    def require_step(self, step_id: str) -> PlanStep:
        step = self.get_step(step_id)
        if step is None:
            raise PlanningError(f"Unknown step: {step_id}")
        return step

    def list_steps(self, plan_id: str) -> list[PlanStep]:
        self.require_plan(plan_id)
        rows = self.state.fetch_all(
            """
            SELECT step_id, plan_id, name, description, status, sequence, priority,
                   related_goal_ids, related_entity_ids, constraints, assumptions,
                   created_at, updated_at, completed_at
            FROM plan_steps
            WHERE plan_id = ?
            ORDER BY sequence ASC, step_id ASC
            """,
            (plan_id,),
        )
        return [self._row_to_step(row) for row in rows]

    def update_step(self, step_id: str, **kwargs: Any) -> PlanStep:
        step = self.require_step(step_id)
        name = kwargs.get("name", step.name)
        if not isinstance(name, str) or not name.strip():
            raise PlanningError("Step name must be non-empty")
        status = kwargs.get("status", step.status)
        if status not in STEP_STATUSES:
            raise PlanningError(f"Invalid step status: {status}")
        priority = _clamp_int(kwargs.get("priority", step.priority), "priority")
        completed_at = step.completed_at
        if status == "completed" and completed_at is None:
            completed_at = _now()
        if status != "completed" and "status" in kwargs:
            completed_at = None
        updated_at = _now()
        self.state.execute(
            """
            UPDATE plan_steps
            SET name=?, description=?, status=?, priority=?,
                related_goal_ids=?, related_entity_ids=?, constraints=?,
                assumptions=?, updated_at=?, completed_at=?
            WHERE step_id=?
            """,
            (
                name.strip(),
                kwargs.get("description", step.description),
                status,
                priority,
                json.dumps(list(kwargs.get("related_goal_ids", step.related_goal_ids))),
                json.dumps(
                    list(kwargs.get("related_entity_ids", step.related_entity_ids))
                ),
                json.dumps(list(kwargs.get("constraints", step.constraints))),
                json.dumps(list(kwargs.get("assumptions", step.assumptions))),
                updated_at,
                completed_at,
                step_id,
            ),
        )
        return self.require_step(step_id)

    def add_dependency(
        self,
        step_id: str,
        depends_on_step_id: str,
        *,
        dependency_id: str | None = None,
    ) -> str:
        step = self.require_step(step_id)
        dependency = self.require_step(depends_on_step_id)
        if step.plan_id != dependency.plan_id:
            raise PlanningError("Dependencies must be within the same plan")
        if step_id == depends_on_step_id:
            raise PlanningError("A step cannot depend on itself")
        existing = self.state.fetch_one(
            """
            SELECT dependency_id FROM plan_step_dependencies
            WHERE step_id = ? AND depends_on_step_id = ?
            """,
            (step_id, depends_on_step_id),
        )
        if existing is not None:
            raise PlanningError("Duplicate dependency already exists")
        # Tentatively check cycle.
        graph = self._dependency_graph(step.plan_id)
        graph.setdefault(step_id, set()).add(depends_on_step_id)
        if self._has_cycle(graph):
            raise PlanningError("Circular dependency detected")
        if dependency_id is None:
            dependency_id = f"dep-{uuid4().hex}"
        self.state.execute(
            """
            INSERT INTO plan_step_dependencies (
                dependency_id, plan_id, step_id, depends_on_step_id, created_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (dependency_id, step.plan_id, step_id, depends_on_step_id, _now()),
        )
        return dependency_id

    def list_dependencies(self, plan_id: str) -> list[tuple[str, str]]:
        self.require_plan(plan_id)
        rows = self.state.fetch_all(
            """
            SELECT step_id, depends_on_step_id
            FROM plan_step_dependencies
            WHERE plan_id = ?
            ORDER BY step_id ASC, depends_on_step_id ASC
            """,
            (plan_id,),
        )
        return [(row[0], row[1]) for row in rows]

    def get_dependencies_for_step(self, step_id: str) -> list[str]:
        self.require_step(step_id)
        rows = self.state.fetch_all(
            """
            SELECT depends_on_step_id
            FROM plan_step_dependencies
            WHERE step_id = ?
            ORDER BY depends_on_step_id ASC
            """,
            (step_id,),
        )
        return [row[0] for row in rows]

    def progress(self, plan_id: str) -> float:
        steps = self.list_steps(plan_id)
        if not steps:
            return 0.0
        completed = sum(1 for step in steps if step.status == "completed")
        return completed / len(steps)

    def ready_steps(self, plan_id: str) -> list[PlanStep]:
        steps = {step.step_id: step for step in self.list_steps(plan_id)}
        ready: list[PlanStep] = []
        for step in steps.values():
            if step.status not in {"pending", "ready"}:
                continue
            deps = self.get_dependencies_for_step(step.step_id)
            if any(dep_id not in steps for dep_id in deps):
                continue
            if any(steps[dep_id].status != "completed" for dep_id in deps):
                continue
            if any(
                marker.startswith("blocked:")
                or marker == "requires_information"
                for marker in step.constraints
            ):
                continue
            ready.append(step)
        ready.sort(key=lambda item: (item.sequence, item.step_id))
        return ready

    def blocked_steps(self, plan_id: str) -> list[PlanStep]:
        return [
            step
            for step in self.list_steps(plan_id)
            if step.status == "blocked"
            or any(
                marker.startswith("blocked:") or marker == "requires_information"
                for marker in step.constraints
            )
        ]

    def _dependency_graph(self, plan_id: str) -> dict[str, set[str]]:
        graph: dict[str, set[str]] = {step.step_id: set() for step in self.list_steps(plan_id)}
        for step_id, depends_on in self.list_dependencies(plan_id):
            graph.setdefault(step_id, set()).add(depends_on)
        return graph

    def _has_cycle(self, graph: dict[str, set[str]]) -> bool:
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(node: str) -> bool:
            if node in visiting:
                return True
            if node in visited:
                return False
            visiting.add(node)
            for nxt in graph.get(node, set()):
                if dfs(nxt):
                    return True
            visiting.remove(node)
            visited.add(node)
            return False

        return any(dfs(node) for node in graph)

    def _row_to_plan(self, row: tuple[Any, ...]) -> Plan:
        return Plan(
            plan_id=row[0],
            name=row[1],
            description=row[2],
            goal_ids=tuple(_string_list(row[3])),
            status=row[4],
            priority=int(row[5]),
            source=row[6],
            constraints=tuple(_string_list(row[7])),
            assumptions=tuple(_string_list(row[8])),
            created_at=row[9],
            updated_at=row[10],
            completed_at=row[11],
        )

    def _row_to_step(self, row: tuple[Any, ...]) -> PlanStep:
        return PlanStep(
            step_id=row[0],
            plan_id=row[1],
            name=row[2],
            description=row[3],
            status=row[4],
            sequence=int(row[5]),
            priority=int(row[6]),
            related_goal_ids=tuple(_string_list(row[7])),
            related_entity_ids=tuple(_string_list(row[8])),
            constraints=tuple(_string_list(row[9])),
            assumptions=tuple(_string_list(row[10])),
            created_at=row[11],
            updated_at=row[12],
            completed_at=row[13],
        )


class DecisionStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS decisions (
                decision_id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                status TEXT NOT NULL,
                goal_ids TEXT NOT NULL DEFAULT '[]',
                selected_option_id TEXT,
                reasoning_record_id TEXT,
                constraints TEXT NOT NULL DEFAULT '[]',
                assumptions TEXT NOT NULL DEFAULT '[]',
                confidence REAL NOT NULL DEFAULT 0.0,
                rationale TEXT NOT NULL DEFAULT '',
                conflicted INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                resolved_at TEXT
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS decision_options (
                option_id TEXT PRIMARY KEY,
                decision_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                priority_score REAL NOT NULL DEFAULT 0.0,
                advantages TEXT NOT NULL DEFAULT '[]',
                disadvantages TEXT NOT NULL DEFAULT '[]',
                risks TEXT NOT NULL DEFAULT '[]',
                constraints TEXT NOT NULL DEFAULT '[]',
                prediction_ids TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY (decision_id)
                    REFERENCES decisions(decision_id) ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS decision_factors (
                factor_id TEXT PRIMARY KEY,
                decision_id TEXT NOT NULL,
                option_id TEXT NOT NULL,
                factor_name TEXT NOT NULL,
                weight REAL NOT NULL,
                option_value REAL NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (decision_id)
                    REFERENCES decisions(decision_id) ON DELETE CASCADE,
                FOREIGN KEY (option_id)
                    REFERENCES decision_options(option_id) ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_decisions_status ON decisions (status)"
        )

    def create_decision(
        self,
        question: str,
        *,
        goal_ids: list[str] | None = None,
        constraints: list[str] | None = None,
        assumptions: list[str] | None = None,
        decision_id: str | None = None,
        conflicted: bool = False,
    ) -> Decision:
        if not isinstance(question, str) or not question.strip():
            raise PlanningError("Decision question must be non-empty")
        if decision_id is None:
            decision_id = f"decision-{uuid4().hex}"
        if self.get_decision(decision_id) is not None:
            raise PlanningError(f"Decision already exists: {decision_id}")
        now = _now()
        decision = Decision(
            decision_id=decision_id,
            question=question.strip(),
            status="open",
            goal_ids=tuple(goal_ids or []),
            selected_option_id=None,
            reasoning_record_id=None,
            constraints=tuple(constraints or []),
            assumptions=tuple(assumptions or []),
            confidence=0.0,
            rationale="",
            conflicted=conflicted,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO decisions (
                decision_id, question, status, goal_ids, selected_option_id,
                reasoning_record_id, constraints, assumptions, confidence,
                rationale, conflicted, created_at, updated_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                decision.decision_id,
                decision.question,
                decision.status,
                json.dumps(list(decision.goal_ids)),
                None,
                None,
                json.dumps(list(decision.constraints)),
                json.dumps(list(decision.assumptions)),
                decision.confidence,
                decision.rationale,
                1 if decision.conflicted else 0,
                decision.created_at,
                decision.updated_at,
                None,
            ),
        )
        return decision

    def get_decision(self, decision_id: str) -> Decision | None:
        row = self.state.fetch_one(
            """
            SELECT decision_id, question, status, goal_ids, selected_option_id,
                   reasoning_record_id, constraints, assumptions, confidence,
                   rationale, conflicted, created_at, updated_at, resolved_at
            FROM decisions WHERE decision_id = ?
            """,
            (decision_id,),
        )
        if row is None:
            return None
        return self._row_to_decision(row)

    def require_decision(self, decision_id: str) -> Decision:
        decision = self.get_decision(decision_id)
        if decision is None:
            raise PlanningError(f"Unknown decision: {decision_id}")
        return decision

    def list_decisions(self, *, status: str | None = None) -> list[Decision]:
        if status is not None and status not in DECISION_STATUSES:
            raise PlanningError(f"Invalid decision status: {status}")
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT decision_id, question, status, goal_ids, selected_option_id,
                       reasoning_record_id, constraints, assumptions, confidence,
                       rationale, conflicted, created_at, updated_at, resolved_at
                FROM decisions
                ORDER BY created_at ASC, decision_id ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT decision_id, question, status, goal_ids, selected_option_id,
                       reasoning_record_id, constraints, assumptions, confidence,
                       rationale, conflicted, created_at, updated_at, resolved_at
                FROM decisions
                WHERE status = ?
                ORDER BY created_at ASC, decision_id ASC
                """,
                (status,),
            )
        return [self._row_to_decision(row) for row in rows]

    def add_option(
        self,
        decision_id: str,
        name: str,
        *,
        description: str = "",
        advantages: list[str] | None = None,
        disadvantages: list[str] | None = None,
        risks: list[str] | None = None,
        constraints: list[str] | None = None,
        prediction_ids: list[str] | None = None,
        option_id: str | None = None,
    ) -> DecisionOption:
        self.require_decision(decision_id)
        if not isinstance(name, str) or not name.strip():
            raise PlanningError("Option name must be non-empty")
        if option_id is None:
            option_id = f"option-{uuid4().hex}"
        now = _now()
        option = DecisionOption(
            option_id=option_id,
            decision_id=decision_id,
            name=name.strip(),
            description=description,
            priority_score=0.0,
            advantages=tuple(advantages or []),
            disadvantages=tuple(disadvantages or []),
            risks=tuple(risks or []),
            constraints=tuple(constraints or []),
            prediction_ids=tuple(prediction_ids or []),
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO decision_options (
                option_id, decision_id, name, description, priority_score,
                advantages, disadvantages, risks, constraints, prediction_ids,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                option.option_id,
                option.decision_id,
                option.name,
                option.description,
                option.priority_score,
                json.dumps(list(option.advantages)),
                json.dumps(list(option.disadvantages)),
                json.dumps(list(option.risks)),
                json.dumps(list(option.constraints)),
                json.dumps(list(option.prediction_ids)),
                option.created_at,
            ),
        )
        return option

    def get_option(self, option_id: str) -> DecisionOption | None:
        row = self.state.fetch_one(
            """
            SELECT option_id, decision_id, name, description, priority_score,
                   advantages, disadvantages, risks, constraints, prediction_ids,
                   created_at
            FROM decision_options WHERE option_id = ?
            """,
            (option_id,),
        )
        if row is None:
            return None
        return self._row_to_option(row)

    def list_options(self, decision_id: str) -> list[DecisionOption]:
        self.require_decision(decision_id)
        rows = self.state.fetch_all(
            """
            SELECT option_id, decision_id, name, description, priority_score,
                   advantages, disadvantages, risks, constraints, prediction_ids,
                   created_at
            FROM decision_options
            WHERE decision_id = ?
            ORDER BY created_at ASC, option_id ASC
            """,
            (decision_id,),
        )
        return [self._row_to_option(row) for row in rows]

    def add_factor(
        self,
        decision_id: str,
        option_id: str,
        factor_name: str,
        weight: float,
        option_value: float,
        *,
        reason: str = "",
        factor_id: str | None = None,
    ) -> DecisionFactor:
        self.require_decision(decision_id)
        option = self.get_option(option_id)
        if option is None or option.decision_id != decision_id:
            raise PlanningError("Option does not belong to decision")
        if not isinstance(factor_name, str) or not factor_name.strip():
            raise PlanningError("factor_name must be non-empty")
        try:
            weight_f = float(weight)
            value_f = float(option_value)
        except (TypeError, ValueError) as exc:
            raise PlanningError("weight and option_value must be numbers") from exc
        if weight_f < 0:
            raise PlanningError("weight must be >= 0")
        if factor_id is None:
            factor_id = f"factor-{uuid4().hex}"
        now = _now()
        factor = DecisionFactor(
            factor_id=factor_id,
            decision_id=decision_id,
            option_id=option_id,
            factor_name=factor_name.strip(),
            weight=weight_f,
            option_value=value_f,
            reason=reason,
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO decision_factors (
                factor_id, decision_id, option_id, factor_name, weight,
                option_value, reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                factor.factor_id,
                factor.decision_id,
                factor.option_id,
                factor.factor_name,
                factor.weight,
                factor.option_value,
                factor.reason,
                factor.created_at,
            ),
        )
        return factor

    def list_factors(self, decision_id: str) -> list[DecisionFactor]:
        self.require_decision(decision_id)
        rows = self.state.fetch_all(
            """
            SELECT factor_id, decision_id, option_id, factor_name, weight,
                   option_value, reason, created_at
            FROM decision_factors
            WHERE decision_id = ?
            ORDER BY factor_name ASC, option_id ASC, factor_id ASC
            """,
            (decision_id,),
        )
        return [
            DecisionFactor(
                factor_id=row[0],
                decision_id=row[1],
                option_id=row[2],
                factor_name=row[3],
                weight=float(row[4]),
                option_value=float(row[5]),
                reason=row[6],
                created_at=row[7],
            )
            for row in rows
        ]

    def update_decision(self, decision_id: str, **kwargs: Any) -> Decision:
        decision = self.require_decision(decision_id)
        status = kwargs.get("status", decision.status)
        if status not in DECISION_STATUSES:
            raise PlanningError(f"Invalid decision status: {status}")
        confidence = _clamp_confidence(
            kwargs.get("confidence", decision.confidence)
        )
        selected = kwargs.get("selected_option_id", decision.selected_option_id)
        if selected is not None:
            option = self.get_option(selected)
            if option is None or option.decision_id != decision_id:
                raise PlanningError("selected_option_id must belong to decision")
        resolved_at = decision.resolved_at
        if status in {"decided", "cancelled", "deferred"} and resolved_at is None:
            resolved_at = _now()
        if status == "open" and "status" in kwargs:
            resolved_at = None
        updated_at = _now()
        self.state.execute(
            """
            UPDATE decisions
            SET status=?, selected_option_id=?, reasoning_record_id=?,
                constraints=?, assumptions=?, confidence=?, rationale=?,
                conflicted=?, updated_at=?, resolved_at=?
            WHERE decision_id=?
            """,
            (
                status,
                selected,
                kwargs.get("reasoning_record_id", decision.reasoning_record_id),
                json.dumps(
                    list(kwargs.get("constraints", decision.constraints))
                ),
                json.dumps(
                    list(kwargs.get("assumptions", decision.assumptions))
                ),
                confidence,
                kwargs.get("rationale", decision.rationale),
                1 if kwargs.get("conflicted", decision.conflicted) else 0,
                updated_at,
                resolved_at,
                decision_id,
            ),
        )
        # Update option scores if provided.
        scores = kwargs.get("option_scores")
        if isinstance(scores, dict):
            for option_id, score in scores.items():
                self.state.execute(
                    """
                    UPDATE decision_options
                    SET priority_score = ?
                    WHERE option_id = ? AND decision_id = ?
                    """,
                    (float(score), option_id, decision_id),
                )
        return self.require_decision(decision_id)

    def _row_to_decision(self, row: tuple[Any, ...]) -> Decision:
        return Decision(
            decision_id=row[0],
            question=row[1],
            status=row[2],
            goal_ids=tuple(_string_list(row[3])),
            selected_option_id=row[4],
            reasoning_record_id=row[5],
            constraints=tuple(_string_list(row[6])),
            assumptions=tuple(_string_list(row[7])),
            confidence=float(row[8]),
            rationale=row[9],
            conflicted=bool(row[10]),
            created_at=row[11],
            updated_at=row[12],
            resolved_at=row[13],
        )

    def _row_to_option(self, row: tuple[Any, ...]) -> DecisionOption:
        return DecisionOption(
            option_id=row[0],
            decision_id=row[1],
            name=row[2],
            description=row[3],
            priority_score=float(row[4]),
            advantages=tuple(_string_list(row[5])),
            disadvantages=tuple(_string_list(row[6])),
            risks=tuple(_string_list(row[7])),
            constraints=tuple(_string_list(row[8])),
            prediction_ids=tuple(_string_list(row[9])),
            created_at=row[10],
        )


class PredictionStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS predictions (
                prediction_id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                prediction_type TEXT NOT NULL,
                expected_outcome TEXT NOT NULL,
                confidence REAL NOT NULL,
                horizon TEXT NOT NULL,
                horizon_date TEXT,
                assumptions TEXT NOT NULL DEFAULT '[]',
                supporting_reasoning_record_id TEXT,
                related_plan_id TEXT,
                related_step_id TEXT,
                related_decision_id TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                resolved_at TEXT,
                actual_outcome TEXT
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_predictions_status ON predictions (status)"
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_predictions_plan
            ON predictions (related_plan_id)
            """
        )

    def create_prediction(
        self,
        subject: str,
        description: str,
        expected_outcome: str,
        *,
        prediction_type: str = "outcome",
        confidence: float = 0.5,
        horizon: str = "short_term",
        horizon_date: str | None = None,
        assumptions: list[str] | None = None,
        supporting_reasoning_record_id: str | None = None,
        related_plan_id: str | None = None,
        related_step_id: str | None = None,
        related_decision_id: str | None = None,
        prediction_id: str | None = None,
    ) -> Prediction:
        if not subject.strip() or not description.strip() or not expected_outcome.strip():
            raise PlanningError("subject/description/expected_outcome required")
        if prediction_type not in PREDICTION_TYPES:
            raise PlanningError(f"Invalid prediction type: {prediction_type}")
        if horizon not in PREDICTION_HORIZONS:
            raise PlanningError(f"Invalid prediction horizon: {horizon}")
        if horizon == "specific_date" and not horizon_date:
            raise PlanningError("specific_date horizon requires horizon_date")
        confidence = _clamp_confidence(confidence)
        if prediction_id is None:
            prediction_id = f"prediction-{uuid4().hex}"
        if self.get_prediction(prediction_id) is not None:
            raise PlanningError(f"Prediction already exists: {prediction_id}")
        now = _now()
        prediction = Prediction(
            prediction_id=prediction_id,
            subject=subject.strip(),
            description=description.strip(),
            prediction_type=prediction_type,
            expected_outcome=expected_outcome.strip(),
            confidence=confidence,
            horizon=horizon,
            assumptions=tuple(assumptions or []),
            status="active",
            created_at=now,
            updated_at=now,
            supporting_reasoning_record_id=supporting_reasoning_record_id,
            related_plan_id=related_plan_id,
            related_step_id=related_step_id,
            related_decision_id=related_decision_id,
            horizon_date=horizon_date,
        )
        self.state.execute(
            """
            INSERT INTO predictions (
                prediction_id, subject, description, prediction_type,
                expected_outcome, confidence, horizon, horizon_date, assumptions,
                supporting_reasoning_record_id, related_plan_id, related_step_id,
                related_decision_id, status, created_at, updated_at,
                resolved_at, actual_outcome
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prediction.prediction_id,
                prediction.subject,
                prediction.description,
                prediction.prediction_type,
                prediction.expected_outcome,
                prediction.confidence,
                prediction.horizon,
                prediction.horizon_date,
                json.dumps(list(prediction.assumptions)),
                prediction.supporting_reasoning_record_id,
                prediction.related_plan_id,
                prediction.related_step_id,
                prediction.related_decision_id,
                prediction.status,
                prediction.created_at,
                prediction.updated_at,
                None,
                None,
            ),
        )
        return prediction

    def get_prediction(self, prediction_id: str) -> Prediction | None:
        row = self.state.fetch_one(
            """
            SELECT prediction_id, subject, description, prediction_type,
                   expected_outcome, confidence, horizon, horizon_date, assumptions,
                   supporting_reasoning_record_id, related_plan_id, related_step_id,
                   related_decision_id, status, created_at, updated_at,
                   resolved_at, actual_outcome
            FROM predictions WHERE prediction_id = ?
            """,
            (prediction_id,),
        )
        if row is None:
            return None
        return self._row_to_prediction(row)

    def require_prediction(self, prediction_id: str) -> Prediction:
        prediction = self.get_prediction(prediction_id)
        if prediction is None:
            raise PlanningError(f"Unknown prediction: {prediction_id}")
        return prediction

    def list_predictions(
        self,
        *,
        status: str | None = None,
        related_plan_id: str | None = None,
        related_decision_id: str | None = None,
    ) -> list[Prediction]:
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            if status not in PREDICTION_STATUSES:
                raise PlanningError(f"Invalid prediction status: {status}")
            clauses.append("status = ?")
            params.append(status)
        if related_plan_id is not None:
            clauses.append("related_plan_id = ?")
            params.append(related_plan_id)
        if related_decision_id is not None:
            clauses.append("related_decision_id = ?")
            params.append(related_decision_id)
        query = """
            SELECT prediction_id, subject, description, prediction_type,
                   expected_outcome, confidence, horizon, horizon_date, assumptions,
                   supporting_reasoning_record_id, related_plan_id, related_step_id,
                   related_decision_id, status, created_at, updated_at,
                   resolved_at, actual_outcome
            FROM predictions
        """
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at ASC, prediction_id ASC"
        return [self._row_to_prediction(row) for row in self.state.fetch_all(query, tuple(params))]

    def resolve_prediction(
        self,
        prediction_id: str,
        status: str,
        actual_outcome: str,
    ) -> Prediction:
        if status not in {"confirmed", "disconfirmed", "expired", "cancelled"}:
            raise PlanningError(f"Invalid resolution status: {status}")
        if not isinstance(actual_outcome, str) or not actual_outcome.strip():
            raise PlanningError("actual_outcome must be non-empty")
        self.require_prediction(prediction_id)
        now = _now()
        self.state.execute(
            """
            UPDATE predictions
            SET status=?, actual_outcome=?, resolved_at=?, updated_at=?
            WHERE prediction_id=?
            """,
            (status, actual_outcome.strip(), now, now, prediction_id),
        )
        return self.require_prediction(prediction_id)

    def _row_to_prediction(self, row: tuple[Any, ...]) -> Prediction:
        return Prediction(
            prediction_id=row[0],
            subject=row[1],
            description=row[2],
            prediction_type=row[3],
            expected_outcome=row[4],
            confidence=float(row[5]),
            horizon=row[6],
            horizon_date=row[7],
            assumptions=tuple(_string_list(row[8])),
            supporting_reasoning_record_id=row[9],
            related_plan_id=row[10],
            related_step_id=row[11],
            related_decision_id=row[12],
            status=row[13],
            created_at=row[14],
            updated_at=row[15],
            resolved_at=row[16],
            actual_outcome=row[17],
        )


class PlanningService:
    """Coordinates plans without executing actions."""

    def __init__(
        self,
        plans: PlanStore,
        decisions: DecisionStore,
        predictions: PredictionStore,
        goals_service: Any | None = None,
        reasoning_engine: Any | None = None,
        max_context_plans: int = 5,
        max_open_decisions: int = 5,
        max_active_predictions: int = 5,
    ) -> None:
        self.plans = plans
        self.decisions = decisions
        self.predictions = predictions
        self.goals_service = goals_service
        self.reasoning_engine = reasoning_engine
        self.max_context_plans = max_context_plans
        self.max_open_decisions = max_open_decisions
        self.max_active_predictions = max_active_predictions

    def initialize(self) -> None:
        self.plans.initialize()
        self.decisions.initialize()
        self.predictions.initialize()

    def create_plan_from_goal(
        self,
        goal_id: str,
        *,
        name: str | None = None,
        description: str = "",
        plan_id: str | None = None,
    ) -> Plan:
        if self.goals_service is None:
            raise PlanningError("Goals service required to create plan from goal")
        goal = self.goals_service.get_goal(goal_id)
        if goal is None:
            raise PlanningError(f"Unknown goal: {goal_id}")
        return self.plans.create_plan(
            name=name or f"Plan for {goal.name}",
            description=description or f"Minimal plan skeleton for goal {goal.name}",
            goal_ids=[goal_id],
            status="draft",
            priority=goal.priority,
            source="explicit",
            plan_id=plan_id,
        )

    def evaluate_plan(self, plan_id: str) -> dict[str, Any]:
        plan = self.plans.require_plan(plan_id)
        steps = self.plans.list_steps(plan_id)
        ready = self.plans.ready_steps(plan_id)
        blocked = self.plans.blocked_steps(plan_id)
        deps = self.plans.list_dependencies(plan_id)
        predictions = self.predictions.list_predictions(
            status="active", related_plan_id=plan_id
        )
        blockers: list[str] = []
        for step in blocked:
            blockers.append(f"Step '{step.name}' is blocked")
        ready_ids = {item.step_id for item in ready}
        for step in steps:
            if step.status == "pending" and step.step_id not in ready_ids:
                deps = self.plans.get_dependencies_for_step(step.step_id)
                if deps:
                    blockers.append(
                        f"Step '{step.name}' waiting on incomplete dependencies"
                    )
            if "requires_information" in step.constraints:
                blockers.append(f"Step '{step.name}' requires_information")
        return {
            "plan": plan.to_dict(),
            "progress": self.plans.progress(plan_id),
            "completed_steps": [
                step.to_dict() for step in steps if step.status == "completed"
            ],
            "pending_steps": [
                step.to_dict() for step in steps if step.status == "pending"
            ],
            "ready_steps": [step.to_dict() for step in ready],
            "blocked_steps": [step.to_dict() for step in blocked],
            "dependency_status": [
                {"step_id": a, "depends_on_step_id": b} for a, b in deps
            ],
            "constraints": list(plan.constraints),
            "assumptions": list(plan.assumptions),
            "active_predictions": [item.to_dict() for item in predictions],
            "blockers": blockers,
        }

    def explain_plan(self, plan_id: str) -> dict[str, Any]:
        evaluation = self.evaluate_plan(plan_id)
        plan = self.plans.require_plan(plan_id)
        return {
            **evaluation,
            "goal_references": list(plan.goal_ids),
            "steps": [step.to_dict() for step in self.plans.list_steps(plan_id)],
        }

    def evaluate_decision(self, decision_id: str) -> dict[str, Any]:
        decision = self.decisions.require_decision(decision_id)
        options = self.decisions.list_options(decision_id)
        factors = self.decisions.list_factors(decision_id)
        scores: dict[str, float] = {option.option_id: 0.0 for option in options}
        factor_details: list[dict[str, Any]] = []
        for factor in factors:
            contribution = factor.weight * factor.option_value
            scores[factor.option_id] = scores.get(factor.option_id, 0.0) + contribution
            factor_details.append(
                {
                    **factor.to_dict(),
                    "contribution": contribution,
                    "formula": "weight * option_value",
                }
            )
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        uncertain = False
        selected = None
        if ranked:
            if len(ranked) > 1 and abs(ranked[0][1] - ranked[1][1]) < 1e-9:
                uncertain = True
            elif ranked[0][1] > 0:
                selected = ranked[0][0]
            else:
                uncertain = True
        return {
            "decision": decision.to_dict(),
            "options": [option.to_dict() for option in options],
            "factors": factor_details,
            "scores": scores,
            "ranked_option_ids": [item[0] for item in ranked],
            "recommended_option_id": None if uncertain else selected,
            "uncertain": uncertain or decision.conflicted,
            "conflicted": decision.conflicted,
        }

    def select_option(
        self,
        decision_id: str,
        option_id: str,
        *,
        rationale: str,
        reasoning_record_id: str | None = None,
        confidence: float | None = None,
    ) -> Decision:
        evaluation = self.evaluate_decision(decision_id)
        decision = self.decisions.require_decision(decision_id)
        if decision.conflicted:
            raise PlanningError("Cannot select option while decision is conflicted")
        if evaluation["uncertain"] and confidence is None:
            raise PlanningError(
                "Decision is uncertain; provide explicit confidence to force selection"
            )
        conf = (
            0.55
            if confidence is None
            else _clamp_confidence(confidence)
        )
        if evaluation["uncertain"]:
            conf = min(conf, 0.45)
        scores = evaluation["scores"]
        return self.decisions.update_decision(
            decision_id,
            status="decided",
            selected_option_id=option_id,
            reasoning_record_id=reasoning_record_id,
            confidence=conf,
            rationale=rationale,
            option_scores=scores,
        )

    def explain_decision(self, decision_id: str) -> dict[str, Any]:
        decision = self.decisions.require_decision(decision_id)
        evaluation = self.evaluate_decision(decision_id)
        predictions = self.predictions.list_predictions(
            related_decision_id=decision_id
        )
        return {
            "question": decision.question,
            "options": evaluation["options"],
            "factors": evaluation["factors"],
            "constraints": list(decision.constraints),
            "goals_considered": list(decision.goal_ids),
            "values_considered": [],  # filled by caller/context if needed
            "reasoning_reference": decision.reasoning_record_id,
            "selected_option": decision.selected_option_id,
            "confidence": decision.confidence,
            "rationale": decision.rationale,
            "uncertainties": (
                ["Options closely balanced or conflicted"]
                if evaluation["uncertain"]
                else []
            ),
            "predictions": [item.to_dict() for item in predictions],
            "scores": evaluation["scores"],
            "conflicted": decision.conflicted,
        }

    def explain_prediction(self, prediction_id: str) -> dict[str, Any]:
        prediction = self.predictions.require_prediction(prediction_id)
        return {
            "prediction": prediction.to_dict(),
            "expected_outcome": prediction.expected_outcome,
            "confidence": prediction.confidence,
            "horizon": prediction.horizon,
            "assumptions": list(prediction.assumptions),
            "supporting_reasoning_reference": prediction.supporting_reasoning_record_id,
            "related_plan": prediction.related_plan_id,
            "related_decision": prediction.related_decision_id,
            "actual_outcome": prediction.actual_outcome,
            "status": prediction.status,
        }

    def context_slice(
        self,
        *,
        relevant_goal_ids: set[str] | None = None,
    ) -> dict[str, Any]:
        relevant_goal_ids = relevant_goal_ids or set()
        active_plans = [
            plan
            for plan in self.plans.list_plans(status="active")
            if not relevant_goal_ids
            or any(goal_id in relevant_goal_ids for goal_id in plan.goal_ids)
        ][: self.max_context_plans]
        active_steps: list[PlanStep] = []
        blockers: list[str] = []
        for plan in active_plans:
            active_steps.extend(self.plans.ready_steps(plan.plan_id))
            evaluation = self.evaluate_plan(plan.plan_id)
            blockers.extend(evaluation["blockers"])
        open_decisions = self.decisions.list_decisions(status="open")[
            : self.max_open_decisions
        ]
        active_predictions = self.predictions.list_predictions(status="active")[
            : self.max_active_predictions
        ]
        return {
            "active_plans": active_plans,
            "active_plan_steps": active_steps[: self.max_context_plans * 3],
            "open_decisions": open_decisions,
            "active_predictions": active_predictions,
            "planning_blockers": blockers[:20],
        }
