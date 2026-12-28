"""Model providers package — public Stage 1 API."""

from .configuration import (
    ModelProviderConfig,
    gemini_api_key_from_env,
    groq_api_key_from_env,
    load_model_provider_config,
    model_provider_config_from_sandy,
)
from .errors import (
    ModelAuthenticationError,
    ModelConfigurationError,
    ModelError,
    ModelInvalidResponseError,
    ModelProviderError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from .factory import create_model_provider
from .failing import FailingModel
from .interface import ModelInterface
from .messages import ModelMessage, ModelRole, normalize_role
from .mock import MockModel
from .observability import ModelCallRecord, ModelCallRecorder
from .providers.gemini import GeminiAdapter
from .providers.groq import GroqAdapter
from .responses import ModelResponse, ModelStatus, ModelUsage

__all__ = [
    "FailingModel",
    "GeminiAdapter",
    "GroqAdapter",
    "ModelAuthenticationError",
    "ModelCallRecord",
    "ModelCallRecorder",
    "ModelConfigurationError",
    "ModelError",
    "ModelInterface",
    "ModelInvalidResponseError",
    "ModelMessage",
    "ModelProviderConfig",
    "ModelProviderError",
    "ModelRateLimitError",
    "ModelResponse",
    "ModelRole",
    "ModelStatus",
    "ModelTimeoutError",
    "ModelUsage",
    "MockModel",
    "create_model_provider",
    "gemini_api_key_from_env",
    "groq_api_key_from_env",
    "load_model_provider_config",
    "model_provider_config_from_sandy",
    "normalize_role",
]
