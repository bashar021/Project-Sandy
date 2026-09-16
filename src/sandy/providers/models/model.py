"""Backward-compatible model module re-exports."""

from __future__ import annotations

from .failing import FailingModel
from .interface import ModelInterface
from .messages import ModelMessage, ModelRole, normalize_role
from .mock import MockModel
from .responses import ModelResponse, ModelStatus, ModelUsage

__all__ = [
    "FailingModel",
    "ModelInterface",
    "ModelMessage",
    "ModelResponse",
    "ModelRole",
    "ModelStatus",
    "ModelUsage",
    "MockModel",
    "normalize_role",
]
