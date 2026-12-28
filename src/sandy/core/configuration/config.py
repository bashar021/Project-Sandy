from dataclasses import dataclass, field
import os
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


def _default_development_data_dir() -> Path:
    """Keep ordinary development state separate from any personal release."""
    return _default_project_root() / "data" / "development"


def _default_personal_release_data_dir() -> Path:
    """Return the private macOS release location without creating it."""
    return Path.home() / "Library" / "Application Support" / "Sandy" / "production"


def _env_raw(name: str) -> str | None:
    value = os.environ.get(name)
    if value is None or not str(value).strip():
        return None
    return str(value).strip()


_PROJECT_ENV_KEYS = frozenset(
    {
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "GRQ_API_KEY",
        "MODEL_PROVIDER",
        "MODEL_NAME",
        "MODEL_TEMPERATURE",
        "MODEL_MAX_TOKENS",
        "MODEL_TIMEOUT",
        "MODEL_MAX_RETRIES",
        "GROQ_BASE_URL",
        "SANDY_MEMORY_PROVIDER",
        "SANDY_MEM0_MODE",
        "SANDY_MEM0_LLM_PROVIDER",
        "SANDY_MEM0_LLM_MODEL",
        "GEMINI_EMBEDDING_MODEL",
        "SANDY_MEM0_GRAPH_PROVIDER",
        "SANDY_MEM0_GRAPH_URL",
        "SANDY_MEM0_GRAPH_USERNAME",
        "SANDY_MEM0_GRAPH_DATABASE",
        "NEO4J_URL",
        "NEO4J_USERNAME",
        "NEO4J_PASSWORD",
        "NEO4J_DATABASE",
    }
)

# Keep track of values supplied by the project .env separately from values
# explicitly supplied by the caller's shell.  This lets the development/test
# profile remain hermetic while the personal launcher can still use the
# checked-in (ignored) local release configuration automatically.
_PROJECT_ENV_VALUES: dict[str, str] = {}


