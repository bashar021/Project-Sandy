from .config import SandyConfig, get_config
from .context import ContextService
from .conversation import ConversationStore
from .conversation_service import ConversationService
from .identity import SandyIdentity, load_or_create_identity
from .knowledge import KnowledgeStore
from .memory import MemoryStore
from .model import MockModel, ModelInterface
from .state import SandyState
from .world import WorldStore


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
    ) -> None:
        self.config = config
        self.identity = identity
        self.state = state
        self.memory = memory
        self.knowledge = knowledge
        self.conversation = conversation
        self.context = context

    def start(self) -> None:
        self.state.initialize()
        self.memory.initialize()
        self.knowledge.initialize()
        self.conversation.store.initialize()
        self.context.initialize()

        print(f"{self.identity.name} is starting...")
        print(f"Identity ID: {self.identity.identity_id}")
        print(f"Version: {self.identity.version}")
        print(f"Environment: {self.config.environment}")
        print(f"Data directory: {self.config.data_dir}")

        startup_memory_id = f"startup-{self.identity.identity_id}"

        if self.memory.recall(startup_memory_id) is None:
            self.memory.remember(
                memory_id=startup_memory_id,
                memory_type="system",
                content="Sandy started successfully.",
            )


def create_kernel(
    config: SandyConfig | None = None,
    model: ModelInterface | None = None,
) -> SandyKernel:
    """Build a fully wired Sandy kernel with conversation and context support."""
    if config is None:
        config = get_config()

    database_path = config.data_dir / "sandy.db"
    state = SandyState(database_path)
    state.initialize()

    identity = load_or_create_identity(state)

    memory = MemoryStore(state)
    memory.initialize()

    knowledge = KnowledgeStore(state)
    knowledge.initialize()

    conversation_store = ConversationStore(state)
    conversation_store.initialize()

    if model is None:
        model = MockModel()

    conversation = ConversationService(
        store=conversation_store,
        model=model,
        context_window=config.conversation_context_window,
    )

    world = WorldStore(state)
    context = ContextService(
        world=world,
        identity=identity,
        conversation=conversation,
        recent_events_limit=config.recent_events_limit,
    )
    context.initialize()

    return SandyKernel(
        config=config,
        identity=identity,
        state=state,
        memory=memory,
        knowledge=knowledge,
        conversation=conversation,
        context=context,
    )


def main() -> None:
    sandy = create_kernel()
    sandy.start()


if __name__ == "__main__":
    main()
