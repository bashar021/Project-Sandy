from __future__ import annotations

from src.sandy.self.goals import GoalsService


def test_priority_ordering_and_high_priority(goals_service: GoalsService):
    goals_service.create_goal("Low", goal_id="goal-low", priority=20)
    goals_service.create_goal("High", goal_id="goal-high", priority=95)
    goals_service.create_goal("Mid", goal_id="goal-mid", priority=60)
    goals_service.create_goal(
        "Done", goal_id="goal-done", priority=100, status="completed"
    )

    active = goals_service.list_active_goals()
    assert [goal.goal_id for goal in active] == [
        "goal-high",
        "goal-mid",
        "goal-low",
    ]
    high = goals_service.list_high_priority_goals(threshold=70)
    assert [goal.goal_id for goal in high] == ["goal-high"]