def load_project_env(path: Path | None = None) -> None:
    """Load allowlisted values from the project ``.env`` if present.

    This is intentionally a small, dependency-free loader for the local CLI.
    Existing process environment values always win, and unallowlisted entries
    are ignored. Secrets are never printed, persisted, or returned.
    """
    env_path = path or (_default_project_root() / ".env")
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name not in _PROJECT_ENV_KEYS or name in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if value:
            os.environ[name] = value
            _PROJECT_ENV_VALUES[name] = value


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

    # A release profile is deliberately an application configuration value,
    # rather than a prompt or conversation setting.  Profiles constrain which
    # capability classes the kernel exposes.
    release_profile: str = "development"
    native_sensor_capture_enabled: bool = True
    # Local voice is independently scoped from the broader native-sensor
    # switch.  A voice-enabled private release must never implicitly enable
    # screen or location capture.
    local_voice_enabled: bool = False
    microphone_capture_enabled: bool = False
    external_integrations_enabled: bool = False
    remote_device_control_enabled: bool = False
    background_voice_enabled: bool = False

    project_root: Path = field(default_factory=_default_project_root)
    data_dir: Path = field(default_factory=_default_development_data_dir)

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
    groq_base_url: str = "https://api.groq.com/openai/v1"
    memory_provider: str = "local"
    mem0_mode: str = "oss"
    gemini_embedding_model: str = "gemini-embedding-001"
    # Optional Mem0 graph enrichment. Credentials remain environment-only.
    mem0_graph_provider: str = ""
    mem0_graph_url: str = ""
    mem0_graph_username: str = ""
    mem0_graph_database: str = "neo4j"
    mem0_llm_provider: str = "gemini"
    mem0_llm_model: str = "gemini-3.8-flash"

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
    profile = _env_raw("SANDY_RELEASE_PROFILE") or "development"
    if profile not in {"development", "personal-local-v1", "personal-local-voice-v1"}:
        raise ConfigurationError(
            "SANDY_RELEASE_PROFILE must be development, personal-local-v1, or personal-local-voice-v1",
            field="SANDY_RELEASE_PROFILE",
        )
    overrides["release_profile"] = profile
    if profile == "personal-local-v1":
        # The private first release is typed and local only.  These values are
        # intentionally not separately overridable from the environment: a
        # future native/external feature requires its own approved release
        # profile and acceptance record.
        overrides.update({
            "environment": "personal-production",
            "native_sensor_capture_enabled": False,
            "external_integrations_enabled": False,
            "remote_device_control_enabled": False,
            "background_voice_enabled": False,
        })
        # A personal release must not silently share the repository's
        # development database. An explicit SANDY_DATA_DIR remains available
        # for controlled tools; the production launcher uses its own override.
        overrides["data_dir"] = _default_personal_release_data_dir()
    elif profile == "personal-local-voice-v1":
        # This profile is deliberately narrow: it permits only explicit,
        # bounded push-to-talk microphone acquisition.  It does not widen the
        # first local release to screen, location, external, remote, or
        # background-activation capabilities.
        overrides.update({
            "environment": "personal-production",
            "native_sensor_capture_enabled": False,
            "microphone_capture_enabled": True,
            "local_voice_enabled": True,
            "external_integrations_enabled": False,
            "remote_device_control_enabled": False,
            "background_voice_enabled": False,
        })
        overrides["data_dir"] = _default_personal_release_data_dir()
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
    if (value := _env_raw("GROQ_BASE_URL")) is not None:
        overrides["groq_base_url"] = value
    if (value := _env_raw("SANDY_MEMORY_PROVIDER")) is not None:
        # Mem0 is the personal-release authority.  Do not let a local .env
        # selector silently change ordinary development/test kernels; an
        # explicit shell export still opts in from any profile.
        if not (profile == "development" and _PROJECT_ENV_VALUES.get("SANDY_MEMORY_PROVIDER") == value):
            overrides["memory_provider"] = value
    if (value := _env_raw("SANDY_MEM0_MODE")) is not None:
        if not (profile == "development" and _PROJECT_ENV_VALUES.get("SANDY_MEM0_MODE") == value):
            overrides["mem0_mode"] = value
    if (value := _env_raw("GEMINI_EMBEDDING_MODEL")) is not None:
        overrides["gemini_embedding_model"] = value
    if (value := _env_raw("SANDY_MEM0_GRAPH_PROVIDER")) is not None:
        overrides["mem0_graph_provider"] = value
    if (value := _env_raw("SANDY_MEM0_LLM_PROVIDER")) is not None:
        overrides["mem0_llm_provider"] = value
    if (value := _env_raw("SANDY_MEM0_LLM_MODEL")) is not None:
        overrides["mem0_llm_model"] = value
    if (value := _env_raw("SANDY_MEM0_GRAPH_URL")) is not None:
        overrides["mem0_graph_url"] = value
    if (value := _env_raw("SANDY_MEM0_GRAPH_USERNAME")) is not None:
        overrides["mem0_graph_username"] = value
    if (value := _env_raw("SANDY_MEM0_GRAPH_DATABASE")) is not None:
        overrides["mem0_graph_database"] = value
    # Also accept Mem0/Neo4j's documented names so the same local environment
    # can be used with direct Mem0 tooling. SandyConfig never stores the secret.
    if (value := _env_raw("NEO4J_URL")) is not None:
        overrides["mem0_graph_url"] = value
    if (value := _env_raw("NEO4J_USERNAME")) is not None:
        overrides["mem0_graph_username"] = value
    if (value := _env_raw("NEO4J_DATABASE")) is not None:
        overrides["mem0_graph_database"] = value
    if (value := _env_raw("SANDY_PERMISSION_POLICY_FILE")) is not None:
        overrides["permission_policy_file"] = Path(value).expanduser()
    if overrides.get("model_provider") == "ollama":
        raise ConfigurationError(
            "Ollama has been removed from Sandy; configure MODEL_PROVIDER=groq",
            field="MODEL_PROVIDER",
        )
    return SandyConfig(**overrides)
