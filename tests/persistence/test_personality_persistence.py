from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from src.sandy.self.personality import PersonalityService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_personality_preference_relationship_persistence(tmp_path: Path):
    data_dir = tmp_path / "persist-data"
    data_dir.mkdir()
    process_one = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
kernel.personality.update_personality(
    verbosity="low",
    humor="none",
    directness="direct",
)
kernel.personality.set_interaction_preference(
    verbosity="low",
    response_style="technical",
    technical_depth="detailed",
)
kernel.personality.update_relationship(
    relationship_type="collaborator",
    familiarity="established",
    communication_notes="Prefers concise technical answers.",
)
kernel.personality.add_relationship_fact(
    "The user prefers step-by-step implementation.",
    fact_id="fact-persist-1",
)
kernel.personality.add_relationship_milestone(
    "preference_updated",
    "User set concise technical preference",
    milestone_id="milestone-persist-1",
)
conversation = kernel.conversation.create_conversation(conversation_id="pres-persist")
kernel.personality.set_presence(
    conversation.conversation_id,
    interaction_mode="technical",
    tone="direct",
    focus="implementation",
)
print("PROCESS_ONE_OK")
"""
    process_two = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
kernel = create_kernel(config=config, model=MockModel())
kernel.start()
profile = kernel.personality.get_personality()
prefs = kernel.personality.get_interaction_preferences()
relationship = kernel.personality.get_relationship()
facts = kernel.personality.relationship_store.list_facts()
milestones = kernel.personality.list_relationship_milestones()
presence = kernel.personality.get_presence("pres-persist")
presence_other = kernel.personality.get_presence("other-conversation")
assert profile.verbosity == "low"
assert profile.humor == "none"
assert profile.directness == "direct"
assert prefs.verbosity == "low"
assert prefs.response_style == "technical"
assert prefs.source == "explicit"
assert relationship.relationship_type == "collaborator"
assert relationship.familiarity == "established"
assert any(item.fact_id == "fact-persist-1" for item in facts)
assert any(item.milestone_id == "milestone-persist-1" for item in milestones)
assert presence is not None
assert presence.interaction_mode == "technical"
assert presence_other is None
print("PROCESS_TWO_OK")
"""
    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
    first = subprocess.run(
        [sys.executable, "-c", process_one],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout

    second = subprocess.run(
        [sys.executable, "-c", process_two],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "PROCESS_TWO_OK" in second.stdout


def test_idempotent_initialize(personality_service: PersonalityService):
    personality_service.initialize()
    personality_service.initialize()
    assert personality_service.get_personality().version
    assert personality_service.get_interaction_preferences().preference_id
    assert personality_service.get_relationship().relationship_id
