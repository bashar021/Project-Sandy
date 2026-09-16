from __future__ import annotations

import pytest

from src.sandy.self.goals import Goal, GoalsError, GoalsService


def test_valid_goal_create_and_serialize(goals_service: GoalsService):
    goal = goals_service.create_goal(
        "Build Sandy",
        description="Phase 1 foundation",
        priority=80,
        progress=0.25,
        source="explicit",
        goal_id="goal-sandy",
    )
    assert goal.name == "Build Sandy"
    assert goal.priority == 80
    assert goal.progress == 0.25
    assert goal.source == "explicit"
    payload = goal.to_dict()
    restored = Goal.from_dict(payload)
    assert restored == goal


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"name": "   "}, "name"),
        ({"name": "X", "status": "flying"}, "status"),
        ({"name": "X", "priority": 120}, "priority"),
        ({"name": "X", "progress": 1.5}, "progress"),
        ({"name": "X", "temporal_class": "forever"}, "temporal"),
        ({"name": "X", "source": "telepathy"}, "provenance"),
    ],
)
def test_goal_validation(goals_service: GoalsService, kwargs: dict, match: str):
    with pytest.raises(GoalsError, match=match):
        goals_service.create_goal(**kwargs)


def test_goal_lifecycle_progress_priority(goals_service: GoalsService):
    goal = goals_service.create_goal("Ship layer", goal_id="goal-life", priority=40)
    paused = goals_service.update_goal(goal.goal_id, status="paused")
    assert paused.status == "paused"
    updated = goals_service.update_goal(
        goal.goal_id,
        status="active",
        progress=0.6,
        priority=90,
    )
    assert updated.progress == 0.6
    assert updated.priority == 90
    completed = goals_service.update_goal(goal.goal_id, status="completed", progress=1.0)
    assert completed.status == "completed"
    cancelled = goals_service.create_goal("Temp", goal_id="goal-cancel")
    goals_service.update_goal(cancelled.goal_id, status="cancelled")
    archived = goals_service.create_goal("Old", goal_id="goal-arch")
    goals_service.update_goal(archived.goal_id, status="archived")
    assert goals_service.get_goal("goal-arch").status == "archived"
