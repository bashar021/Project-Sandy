from __future__ import annotations

import atexit
import os
from pathlib import Path

from src.sandy.agency.actions.agency import AgencyService
from src.sandy.agency.agents.agents import AgentService
from src.sandy.core.configuration.config import SandyConfig, get_config
from src.sandy.cognition.context.context import ContextService
from src.sandy.cognition.context.observations import ContextObservationService
from src.sandy.cognition.context.domains import ContextDomainService
from src.sandy.cognition.context.filesystem import ReadOnlyFilesystemProvider
from src.sandy.cognition.context.calendar import (
    CalendarProviderRouter,
    CalendarService,
    LocalCalendarAgencyExecutor,
    LocalCalendarProvider,
)
from src.sandy.cognition.context.screen import MacOSScreenProvider, ScreenCaptureService
from src.sandy.cognition.context.files import FileProviderRouter, FileService, LocalFileProvider
from src.sandy.cognition.context.temporal import TemporalContextAdapter
from src.sandy.cognition.context.spatial import SpatialContextAdapter
from src.sandy.cognition.context.digital import DigitalContextAdapter, MacOSDigitalProvider
from src.sandy.cognition.context.visual import VisionProviderRouter, VisualObservationService
from src.sandy.cognition.context.audio import AudioObservationService, AudioProviderRouter
from src.sandy.cognition.context.local_voice import LocalVoiceService
from src.sandy.cognition.context.advanced_local import AdvancedLocalCapabilityController
from src.sandy.cognition.context.physical import PhysicalObservationService
from src.sandy.cognition.context.fusion import FusionService
from src.sandy.cognition.context.permission_settings import PermissionConfig, PermissionPolicyService
from src.sandy.cognition.context.device_manager import DeviceInventoryService, DevicePreferenceStore
from src.sandy.cognition.context.acquisition import SensorAcquisitionService
from src.sandy.cognition.context.devices import PermissionDecision, PermissionPolicy
from src.sandy.providers.platforms.fake import FakePlatformAdapter
from src.sandy.providers.platforms.macos import MacOSPlatformAdapter
from src.sandy.providers.platforms.macos_helper import MacOSHelperClient
from src.sandy.providers.voice.local import BoundedMacOSMicrophoneSource, VoiceDeviceService, WhisperCppSpeechProvider
from src.sandy.providers.voice.kokoro_onnx import LocalKokoroSpeaker
from src.sandy.cognition.context.conversation import ConversationStore
from src.sandy.cognition.context.conversation_service import ConversationService
from src.sandy.cognition.context.assembly import ContextAssembler, ContextAssemblyLimits
from src.sandy.cognition.context.grounding import (
    KnowledgeGroundingService,
    MemoryGroundingService,
)
from src.sandy.cognition.context.conversation_intelligence import (
    ConversationIntelligenceService,
)
from src.sandy.cognition.context.world import WorldStore
from src.sandy.cognition.knowledge_graph.neo4j_graph import Neo4jKnowledgeGraph
from src.sandy.self.goals.goals import GoalStore, GoalsService, MotivationStore, ValueStore
from src.sandy.core.identity.identity import SandyIdentity, load_or_create_identity
from src.sandy.interfaces.cli.interaction import InteractionService, InterfaceService
from src.sandy.cognition.interaction.service import Phase5InteractionService
from src.sandy.cognition.interaction.working_session import WorkingCommunicationService
from src.sandy.cognition.interaction.recipient import RecipientResolutionService
from src.sandy.cognition.knowledge.knowledge import KnowledgeStore
from src.sandy.cognition.learning.learning import LearningService
from src.sandy.cognition.memory.memory import MemoryStore
from src.sandy.providers.models import ModelInterface, create_model_provider
from src.sandy.providers.models.configuration import model_provider_config_from_sandy
from src.sandy.providers.models.configuration import (
    gemini_api_key_from_env,
    groq_api_key_from_env,
)
from src.sandy.providers.memory import Mem0DerivedMemoryIndex
from src.sandy.perception.text.perception import PerceptionService
from src.sandy.infrastructure.persistence.persistence import PersistenceService, RecoveryStatus
from src.sandy.self.personality.personality import PersonalityService
from src.sandy.cognition.planning.planning import DecisionStore, PlanStore, PlanningService, PredictionStore
from src.sandy.cognition.reasoning.reasoning import ReasoningEngine, ReasoningStore
from src.sandy.cognition.orchestration import IntelligenceOrchestrator
from src.sandy.cognition.orchestration.action_intelligence import (
    ActionIntelligenceService,
)
from src.sandy.cognition.orchestration.model_context import ModelContextLimits
from src.sandy.security.authorization.security import SecurityService
from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.operations.observability import (
    HealthRegistry,
    OperationalEventSink,
    OperationalHealth,
    ProbeCoordinator,
)


