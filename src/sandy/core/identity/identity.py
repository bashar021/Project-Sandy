from dataclasses import dataclass
from datetime import datetime, timezone

from src.sandy.infrastructure.persistence.state import SandyState


@dataclass
class SandyIdentity:
    """Persistent identity for Sandy."""

    name: str
    identity_id: str
    created_at: str
    version: str = "0.1.0"


def create_identity() -> SandyIdentity:
    return SandyIdentity(
        name="Sandy",
        identity_id="sandy-primary",
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def load_or_create_identity(state: SandyState) -> SandyIdentity:
    identity_id = state.get("identity_id")

    if identity_id is not None:
        return SandyIdentity(
            name=state.get("identity_name") or "Sandy",
            identity_id=identity_id,
            created_at=state.get("identity_created_at") or "",
            version=state.get("identity_version") or "0.1.0",
        )

    identity = create_identity()

    state.set("identity_name", identity.name)
    state.set("identity_id", identity.identity_id)
    state.set("identity_created_at", identity.created_at)
    state.set("identity_version", identity.version)

    return identity