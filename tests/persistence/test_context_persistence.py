from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


PROCESS_ONE = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}), recent_events_limit=5)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

person = kernel.context.create_entity(
    "person", "Bashar", entity_id="entity-bashar", source="explicit"
)
project = kernel.context.create_entity(
    "project", "Project Sandy", entity_id="entity-sandy"
)
goal = kernel.context.create_entity(
    "goal", "Complete Phase 1", entity_id="entity-goal"
)
kernel.context.create_relationship(person.entity_id, "owns", project.entity_id)
kernel.context.create_relationship(project.entity_id, "supports", goal.entity_id)
kernel.context.set_situation(
    current_focus="Context layer",
    active_project_id=project.entity_id,
    active_goal_id=goal.entity_id,
)

conversation = kernel.conversation.create_conversation(
    conversation_id="context-restart"
)
kernel.conversation.send_message(conversation.conversation_id, "Persisting world")
print("PROCESS_ONE_OK")
"""


PROCESS_TWO = """
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({data_dir!r}), recent_events_limit=5)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

person = kernel.context.get_entity("entity-bashar")
project = kernel.context.get_entity("entity-sandy")
goal = kernel.context.get_entity("entity-goal")
assert person is not None and person.name == "Bashar"
assert project is not None and project.name == "Project Sandy"
assert goal is not None

relationships = kernel.context.list_relationships(entity_id="entity-sandy")
types = {{rel.relationship_type for rel in relationships}}
assert "owns" in types or any(rel.relationship_type == "owns" for rel in kernel.context.list_relationships(entity_id="entity-bashar"))
assert any(rel.relationship_type == "supports" for rel in relationships)

situation = kernel.context.get_current_situation()
assert situation.current_focus == "Context layer"
assert situation.active_project is not None
assert situation.active_project.entity_id == "entity-sandy"
assert situation.active_goal is not None
assert situation.active_goal.entity_id == "entity-goal"

snapshot = kernel.context.build_context_snapshot(conversation_id="context-restart")
assert snapshot.identity["identity_id"] == "sandy-primary"
assert any(msg.content == "Persisting world" for msg in snapshot.recent_conversation)
assert any(item.entity_id == "entity-sandy" for item in snapshot.active_projects)
print("RESTART_CONTEXT_OK")
"""


def _run(code: str, data_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code.format(data_dir=str(data_dir))],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={
            **os.environ,
            "PYTHONPATH": str(PROJECT_ROOT),
        },
    )


def test_world_model_and_context_survive_process_restart(tmp_path: Path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    first = _run(PROCESS_ONE, data_dir)
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout

    second = _run(PROCESS_TWO, data_dir)
    assert second.returncode == 0, second.stderr
    assert "RESTART_CONTEXT_OK" in second.stdout
