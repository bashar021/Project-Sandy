from dataclasses import dataclass, field
from pathlib import Path


class ConfigurationError(Exception):
    """Invalid application configuration (e.g. malformed environment variables)."""

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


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


def _env_raw(name: str) -> str | None:
    import os

    value = os.environ.get(name)
    if value is None or not str(value).strip():
        return None
    return str(value).strip()


def _parse_env_float(name: str, raw: str) -> float:
    try:
        return float(raw)
    except ValueError:
        raise ConfigurationError(
            f"Invalid {name}={raw!r}; expected a floating-point number",
            field=name,
        ) from None


def _parse_env_int(name: str, raw: str) -> int:
    try:
        return int(raw)
    except ValueError:
        raise ConfigurationError(
            f"Invalid {name}={raw!r}; expected an integer",
            field=name,
        ) from None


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

    # Phase 2 Stage 1 — Model provider foundation.
    # Credentials (GEMINI_API_KEY) are read from the environment only and are
    # never stored on SandyConfig / SQLite / logs.
    # SandyConfig is the authoritative application configuration source;
    # ModelProviderConfig is derived from these fields.
    model_provider: str = "mock"
    model_name: str = ""
    model_temperature: float = 0.7
    model_max_tokens: int = 1024
    model_timeout: float = 30.0
    model_max_retries: int = 0
    ollama_base_url: str = "http://127.0.0.1:11434"

    # Phase 4 Slice 2 — optional versioned device/permission defaults file.
    # The file supplies defaults only; SecurityService and OS authorization
    # remain mandatory gates at runtime.
    permission_policy_file: Path | None = None

    # Phase 2 Stage 5 — deterministic model-facing context budgets.
    model_context_max_system_chars: int = 8000
    model_context_max_message_chars: int = 4000
    model_context_max_history_messages: int = 20
    model_context_max_memory_items: int = 5
    model_context_max_knowledge_items: int = 5
    model_context_max_list_items: int = 5
    model_context_max_field_chars: int = 800


def get_config() -> SandyConfig:
    """
    Load SandyConfig, overlaying model settings from environment when set.

    This is the sole environment interpreter for model settings. Malformed
    numeric env values raise ``ConfigurationError`` (not raw ``ValueError``).
    """
    overrides: dict = {}
    if (value := _env_raw("SANDY_DATA_DIR")) is not None:
        # Acceptance and recovery runs must be able to select an isolated
        # database without changing application code or the repository data.
        overrides["data_dir"] = Path(value).expanduser()
    if (value := _env_raw("MODEL_PROVIDER")) is not None:
        overrides["model_provider"] = value
    if (value := _env_raw("MODEL_NAME")) is not None:
        overrides["model_name"] = value
    if (value := _env_raw("MODEL_TEMPERATURE")) is not None:
        overrides["model_temperature"] = _parse_env_float("MODEL_TEMPERATURE", value)
    if (value := _env_raw("MODEL_MAX_TOKENS")) is not None:
        overrides["model_max_tokens"] = _parse_env_int("MODEL_MAX_TOKENS", value)
    if (value := _env_raw("MODEL_TIMEOUT")) is not None:
        overrides["model_timeout"] = _parse_env_float("MODEL_TIMEOUT", value)
    if (value := _env_raw("MODEL_MAX_RETRIES")) is not None:
        overrides["model_max_retries"] = _parse_env_int("MODEL_MAX_RETRIES", value)
    if (value := _env_raw("OLLAMA_BASE_URL")) is not None:
        overrides["ollama_base_url"] = value
    if (value := _env_raw("SANDY_PERMISSION_POLICY_FILE")) is not None:
        overrides["permission_policy_file"] = Path(value).expanduser()
    return SandyConfig(**overrides)