class SandyKernel:
    """The central runtime for Sandy."""

    def __init__(
        self,
        config: SandyConfig,
        identity: SandyIdentity,
        state: SandyState,
        memory: MemoryStore,
        knowledge: KnowledgeStore,
        conversation: ConversationService,
        context: ContextService,
        reasoning: ReasoningEngine,
        reasoning_store: ReasoningStore,
        goals: GoalsService,
        planning: PlanningService,
        personality: PersonalityService,
        agency: AgencyService,
        agents: AgentService,
        learning: LearningService,
        perception: PerceptionService,
        interfaces: InterfaceService,
        interaction: InteractionService,
        phase5: Phase5InteractionService,
        security: SecurityService,
        persistence: PersistenceService,
        intelligence: IntelligenceOrchestrator,
        context_observations: ContextObservationService,
        context_domains: ContextDomainService,
        filesystem: ReadOnlyFilesystemProvider,
        calendar: CalendarService,
        screen: ScreenCaptureService,
        files: FileService,
        temporal: TemporalContextAdapter,
        spatial: SpatialContextAdapter,
        digital: DigitalContextAdapter,
        digital_provider: MacOSDigitalProvider,
        visual: VisualObservationService,
        audio: AudioObservationService,
        local_voice: LocalVoiceService,
        physical: PhysicalObservationService,
        fusion: FusionService,
        permission_policy: PermissionPolicyService,
        acquisition: SensorAcquisitionService,
    ) -> None:
        self.config = config
        self.identity = identity
        self.state = state
        self.memory = memory
        self.knowledge = knowledge
        self.conversation = conversation
        self.context = context
        self.reasoning = reasoning
        self.reasoning_store = reasoning_store
        self.goals = goals
        self.planning = planning
        self.plan_store = planning.plans
        self.decision_store = planning.decisions
        self.prediction_store = planning.predictions
        self.personality = personality
        self.personality_store = personality.personality_store
        self.interaction_preferences = personality
        self.relationship = personality
        self.relationship_store = personality.relationship_store
        self.presence = personality
        self.agency = agency
        self.capability_store = agency.capabilities
        self.capabilities = agency
        self.agents = agents
        self.agent_store = agents.store
        self.learning = learning
        self.experience_store = learning.experiences
        self.learning_store = learning.signals
        self.perception = perception
        self.perception_service = perception
        self.interfaces = interfaces
        self.interface_service = interfaces
        self.session_service = interfaces
        self.interaction = interaction
        self.interaction_service = interaction
        self.permission_policy = permission_policy
        self.acquisition = acquisition
        self.phase5 = phase5
        self.security = security
        self.security_service = security
        self.persistence = persistence
        self.infrastructure = persistence
        self.intelligence = intelligence
        self.context_observations = context_observations
        self.context_domains = context_domains
        self.filesystem = filesystem
        self.calendar = calendar
        self.screen = screen
        self.files = files
        self.temporal = temporal
        self.spatial = spatial
        self.digital = digital
        self.digital_provider = digital_provider
        self.visual = visual
        self.audio = audio
        self.local_voice = local_voice
        self.physical = physical
        self.fusion = fusion
        self._started = False
        self._shutdown_done = False
        self.observability_sink = OperationalEventSink(persistence)
        self.health_registry = HealthRegistry(self.observability_sink)
        self.probe_coordinator = ProbeCoordinator(self.observability_sink)

    def start(self) -> None:
        # Persistence foundation already initialized in create_kernel.
        self.state.initialize()
        self.persistence.initialize()
        self.security.initialize()
        self.memory.initialize()
        self.knowledge.initialize()
        self.conversation.store.initialize()
        self.goals.initialize()
        self.planning.initialize()
        self.personality.initialize()
        self.agency.initialize()
        self.agents.initialize()
        self.learning.initialize()
        self.perception.initialize()
        self.interfaces.initialize()
        self.context.initialize()
        self.context_observations.initialize()
        self.reasoning_store.initialize()

        # Full integrity after domain schemas exist.
        integrity = self.persistence.check_integrity(require_domain_tables=True)
        if integrity.status == "failed":
            raise RuntimeError(
                "Database integrity failed at startup: "
                + "; ".join(integrity.errors)
            )

        # Recovery is complete and essential persistence/Security state is
        # valid. Only now may Agency mutation and dispatch entry points open.
        self.persistence.set_runtime_readiness("READY")
        self.agency.set_runtime_readiness("READY")

        print(f"{self.identity.name} is starting...")
        print(f"Identity ID: {self.identity.identity_id}")
        print(f"Version: {self.identity.version}")
        print(f"Environment: {self.config.environment}")
        print(f"Data directory: {self.config.data_dir}")
        if self.persistence.current_runtime is not None:
            print(f"Runtime ID: {self.persistence.current_runtime.runtime_id}")
        print(f"Schema version: {self.persistence.get_schema_version()}")
        diagnostics = self.startup_diagnostics()
        print(f"Database health: {diagnostics['database_status']}")
        print(f"Recovery status: {diagnostics['recovery_status']}")
        print(f"Model status: {diagnostics['model_status']}")
        print(f"Local calendar: {diagnostics['local_calendar_status']}")
        print(f"Agency status: {diagnostics['agency_status']}")
        self._record_startup_health()

        startup_memory_id = f"startup-{self.identity.identity_id}"

        if self.memory.recall(startup_memory_id) is None:
            self.memory.remember(
                memory_id=startup_memory_id,
                memory_type="system",
                content="Sandy started successfully.",
            )
        self._started = True

    def shutdown(self) -> None:
        if self._shutdown_done:
            return
        # Shut down the persistent TTS worker before releasing other resources.
        speaker = getattr(getattr(self, "local_voice", None), "speaker", None)
        if speaker is not None and hasattr(speaker, "shutdown"):
            try:
                speaker.shutdown()
            except Exception:  # noqa: BLE001
                pass
        # Shutdown must be able to clear the active-runtime marker; after that
        # point this process is intentionally fenced from all further writes.
        fence = self.state.get_runtime_fence()
        self.state.set_runtime_fence(None)
        try:
            self.persistence.end_runtime(clean=True)
        finally:
            # Keep the old generation fence attached to stale service objects;
            # a later runtime with a different active ID will reject them.
            self.state.set_runtime_fence(fence)
        self.probe_coordinator.close()
        self._shutdown_done = True

    def health(self) -> dict:
        return self.persistence.health().to_dict()

    def startup_diagnostics(self) -> dict[str, str]:
        """Return safe startup facts; never performs provider or Agency actions."""
        health = self.persistence.health()
        if health.database_status in {"failed", "unavailable"}:
            raise RuntimeError("essential persistence health check failed")
        return {
            "database_status": health.database_status,
            "schema_status": health.migration_status,
            "recovery_status": self.persistence.last_recovery.status if self.persistence.last_recovery else "unknown",
            "model_status": "configured" if self.config.model_provider else "unavailable",
            "local_calendar_status": "available" if self.calendar is not None else "unavailable",
            "agency_status": "enabled" if self.agency.agency_enabled else "disabled",
        }

    def _record_startup_health(self) -> None:
        diagnostics = self.startup_diagnostics()
        self.health_registry.observe(
            component="persistence", status=(OperationalHealth.AVAILABLE if diagnostics["database_status"] == "healthy" else OperationalHealth.DEGRADED),
            source="PersistenceService", provenance={"authority": "persistence"},
            reason_code="ok" if diagnostics["database_status"] == "healthy" else "recovery_required",
            freshness_seconds=60,
        )
        self.health_registry.observe(
            component="model", status=OperationalHealth.AVAILABLE if diagnostics["model_status"] == "configured" else OperationalHealth.UNAVAILABLE,
            source="SandyConfig", provenance={"authority": "configuration"},
            reason_code="configured" if diagnostics["model_status"] == "configured" else "not_configured",
            freshness_seconds=60,
        )
        self.health_registry.observe(
            component="local_calendar", status=OperationalHealth.AVAILABLE,
            source="CalendarService", provenance={"authority": "local_calendar"},
            reason_code="ok", freshness_seconds=60,
        )
        self.health_registry.observe(
            component="agency", status=OperationalHealth.AVAILABLE if diagnostics["agency_status"] == "enabled" else OperationalHealth.UNAVAILABLE,
            source="AgencyService", provenance={"authority": "agency"},
            reason_code="ok" if diagnostics["agency_status"] == "enabled" else "unavailable",
            freshness_seconds=60,
        )
        # These are truthful, passive registry observations only. They do not
        # request permissions, activate sensors, or claim live acceptance.
        for component in ("screen", "audio", "location"):
            self.health_registry.observe(
                component=component, status=OperationalHealth.UNKNOWN,
                source="provider-registry", provenance={"authority": "provider-registry"},
                reason_code="not_configured", freshness_seconds=30,
            )
        self.health_registry.observe(
            component="monitoring", status=self.observability_sink.health,
            source="OperationalEventSink", provenance={"authority": "observability"},
            reason_code=("ok" if self.observability_sink.health is OperationalHealth.AVAILABLE
                         else "monitoring_degraded"), freshness_seconds=30,
        )

    def operational_health(self) -> dict[str, object]:
        """Read-only health view; it cannot dispatch actions or activate providers."""
        if not self.health_registry.snapshot():
            self._record_startup_health()
        return {
            "runtime": self.startup_diagnostics(),
            "components": self.health_registry.snapshot(),
        }


