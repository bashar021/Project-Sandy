from __future__ import annotations

from pathlib import Path

import pytest

from src.sandy.config import SandyConfig
from src.sandy.conversation import ConversationStore
from src.sandy.conversation_service import ConversationService
from src.sandy.kernel import SandyKernel, create_kernel
from src.sandy.model import MockModel
from src.sandy.state import SandyState


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    path = tmp_path / "data"
    path.mkdir()
    return path


@pytest.fixture
def config(data_dir: Path) -> SandyConfig:
    return SandyConfig(
        data_dir=data_dir,
        conversation_context_window=3,
    )


@pytest.fixture
def state(data_dir: Path) -> SandyState:
    database = SandyState(data_dir / "sandy.db")
    database.initialize()
    return database


@pytest.fixture
def conversation_store(state: SandyState) -> ConversationStore:
    store = ConversationStore(state)
    store.initialize()
    return store


@pytest.fixture
def conversation_service(conversation_store: ConversationStore) -> ConversationService:
    return ConversationService(
        store=conversation_store,
        model=MockModel(),
        context_window=3,
    )


@pytest.fixture
def kernel(config: SandyConfig) -> SandyKernel:
    return create_kernel(config=config, model=MockModel())
