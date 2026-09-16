from __future__ import annotations

import pytest

from src.sandy.self.goals import GoalNotFoundError, GoalsError, GoalsService, ValueNotFoundError


def test_goal_value_motivation_and_goal_links(goals_service: GoalsService):
    goal = goals_service.create_goal("Build Sandy", goal_id="goal-a", priority=80)
    value = goals_service.create_value("reliability", value_id="value-a", importance=90)
    motivation = goals_service.create_motivation(
        "User said finishing Phase 1 reduces stress",
        motivation_id="motivation-a",
        source="explicit",
    )
    goals_service.attach_value(goal.goal_id, value.value_id)
    goals_service.attach_motivation(goal.goal_id, motivation.motivation_id)

    assert [item.value_id for item in goals_service.list_goal_values(goal.goal_id)] == [
        "value-a"
    ]
    assert [
        item.motivation_id
        for item in goals_service.list_goal_motivations(goal.goal_id)
    ] == ["motivation-a"]

    other = goals_service.create_goal("Side quest", goal_id="goal-b")
    relationship = goals_service.goals.create_goal_relationship(
        goal.goal_id, "supports", other.goal_id
    )
    assert relationship.relationship_type == "supports"

    with pytest.raises(GoalsError, match="already exists"):
        goals_service.attach_value(goal.goal_id, value.value_id)
    with pytest.raises(GoalsError, match="Duplicate"):
        goals_service.goals.create_goal_relationship(
            goal.goal_id, "supports", other.goal_id
        )

    assert goals_service.detach_value(goal.goal_id, value.value_id) is True
    assert goals_service.detach_motivation(goal.goal_id, motivation.motivation_id) is True
    assert goals_service.goals.delete_goal_relationship(relationship.relationship_id)


def test_invalid_foreign_keys(goals_service: GoalsService):
    goal = goals_service.create_goal("A", goal_id="goal-fk")
    with pytest.raises(ValueNotFoundError):
        goals_service.attach_value(goal.goal_id, "missing-value")
    with pytest.raises(GoalNotFoundError):
        goals_service.attach_value("missing-goal", "whatever")


def test_delete_goal_cascades_links(goals_service: GoalsService):
    goal = goals_service.create_goal("Temp", goal_id="goal-cascade")
    value = goals_service.create_value("simplicity", value_id="value-cascade")
    motivation = goals_service.create_motivation(
        "Explicit reason", motivation_id="motivation-cascade"
    )
    goals_service.attach_value(goal.goal_id, value.value_id)
    goals_service.attach_motivation(goal.goal_id, motivation.motivation_id)
    other = goals_service.create_goal("Other", goal_id="goal-other")
    goals_service.goals.create_goal_relationship(
        goal.goal_id, "related_to", other.goal_id, relationship_id="rel-cascade"
    )
    goals_service.delete_goal(goal.goal_id)
    assert goals_service.get_goal("goal-cascade") is None
    assert goals_service.goals.list_goal_relationships("goal-other") == []
    assert goals_service.get_value("value-cascade") is not None