def create_kernel(
    config: SandyConfig | None = None,
    model: ModelInterface | None = None,
    *,
    test_boundary_hook=None,
) -> SandyKernel:
    """Build a fully wired Sandy kernel with persistence foundation first."""
    if config is None:
        config = get_config()

    database_path = config.data_dir / "sandy.db"
    state = SandyState(database_path)
    state.initialize()

    # Persistence before domain layers.
    persistence = PersistenceService(state, config, test_boundary_hook=test_boundary_hook)
    persistence.initialize()

    identity = load_or_create_identity(state)

    security = SecurityService(state)
    security.initialize()
    persistence.security_service = security

    recovery: RecoveryStatus = persistence.begin_runtime()
    _ = recovery  # available via persistence.last_recovery
    runtime_generation = persistence.current_runtime.runtime_id if persistence.current_runtime else None

    def runtime_fence(connection: object) -> None:
        """Reject stale workers inside the same SQLite mutation transaction."""
        if runtime_generation is None:
            raise RuntimeError("runtime generation is unavailable")
        def fetch_one(query: str, parameters: tuple[object, ...] = ()) -> tuple[object, ...] | None:
            if hasattr(connection, "fetch_one"):
                return connection.fetch_one(query, parameters)  # type: ignore[attr-defined]
            return connection.execute(query, parameters).fetchone()  # type: ignore[attr-defined]

        active = fetch_one("SELECT value FROM system_state WHERE key = 'active_runtime_id'")
        current = fetch_one(
            "SELECT status FROM runtime_instances WHERE runtime_id = ?",
            (runtime_generation,),
        )
        if not active or active[0] != runtime_generation or not current or current[0] != "active":
            raise RuntimeError("stale runtime generation cannot mutate durable state")

    # The personal graph is a Neo4j capability alongside Mem0.  It is created
    # before the memory adapter so authoritative Mem0 writes can project facts
    # into the same graph without using the legacy SQLite graph.
    mem0_enabled = config.memory_provider.strip().lower() == "mem0"
    knowledge_graph = Neo4jKnowledgeGraph(
        provider=config.mem0_graph_provider if mem0_enabled else "",
        url=config.mem0_graph_url if mem0_enabled else "",
        username=config.mem0_graph_username if mem0_enabled else "",
        password=os.environ.get("NEO4J_PASSWORD") if mem0_enabled else None,
        database=config.mem0_graph_database,
    )
    knowledge_graph.initialize()

    semantic_backend = None
    if config.memory_provider.strip().lower() == "mem0":
        if config.mem0_mode.strip().lower() != "oss":
            raise RuntimeError("SANDY_MEM0_MODE must be oss; Mem0 Platform is disabled")
        mem0_llm_provider = config.mem0_llm_provider.strip().lower()
        if mem0_llm_provider not in {"gemini", "groq"}:
            raise RuntimeError("SANDY_MEM0_LLM_PROVIDER must be gemini or groq")
        mem0_llm_key = (
            gemini_api_key_from_env()
            if mem0_llm_provider == "gemini"
            else groq_api_key_from_env()
        )
        semantic_backend = Mem0DerivedMemoryIndex(
            data_dir=config.data_dir,
            llm_model=config.mem0_llm_model,
            embedding_model=config.gemini_embedding_model,
            groq_api_key=groq_api_key_from_env(),
            gemini_api_key=gemini_api_key_from_env(),
            graph_provider=config.mem0_graph_provider,
            graph_url=config.mem0_graph_url,
            graph_username=config.mem0_graph_username,
            graph_database=config.mem0_graph_database,
            graph_password=os.environ.get("NEO4J_PASSWORD"),
            llm_provider=mem0_llm_provider,
            llm_api_key=mem0_llm_key,
            graph_backend=knowledge_graph,
        )
        semantic_backend.validate_configuration()
    elif config.memory_provider.strip().lower() != "local":
        raise RuntimeError("SANDY_MEMORY_PROVIDER must be local or mem0")

    memory = MemoryStore(state, semantic_backend=semantic_backend)
    memory.initialize()

    knowledge = KnowledgeStore(state)
    knowledge.initialize()

    conversation_store = ConversationStore(state)
    conversation_store.initialize()

    conversation_intelligence = ConversationIntelligenceService(state)
    conversation_intelligence.initialize()

    personality = PersonalityService(state)
    personality.initialize()

    if model is None:
        # SandyConfig is authoritative; ModelProviderConfig is derived from it.
        model = create_model_provider(model_provider_config_from_sandy(config))

    # Conversation created first; intelligence wired after Context/Reasoning exist.
    conversation = ConversationService(
        store=conversation_store,
        model=model,
        context_window=config.conversation_context_window,
        memory=memory,
        personality_service=personality,
        intelligence=None,
        conversation_intelligence=conversation_intelligence,
    )

    goals = GoalsService(
        goals=GoalStore(state),
        values=ValueStore(state),
        motivations=MotivationStore(state),
        important_value_threshold=config.important_value_threshold,
        high_priority_threshold=config.high_priority_goal_threshold,
    )
    goals.initialize()

    reasoning_store = ReasoningStore(state)
    reasoning_store.initialize()
    reasoning = ReasoningEngine(
        store=reasoning_store,
        auto_persist=True,
        completed_confidence=config.reasoning_completed_confidence,
        needs_info_confidence=config.reasoning_needs_info_confidence,
        conflicted_confidence=config.reasoning_conflicted_confidence,
    )

    planning = PlanningService(
        plans=PlanStore(state),
        decisions=DecisionStore(state),
        predictions=PredictionStore(state),
        goals_service=goals,
        reasoning_engine=reasoning,
        max_context_plans=config.max_context_plans,
        max_open_decisions=config.max_open_decisions,
        max_active_predictions=config.max_active_predictions,
    )
    planning.initialize()

    agency = AgencyService(
        state,
        agency_enabled=config.agency_enabled,
        require_approval_for_high_risk=config.require_approval_for_high_risk,
        require_approval_for_medium_risk=config.require_approval_for_medium_risk,
        max_action_attempts=config.max_action_attempts,
        recent_action_limit=config.recent_action_limit,
        security_service=security,
        allow_privileged_authority=True,
    )
    persistence.set_runtime_readiness("RECOVERING")
    agency.set_runtime_readiness("RECOVERING")
    agency.initialize()
    agency.phase6.store.set_runtime_fence(runtime_fence)

    agents = AgentService(
        state,
        agency,
        agent_execution_enabled=config.agent_execution_enabled,
        max_agent_delegation_depth=config.max_agent_delegation_depth,
        max_agent_iterations=config.max_agent_iterations,
        recent_agent_task_limit=config.recent_agent_task_limit,
        security_service=security,
    )
    agents.initialize()

    learning = LearningService(
        state,
        memory=memory,
        knowledge=knowledge,
        learning_enabled=config.learning_enabled,
        recent_experience_limit=config.recent_experience_limit,
        recent_learning_signal_limit=config.recent_learning_signal_limit,
        security_service=security,
        personality_service=personality,
    )
    learning.initialize()

    perception = PerceptionService(
        state, event_limit=config.interaction_event_limit
    )
    perception.initialize()

    interfaces = InterfaceService(
        state,
        perception,
        default_interface_id=config.default_interface_id,
    )
    interfaces.initialize()
    phase5 = Phase5InteractionService(personality_service=personality)
    working_communication = WorkingCommunicationService(state)
    working_communication.initialize()
    phase5.working_communication = working_communication

    interaction = InteractionService(
        interfaces=interfaces,
        perception=perception,
        conversation=conversation,
        security_service=security,
        phase5_service=phase5,
    )

    # WorldStore remains available to the generic context subsystem.  The
    # personal graph authority above is Neo4jKnowledgeGraph; no personal
    # entity/relationship reads or writes are routed through WorldStore.
    world = WorldStore(state)
    world.initialize()
    phase5.recipient_resolution = RecipientResolutionService(knowledge_graph)
    context_observations = ContextObservationService(state)
    # Context snapshots can be requested by fixtures and domain services before
    # SandyKernel.start().  Initialize the observation store at composition
    # time as well as during runtime startup; the schema migration is
    # idempotent, so this preserves both construction-time and start-time use.
    context_observations.initialize()
    phase5.situation_provider = lambda: context_observations.current_situation(identity.identity_id)
    context_domains = ContextDomainService(context_observations)
    filesystem = ReadOnlyFilesystemProvider(context_domains)
    calendar_router = CalendarProviderRouter()
    calendar = CalendarService(calendar_router, state)
    calendar.set_mutation_guard(lambda: persistence.runtime_readiness == "READY")
    local_calendar_provider = LocalCalendarProvider(state)
    local_calendar_provider.set_runtime_fence(runtime_fence)
    calendar_router.register(local_calendar_provider)
    calendar.initialize()
    # Sandy-owned default scopes; users can add further categories without
    # changing the provider or temporal-context contracts.
    calendar.register_local_calendar("personal", category="personal", display_name="Personal")
    calendar.register_local_calendar("work", category="work", display_name="Work")
    calendar_capability_id = "calendar.sandy.local.mutate"
    if agency.get_capability(calendar_capability_id) is None:
        agency.capabilities.create_capability(
            calendar_capability_id,
            "Modify Sandy local calendar",
            description="Create, update, or cancel an event in Sandy's own calendar",
            category="information",
            risk_level="medium",
            enabled=True,
            requires_approval=True,
            source="builtin",
            input_schema={"operation": "string", "event_id": "string"},
            supported_operations=["create", "update", "delete"],
            limitations=["Sandy-owned calendar only", "exact approval required"],
            provider="sandy-local",
            health_status="available",
        )
    # Registration grants the user the ability to request this bounded
    # capability; every mutation still requires exact Agency approval.
    security.bootstrap_grant_capability_execute("user-primary", calendar_capability_id)
    agency.register_executor(calendar_capability_id, LocalCalendarAgencyExecutor(calendar))
    screen = ScreenCaptureService(
        MacOSScreenProvider(),
        config.data_dir / "screen_artifacts",
        enabled=config.native_sensor_capture_enabled,
    )
    file_router = FileProviderRouter()
    file_router.register(LocalFileProvider(config.data_dir))
    files = FileService(file_router)
    temporal = TemporalContextAdapter(calendar, context_domains)
    spatial = SpatialContextAdapter(context_domains)
    digital = DigitalContextAdapter(context_domains)
    digital_provider = MacOSDigitalProvider()
    visual = VisualObservationService(VisionProviderRouter(), context_domains)
    audio = AudioObservationService(AudioProviderRouter(), context_domains)
    local_voice = LocalVoiceService(audio)
    physical = PhysicalObservationService(context_domains)
    fusion = FusionService()
    permission_config = (
        PermissionConfig.from_json_file(config.permission_policy_file)
        if config.permission_policy_file is not None
        else PermissionConfig()
    )
    if config.local_voice_enabled:
        policies = dict(permission_config.policies)
        # The sole safe automatic allowance is an explicit, local
        # push-to-talk gesture, bounded to five seconds and one exact device.
        policies.setdefault(
            "audio.capture",
            PermissionPolicy(
                capability="audio.capture",
                default_decision=PermissionDecision.ALLOW,
                deployment_ceiling=PermissionDecision.ALLOW,
                purpose="explicit local push-to-talk voice turn",
                # The microphone itself is capped at five seconds by the
                # source/adapter.  The enclosing session gets a small grace
                # interval solely to receive and validate the completed WAV;
                # it does not permit longer recording.
                duration_seconds=10,
                policy_version="phase6a-local-voice.v1",
            ),
        )
        permission_config = PermissionConfig(policies=policies)
    permission_policy = PermissionPolicyService(state, security, permission_config)
    simulated_platform = FakePlatformAdapter()
    platform_adapter = simulated_platform
    if config.local_voice_enabled:
        helper_path = config.project_root / "runtime" / "voice" / "SandyVoice.app" / "Contents" / "MacOS" / "SandySensorHelper"
        if helper_path.is_file():
            platform_adapter = MacOSPlatformAdapter(
                artifact_dir=config.data_dir / "voice_artifacts",
                helper=MacOSHelperClient(str(helper_path), timeout_seconds=10),
            )
    acquisition = SensorAcquisitionService(
        platform_adapter,
        DeviceInventoryService(platform_adapter),
        permission_policy,
        security,
        context_observations,
    )
    if config.local_voice_enabled and isinstance(platform_adapter, MacOSPlatformAdapter):
        voice_devices = VoiceDeviceService(
            acquisition.inventory,
            DevicePreferenceStore(state, security),
        )
        source = BoundedMacOSMicrophoneSource(
            adapter=platform_adapter,
            acquisition=acquisition,
            devices=voice_devices,
            scope=identity.identity_id,
        )
        speech = WhisperCppSpeechProvider(
            source,
            executable=Path("/opt/homebrew/bin/whisper-cli"),
            model_path=config.project_root / "runtime" / "voice" / "models" / "ggml-base.bin",
        )
        if speech.available():
            audio.router.register_source(source)
            audio.router.register_speech(speech)
        # Exposed for CLI-only device selection and transparent diagnostics;
        # it is not a second inventory or permission authority.
        local_voice.device_service = voice_devices
        # Kokoro is the sole configured local spoken-response engine. If its
        # isolated runtime or model is unavailable, the CLI remains text-only;
        # it never silently falls back to another TTS provider.
        local_voice.speaker = LocalKokoroSpeaker(project_root=config.project_root)
    context_observations.register_source(
        source_id="filesystem", source_kind="filesystem", scope=identity.identity_id
    )
    context = ContextService(
        world=world,
        identity=identity,
        conversation=conversation,
        recent_events_limit=config.recent_events_limit,
        goals_service=goals,
        planning_service=planning,
        personality_service=personality,
        agency_service=agency,
        agent_service=agents,
        learning_service=learning,
        interface_service=interfaces,
        perception_service=perception,
        persistence_service=persistence,
        memory_store=memory,
        observation_service=context_observations,
    )
    context.initialize()

    # Stage 4: read-only Memory/Knowledge grounding over existing authorities.
    memory_grounding = MemoryGroundingService(memory)
    knowledge_grounding = KnowledgeGroundingService(knowledge)

    # Stage 3/4/6: ContextAssembler selects/bounds context + grounded memory/knowledge.
    context_assembler = ContextAssembler(
        context,
        knowledge_store=knowledge,
        memory_grounding=memory_grounding,
        knowledge_grounding=knowledge_grounding,
        knowledge_graph=knowledge_graph,
        conversation_intelligence=conversation_intelligence,
        limits=ContextAssemblyLimits(
            max_recent_conversation=config.conversation_context_window,
            max_goals=config.max_context_plans,
            max_plans=config.max_context_plans,
            max_memories=5,
            max_knowledge_items=5,
        ),
    )

    # Stage 2D–2H + Stage 3–8: shared dependencies injected into orchestrator.
    action_intelligence = ActionIntelligenceService(agency)
    intelligence = IntelligenceOrchestrator(
        model=model,
        context=context,
        context_assembler=context_assembler,
        reasoning=reasoning,
        learning=learning,
        agency=agency,
        action_intelligence=action_intelligence,
        model_context_limits=ModelContextLimits(
            max_system_chars=config.model_context_max_system_chars,
            max_message_chars=config.model_context_max_message_chars,
            max_history_messages=config.model_context_max_history_messages,
            max_memory_items=config.model_context_max_memory_items,
            max_knowledge_items=config.model_context_max_knowledge_items,
            max_list_items=config.model_context_max_list_items,
            max_field_chars=config.model_context_max_field_chars,
        ),
    )
    conversation.intelligence = intelligence
    conversation.learning = learning
    conversation.knowledge_graph = knowledge_graph

    kernel = SandyKernel(
        config=config,
        identity=identity,
        state=state,
        memory=memory,
        knowledge=knowledge,
        conversation=conversation,
        context=context,
        reasoning=reasoning,
        reasoning_store=reasoning_store,
        goals=goals,
        planning=planning,
        personality=personality,
        agency=agency,
        agents=agents,
        learning=learning,
        perception=perception,
        interfaces=interfaces,
        interaction=interaction,
        phase5=phase5,
        security=security,
        persistence=persistence,
        intelligence=intelligence,
        context_observations=context_observations,
        context_domains=context_domains,
        filesystem=filesystem,
        calendar=calendar,
        screen=screen,
        files=files,
        temporal=temporal,
        spatial=spatial,
        digital=digital,
        digital_provider=digital_provider,
        visual=visual,
        audio=audio,
        local_voice=local_voice,
        physical=physical,
        fusion=fusion,
        permission_policy=permission_policy,
        acquisition=acquisition,
    )
    # Phase 6A2 begins with a disabled policy boundary.  It does not activate
    # wake-word, background audio, or sensors during kernel startup.
    kernel.advanced_local = AdvancedLocalCapabilityController()
    # Install the same generation fence on every state mutation path after
    # composition is complete. Startup writes are still allowed for this
    # active generation, while a stale worker is rejected inside the commit
    # transaction after ownership changes.
    state.set_runtime_fence(runtime_fence)
    # Exposed for inspection and tests; WorldStore remains the entity authority.
    kernel.knowledge_graph = knowledge_graph
    return kernel


def main() -> None:
    sandy = create_kernel()
    sandy.start()
    atexit.register(sandy.shutdown)


if __name__ == "__main__":
    main()
