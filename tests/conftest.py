from __future__ import annotations

from pathlib import Path

import pytest

from src.sandy.agency.actions import AgencyService
from src.sandy.agency.agents import AgentService
from src.sandy.core.configuration import SandyConfig
from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import ConversationStore
from src.sandy.cognition.context import ConversationService
from src.sandy.self.goals import GoalStore, GoalsService, MotivationStore, ValueStore
from src.sandy.core.identity import load_or_create_identity
from src.sandy.interfaces.cli import InteractionService, InterfaceService
from src.sandy.core.kernel import SandyKernel, create_kernel
from src.sandy.cognition.learning import LearningService
from src.sandy.cognition.memory import MemoryStore
from src.sandy.providers.models import MockModel
from src.sandy.cognition.orchestration import IntelligenceOrchestrator
from src.sandy.perception.text import PerceptionService
from src.sandy.self.personality import PersonalityService
from src.sandy.cognition.planning import DecisionStore, PlanStore, PlanningService, PredictionStore
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningStore
from src.sandy.security.authorization import SecurityService
from src.sandy.infrastructure.persistence import SandyState
from src.sandy.cognition.context import WorldStore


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
def security_service(state: SandyState) -> SecurityService:
    service = SecurityService(state)
    service.initialize()
    return service


@pytest.fixture
def conversation_store(state: SandyState) -> ConversationStore:
    store = ConversationStore(state)
    store.initialize()
    return store


@pytest.fixture
def personality_service(state: SandyState) -> PersonalityService:
    service = PersonalityService(state)
    service.initialize()
    return service


@pytest.fixture
def conversation_service(
    conversation_store: ConversationStore,
    personality_service: PersonalityService,
) -> ConversationService:
    model = MockModel()
    return ConversationService(
        store=conversation_store,
        model=model,
        context_window=3,
        personality_service=personality_service,
        intelligence=IntelligenceOrchestrator(model=model),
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
def planning_service(
    state: SandyState,
    config: SandyConfig,
    goals_service: GoalsService,
    reasoning_engine: ReasoningEngine,
) -> PlanningService:
    service = PlanningService(
        plans=PlanStore(state),
        decisions=DecisionStore(state),
        predictions=PredictionStore(state),
        goals_service=goals_service,
        reasoning_engine=reasoning_engine,
        max_context_plans=config.max_context_plans,
        max_open_decisions=config.max_open_decisions,
        max_active_predictions=config.max_active_predictions,
    )
    service.initialize()
    return service


@pytest.fixture
def agency_service(
    state: SandyState, config: SandyConfig, security_service: SecurityService
) -> AgencyService:
    service = AgencyService(
        state,
        agency_enabled=config.agency_enabled,
        require_approval_for_high_risk=config.require_approval_for_high_risk,
        require_approval_for_medium_risk=config.require_approval_for_medium_risk,
        max_action_attempts=config.max_action_attempts,
        recent_action_limit=config.recent_action_limit,
        security_service=security_service,
        allow_privileged_authority=True,
    )
    service.initialize()
    return service


@pytest.fixture
def agent_service(
    state: SandyState,
    config: SandyConfig,
    agency_service: AgencyService,
    security_service: SecurityService,
) -> AgentService:
    service = AgentService(
        state,
        agency_service,
        agent_execution_enabled=config.agent_execution_enabled,
        max_agent_delegation_depth=config.max_agent_delegation_depth,
        max_agent_iterations=config.max_agent_iterations,
        recent_agent_task_limit=config.recent_agent_task_limit,
        security_service=security_service,
    )
    service.initialize()
    return service


@pytest.fixture
def learning_service(
    state: SandyState, config: SandyConfig, security_service: SecurityService
) -> LearningService:
    memory = MemoryStore(state)
    memory.initialize()
    from src.sandy.cognition.knowledge import KnowledgeStore

    knowledge = KnowledgeStore(state)
    knowledge.initialize()
    service = LearningService(
        state,
        memory=memory,
        knowledge=knowledge,
        learning_enabled=config.learning_enabled,
        recent_experience_limit=config.recent_experience_limit,
        recent_learning_signal_limit=config.recent_learning_signal_limit,
        security_service=security_service,
    )
    service.initialize()
    return service


@pytest.fixture
def memory_store(state: SandyState) -> MemoryStore:
    store = MemoryStore(state)
    store.initialize()
    return store


@pytest.fixture
def knowledge_store(state: SandyState):
    from src.sandy.cognition.knowledge import KnowledgeStore

    store = KnowledgeStore(state)
    store.initialize()
    return store


@pytest.fixture
def perception_service(state: SandyState, config: SandyConfig) -> PerceptionService:
    service = PerceptionService(state, event_limit=config.interaction_event_limit)
    service.initialize()
    return service


@pytest.fixture
def interface_service(
    state: SandyState,
    config: SandyConfig,
    perception_service: PerceptionService,
) -> InterfaceService:
    service = InterfaceService(
        state,
        perception_service,
        default_interface_id=config.default_interface_id,
    )
    service.initialize()
    return service


@pytest.fixture
def interaction_service(
    interface_service: InterfaceService,
    perception_service: PerceptionService,
    conversation_service: ConversationService,
    security_service: SecurityService,
) -> InteractionService:
    return InteractionService(
        interfaces=interface_service,
        perception=perception_service,
        conversation=conversation_service,
        security_service=security_service,
    )


@pytest.fixture
def context_service(
    world_store: WorldStore,
    state: SandyState,
    conversation_service: ConversationService,
    config: SandyConfig,
    goals_service: GoalsService,
    planning_service: PlanningService,
    personality_service: PersonalityService,
    agency_service: AgencyService,
    agent_service: AgentService,
    learning_service: LearningService,
    interface_service: InterfaceService,
    perception_service: PerceptionService,
    memory_store: MemoryStore,
) -> ContextService:
    identity = load_or_create_identity(state)
    service = ContextService(
        world=world_store,
        identity=identity,
        conversation=conversation_service,
        recent_events_limit=config.recent_events_limit,
        goals_service=goals_service,
        planning_service=planning_service,
        personality_service=personality_service,
        agency_service=agency_service,
        agent_service=agent_service,
        learning_service=learning_service,
        interface_service=interface_service,
        perception_service=perception_service,
        memory_store=memory_store,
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
