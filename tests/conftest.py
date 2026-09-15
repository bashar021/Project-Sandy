from __future__ import annotations

from pathlib import Path

import pytest

from src.sandy.config import SandyConfig
from src.sandy.context import ContextService
from src.sandy.conversation import ConversationStore
from src.sandy.conversation_service import ConversationService
from src.sandy.goals import GoalStore, GoalsService, MotivationStore, ValueStore
from src.sandy.identity import load_or_create_identity
from src.sandy.kernel import SandyKernel, create_kernel
from src.sandy.model import MockModel
from src.sandy.reasoning import ReasoningEngine, ReasoningStore
from src.sandy.state import SandyState
from src.sandy.world import WorldStore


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
        recent_events_limit=3,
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
def world_store(state: SandyState) -> WorldStore:
    store = WorldStore(state)
    store.initialize()
    return store


@pytest.fixture
def goals_service(state: SandyState, config: SandyConfig) -> GoalsService:
    service = GoalsService(
        goals=GoalStore(state),
        values=ValueStore(state),
        motivations=MotivationStore(state),
        important_value_threshold=config.important_value_threshold,
        high_priority_threshold=config.high_priority_goal_threshold,
    )
    service.initialize()
    return service


@pytest.fixture
def context_service(
    world_store: WorldStore,
    state: SandyState,
    conversation_service: ConversationService,
    config: SandyConfig,
    goals_service: GoalsService,
) -> ContextService:
    identity = load_or_create_identity(state)
    service = ContextService(
        world=world_store,
        identity=identity,
        conversation=conversation_service,
        recent_events_limit=config.recent_events_limit,
        goals_service=goals_service,
    )
    service.initialize()
    return service


@pytest.fixture
def reasoning_store(state: SandyState) -> ReasoningStore:
    store = ReasoningStore(state)
    store.initialize()
    return store


@pytest.fixture
def reasoning_engine(reasoning_store: ReasoningStore) -> ReasoningEngine:
    return ReasoningEngine(store=reasoning_store, auto_persist=True)


@pytest.fixture
def kernel(config: SandyConfig) -> SandyKernel:
    return create_kernel(config=config, model=MockModel())
