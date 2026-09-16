from __future__ import annotations

from src.sandy.self.goals import GoalsService


def test_explicit_goal_conflict_detected(goals_service: GoalsService):
    a = goals_service.create_goal("Goal A", goal_id="goal-a")
    b = goals_service.create_goal("Goal B", goal_id="goal-b")
    goals_service.goals.create_goal_relationship(
        a.goal_id, "conflicts_with", b.goal_id
    )
    conflicts = goals_service.detect_conflicts()
    assert any("conflicts_with" in item for item in conflicts)


def test_value_conflict_on_shared_goal(goals_service: GoalsService):
    goal = goals_service.create_goal("Balanced Goal", goal_id="goal-shared")
    speed = goals_service.create_value("speed", value_id="value-speed")
    quality = goals_service.create_value("quality", value_id="value-quality")
    goals_service.values.create_value_relationship(
        speed.value_id, "conflicts_with", quality.value_id
    )
    goals_service.attach_value(goal.goal_id, speed.value_id)
    goals_service.attach_value(goal.goal_id, quality.value_id)
    conflicts = goals_service.detect_conflicts()
    assert any("Balanced Goal" in item for item in conflicts)


def test_unrelated_goals_do_not_conflict(goals_service: GoalsService):
    goals_service.create_goal("A", goal_id="goal-a")
    goals_service.create_goal("B", goal_id="goal-b")
    assert goals_service.detect_conflicts() == []
