from dataclasses import dataclass, field
from pathlib import Path


def _default_project_root() -> Path:
    """Resolve repository root regardless of configuration module depth."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "src").is_dir() and (parent / "pytest.ini").exists():
            return parent
        if (parent / "src").is_dir() and (parent / "data").is_dir():
            return parent
    # src/sandy/core/configuration/config.py → parents[4] == repo root
    return here.parents[4]


@dataclass(frozen=True)
class SandyConfig:
    name: str = "Sandy"
    environment: str = "development"

    project_root: Path = field(default_factory=_default_project_root)
    data_dir: Path = field(default_factory=lambda: _default_project_root() / "data")

    # Short-term conversation context: last N messages per conversation.
    conversation_context_window: int = 20

    # How many recent events to include in context snapshots by default.
    recent_events_limit: int = 5

    # Phase 1 heuristic confidence defaults for ReasoningEngine.
    reasoning_completed_confidence: float = 0.85
    reasoning_needs_info_confidence: float = 0.2
    reasoning_conflicted_confidence: float = 0.35

    # Goals / Values thresholds for context relevance.
    important_value_threshold: int = 70
    high_priority_goal_threshold: int = 70

    # Planning / Decision / Prediction context slice limits.
    max_context_plans: int = 5
    max_open_decisions: int = 5
    max_active_predictions: int = 5

    # Agency / Action — Controlled.
    agency_enabled: bool = True
    require_approval_for_high_risk: bool = True
    require_approval_for_medium_risk: bool = False
    max_action_attempts: int = 1
    recent_action_limit: int = 5

    # Capability / Multi-Agent / Learning — Basic.
    max_agent_delegation_depth: int = 1
    max_agent_iterations: int = 3
    recent_experience_limit: int = 5
    recent_learning_signal_limit: int = 5
    recent_agent_task_limit: int = 5
    agent_execution_enabled: bool = True
    learning_enabled: bool = True

    # Perception / Interface — Text-First.
    default_interface_id: str = "interface-text"
    interaction_event_limit: int = 50


def get_config() -> SandyConfig:
    return SandyConfig()
