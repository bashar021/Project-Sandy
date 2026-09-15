from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SandyConfig:
    name: str = "Sandy"
    environment: str = "development"

    project_root: Path = Path(__file__).resolve().parents[2]
    data_dir: Path = project_root / "data"

    # Short-term conversation context: last N messages per conversation.
    conversation_context_window: int = 20

    # How many recent events to include in context snapshots by default.
    recent_events_limit: int = 5



def get_config() -> SandyConfig:
    return SandyConfig()