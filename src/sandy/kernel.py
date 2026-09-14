from .config import SandyConfig, get_config
from .identity import SandyIdentity, load_or_create_identity
from .memory import MemoryStore
from .state import SandyState
from .knowledge import KnowledgeStore
from .config import SandyConfig, get_config

class SandyKernel:
    """The central runtime for Sandy."""

    def __init__(
        self,
        config: SandyConfig,
        identity: SandyIdentity,
        state: SandyState,
        memory: MemoryStore,
        knowledge: KnowledgeStore,
    ) -> None:
        self.config = config
        self.identity = identity
        self.state = state
        self.memory = memory
        self.knowledge = knowledge

    def start(self) -> None:
        self.state.initialize()
        self.memory.initialize()
        self.knowledge.initialize()
                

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


def main() -> None:
    config = get_config()

    database_path = config.data_dir / "sandy.db"
    state = SandyState(database_path)
    state.initialize()

    identity = load_or_create_identity(state)

    memory = MemoryStore(state)
    memory.initialize()
    knowledge = KnowledgeStore(state)
    knowledge.initialize()

    sandy = SandyKernel(
        config=config,
        identity=identity,
        state=state,
        memory=memory,
        knowledge=knowledge,
    )

    sandy.start()


if __name__ == "__main__":
    main()