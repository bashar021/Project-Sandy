from __future__ import annotations

import pytest

from src.sandy.self.goals import GoalsError, GoalsService, Motivation, Value


def test_value_create_update_bounds_and_serialize(goals_service: GoalsService):
    value = goals_service.create_value(
        "privacy",
        importance=85,
        source="explicit",
        value_id="value-privacy",
    )
    assert value.importance == 85
    updated = goals_service.update_value(value.value_id, importance=90)
    assert updated.importance == 90
    restored = Value.from_dict(updated.to_dict())
    assert restored == updated
    with pytest.raises(GoalsError, match="importance"):
        goals_service.create_value("x", importance=101)


def test_motivation_create_update_provenance(goals_service: GoalsService):
    motivation = goals_service.create_motivation(
        "Saves time on repetitive work",
        source="explicit",
        strength=70,
        motivation_id="motivation-time",
    )
    assert motivation.source == "explicit"
    updated = goals_service.update_motivation(motivation.motivation_id, strength=75)
    assert updated.strength == 75
    restored = Motivation.from_dict(updated.to_dict())
    assert restored == updated
    with pytest.raises(GoalsError, match="strength"):
        goals_service.create_motivation("x", strength=-1)
