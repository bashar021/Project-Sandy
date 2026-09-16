from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from src.sandy.self.goals import GoalsService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_user_control_edit_attach_detach(goals_service: GoalsService):
    goal = goals_service.create_goal("Editable", goal_id="goal-edit", priority=40)
    value = goals_service.create_value("efficiency", value_id="value-edit")
    motivation = goals_service.create_motivation(
        "Explicitly saves time",
        motivation_id="motivation-edit",
    )
    goals_service.attach_value(goal.goal_id, value.value_id)
    goals_service.attach_motivation(goal.goal_id, motivation.motivation_id)
    goals_service.update_goal(goal.goal_id, priority=75, progress=0.4, status="paused")
    goals_service.update_value(value.value_id, importance=77)
    goals_service.update_motivation(motivation.motivation_id, strength=66)
    goals_service.detach_value(goal.goal_id, value.value_id)
    goals_service.detach_motivation(goal.goal_id, motivation.motivation_id)
    loaded = goals_service.get_goal(goal.goal_id)
    assert loaded is not None
    assert loaded.priority == 75
    assert loaded.progress == 0.4
    assert loaded.status == "paused"
    assert goals_service.list_goal_values(goal.goal_id) == []
    assert goals_service.list_goal_motivations(goal.goal_id) == []


PROCESS_ONE = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
goal = kernel.goals.create_goal(
    "Persist Goal",
    goal_id="goal-persist",
    priority=82,
    progress=0.3,
    source="explicit",
)
value = kernel.goals.create_value(
    "privacy", importance=91, value_id="value-persist", source="memory"
)
motivation = kernel.goals.create_motivation(
    "User explicitly said privacy matters for this goal",
    motivation_id="motivation-persist",
    source="explicit",
    strength=70,
)
kernel.goals.attach_value(goal.goal_id, value.value_id)
kernel.goals.attach_motivation(goal.goal_id, motivation.motivation_id)
other = kernel.goals.create_goal("Related", goal_id="goal-related")
kernel.goals.goals.create_goal_relationship(
    goal.goal_id, "supports", other.goal_id, relationship_id="rel-persist"
)
print("PROCESS_ONE_OK")
"""


PROCESS_TWO = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
goal = kernel.goals.get_goal("goal-persist")
assert goal is not None
assert goal.priority == 82
assert goal.progress == 0.3
assert goal.source == "explicit"
values = kernel.goals.list_goal_values(goal.goal_id)
assert len(values) == 1 and values[0].value_id == "value-persist"
assert values[0].source == "memory"
motivations = kernel.goals.list_goal_motivations(goal.goal_id)
assert len(motivations) == 1
rels = kernel.goals.goals.list_goal_relationships(goal.goal_id)
assert any(rel.relationship_id == "rel-persist" for rel in rels)
# Idempotent init
kernel.goals.initialize()
print("RESTART_GOALS_OK")
"""


def test_goals_values_motivations_survive_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    first = subprocess.run(
        [sys.executable, "-c", PROCESS_ONE.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout

    second = subprocess.run(
        [sys.executable, "-c", PROCESS_TWO.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "RESTART_GOALS_OK" in second.stdout
