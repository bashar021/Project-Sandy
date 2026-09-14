from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SandyConfig:
    name: str = "Sandy"
    environment: str = "development"

    project_root: Path = Path(__file__).resolve().parents[2]
    data_dir: Path = project_root / "data"


def get_config() -> SandyConfig:
    return SandyConfig()