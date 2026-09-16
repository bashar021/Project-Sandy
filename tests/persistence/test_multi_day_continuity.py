"""Phase 1 closure — representative multi-day continuity across fresh processes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


DAY_1 = r'''
import json
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.cognition.knowledge import create_knowledge
from src.sandy.providers.models import MockModel

data_dir = Path({data_dir!r})
marker = Path({marker!r})
config = SandyConfig(data_dir=data_dir)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

assert kernel.identity.name == "Sandy"
identity_id = kernel.identity.identity_id
runtime_1 = kernel.persistence.current_runtime.runtime_id

conversation = kernel.conversation.create_conversation(
    conversation_id="conv-phase1-continuity"
)
kernel.conversation.send_message(
    conversation.conversation_id,
    "Starting Phase 1 work on Project Sandy.",
)

kernel.memory.remember(
    "fact",
    "The user is building Project Sandy as a persistent personal AI assistant.",
    memory_id="mem-day1-sandy",
    source="explicit",
)
kernel.knowledge.remember(
    create_knowledge(
        "know-day1-lang",
        "preference",
        "project_language",
        "The user prefers Python.",
    )
)
kernel.memory.remember(
    "preference",
    "The user prefers Python.",
    memory_id="mem-day1-lang",
    related_knowledge_id="know-day1-lang",
    source="explicit",
)

kernel.context.create_entity(
    "project",
    "Project Sandy",
    description="Persistent personal AI assistant",
    entity_id="project-sandy",
    source="explicit",
)
kernel.goals.create_goal(
    "Complete Phase 1",
    goal_id="goal-phase1",
    priority=90,
    source="explicit",
)
kernel.personality.set_interaction_preference(
    explanation_preference="minimal",
    technical_depth="high",
    source="explicit",
)
kernel.context.create_entity(
    "preference",
    "concise technical explanations",
    description="User prefers concise technical explanations",
    entity_id="pref-concise",
    source="explicit",
)
kernel.context.create_entity(
    "event",
    "Day 1 kickoff",
    description="Began Phase 1 continuity scenario",
    entity_id="event-day1",
    source="explicit",
    temporal_class="recent",
)

result = kernel.learning.apply_correction(
    "The user prefers TypeScript for this project.",
    memory_id="mem-day1-lang",
    knowledge_id="know-day1-lang",
    principal_id="user-primary",
)
assert result.signal.status == "applied"
assert result.memory.content == "The user prefers TypeScript for this project."

snap = kernel.context.build_context_snapshot(
    conversation_id=conversation.conversation_id,
    memory_query="What am I building?",
)
assert any(m.memory_id == "mem-day1-sandy" for m in snap.relevant_memories)

marker.write_text(
    json.dumps(
        {{
            "identity_id": identity_id,
            "runtime_1": runtime_1,
            "conversation_id": conversation.conversation_id,
        }}
    )
)
kernel.shutdown()
print("DAY1_OK")
'''

DAY_2 = r'''
import json
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

data_dir = Path({data_dir!r})
marker = Path({marker!r})
prior = json.loads(marker.read_text())
config = SandyConfig(data_dir=data_dir)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

assert kernel.identity.name == "Sandy"
assert kernel.identity.identity_id == prior["identity_id"]
runtime_2 = kernel.persistence.current_runtime.runtime_id
assert runtime_2 != prior["runtime_1"]

# Do not recreate Day 1 state — load it.
assert kernel.memory.recall("mem-day1-sandy") is not None
lang = kernel.memory.recall("mem-day1-lang")
assert lang is not None
assert lang.content == "The user prefers TypeScript for this project."
assert lang.source == "user_correction"
know = kernel.knowledge.recall("know-day1-lang")
assert know is not None
assert "TypeScript" in know.content
assert kernel.context.get_entity("project-sandy") is not None
assert kernel.goals.get_goal("goal-phase1") is not None
prefs = kernel.personality.get_interaction_preferences()
assert prefs.explanation_preference == "minimal"
assert prefs.technical_depth == "high"
assert kernel.context.get_entity("pref-concise") is not None
assert kernel.context.get_entity("event-day1") is not None
conversation = kernel.conversation.get_conversation(prior["conversation_id"])
assert conversation is not None
history = kernel.conversation.get_history(prior["conversation_id"])
assert len(history) >= 2

matches = kernel.memory.search_relevant("What am I building?", limit=5)
assert any(m.memory.memory_id == "mem-day1-sandy" for m in matches)
snap = kernel.context.build_context_snapshot(
    conversation_id=prior["conversation_id"],
    memory_query="persistent AI project",
)
assert any(m.memory_id == "mem-day1-sandy" for m in snap.relevant_memories)
assert len([e for e in snap.active_projects if e.entity_id == "project-sandy"]) == 1

kernel.memory.remember(
    "fact",
    "Day 2: continued Phase 1 closure work on Project Sandy.",
    memory_id="mem-day2-progress",
    source="explicit",
)
kernel.context.create_entity(
    "event",
    "Day 2 continuation",
    description="Resumed after overnight restart",
    entity_id="event-day2",
    source="explicit",
    temporal_class="recent",
)
kernel.conversation.send_message(
    prior["conversation_id"],
    "Continuing from Day 1 with corrected TypeScript preference.",
)
kernel.goals.update_goal("goal-phase1", progress=0.5)

prior["runtime_2"] = runtime_2
marker.write_text(json.dumps(prior))
kernel.shutdown()
print("DAY2_OK")
'''

DAY_3 = r'''
import json
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

data_dir = Path({data_dir!r})
marker = Path({marker!r})
prior = json.loads(marker.read_text())
config = SandyConfig(data_dir=data_dir)
kernel = create_kernel(config=config, model=MockModel())
kernel.start()

assert kernel.identity.identity_id == prior["identity_id"]
runtime_3 = kernel.persistence.current_runtime.runtime_id
assert runtime_3 != prior["runtime_1"]
assert runtime_3 != prior["runtime_2"]

# Cumulative Day 1 + Day 2 durable state
assert kernel.memory.recall("mem-day1-sandy") is not None
assert kernel.memory.recall("mem-day2-progress") is not None
lang = kernel.memory.recall("mem-day1-lang")
assert lang is not None and "TypeScript" in lang.content
assert kernel.knowledge.recall("know-day1-lang").content.find("TypeScript") >= 0
assert kernel.context.get_entity("project-sandy") is not None
assert kernel.context.get_entity("event-day1") is not None
assert kernel.context.get_entity("event-day2") is not None
goal = kernel.goals.get_goal("goal-phase1")
assert goal is not None and goal.progress == 0.5
history = kernel.conversation.get_history(prior["conversation_id"])
assert len(history) >= 4

matches = kernel.memory.search_relevant("Phase 1 closure Project Sandy", limit=5)
assert any(m.memory.memory_id == "mem-day1-sandy" for m in matches)
assert any(m.memory.memory_id == "mem-day2-progress" for m in matches)

snap = kernel.context.build_context_snapshot(
    conversation_id=prior["conversation_id"],
    memory_query="Project Sandy",
)
assert snap.identity["identity_id"] == prior["identity_id"]
assert any(
    m.memory_id in {{"mem-day1-sandy", "mem-day2-progress"}}
    for m in snap.relevant_memories
)

# No duplicate project / goal from restarts
projects = [e for e in kernel.context.get_active_projects() if e.name == "Project Sandy"]
assert len(projects) == 1
goals = [g for g in kernel.goals.list_active_goals() if g.goal_id == "goal-phase1"]
assert len(goals) == 1

kernel.memory.remember(
    "fact",
    "Day 3: Phase 1 continuity verified across three simulated days.",
    memory_id="mem-day3-verify",
    source="explicit",
)
kernel.context.create_entity(
    "event",
    "Day 3 verification",
    description="Final multi-day continuity check",
    entity_id="event-day3",
    source="explicit",
    temporal_class="recent",
)

assert kernel.memory.recall("mem-day3-verify") is not None
assert kernel.context.get_entity("event-day3") is not None

kernel.shutdown()
print("DAY3_OK")
print(json.dumps({{"identity_id": prior["identity_id"], "runtime_3": runtime_3}}))
'''


def _run(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_multi_day_continuity_fresh_processes(tmp_path: Path):
    data_dir = tmp_path / "data"
    marker = tmp_path / "continuity_marker.json"

    day1 = _run(DAY_1.format(data_dir=str(data_dir), marker=str(marker)))
    assert day1.returncode == 0, day1.stderr
    assert "DAY1_OK" in day1.stdout

    day2 = _run(DAY_2.format(data_dir=str(data_dir), marker=str(marker)))
    assert day2.returncode == 0, day2.stderr
    assert "DAY2_OK" in day2.stdout

    day3 = _run(DAY_3.format(data_dir=str(data_dir), marker=str(marker)))
    assert day3.returncode == 0, day3.stderr
    assert "DAY3_OK" in day3.stdout

    prior = json.loads(marker.read_text())
    assert prior["identity_id"]
    assert prior["runtime_1"] != prior["runtime_2"]
