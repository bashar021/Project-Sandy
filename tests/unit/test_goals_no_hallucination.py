from __future__ import annotations

from src.sandy.self.goals import GoalsService


def test_no_invented_motivation_explanation(goals_service: GoalsService):
    goal = goals_service.create_goal("Build Sandy", goal_id="goal-build")
    explanation = goals_service.explain_goal(goal.goal_id)
    assert explanation["why_important"] == [
        "No motivation is currently recorded."
    ]
    text = " ".join(explanation["why_important"]).lower()
    for banned in ("career", "money", "learning", "productivity", "personal growth"):
        assert banned not in text


def test_value_without_goal_does_not_invent_support(goals_service: GoalsService):
    value = goals_service.create_value("privacy", value_id="value-privacy")
    explanation = goals_service.explain_value(value.value_id)
    assert explanation["supported_goals"] == []
    assert explanation["summary"] == [
        "No associated goal is currently recorded."
    ]


def test_priority_reported_without_invented_why(goals_service: GoalsService):
    goal = goals_service.create_goal(
        "Project A",
        goal_id="goal-a",
        priority=80,
    )
    explanation = goals_service.explain_goal(goal.goal_id)
    assert explanation["priority"] == 80
    assert explanation["why_important"] == [
        "No motivation is currently recorded."
    ]
