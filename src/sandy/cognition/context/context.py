from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.context.conversation import Conversation, ConversationMessage
from src.sandy.cognition.context.conversation_service import ConversationService
from src.sandy.core.identity.identity import SandyIdentity
from src.sandy.cognition.context.world import (
    WorldEntity,
    WorldModelError,
    WorldRelationship,
    WorldStore,
)

if TYPE_CHECKING:
    from src.sandy.agency.actions.agency import AgencyService
    from src.sandy.agency.agents.agents import AgentService
    from src.sandy.self.goals.goals import Goal, GoalsService, Motivation, Value
    from src.sandy.interfaces.cli.interaction import InterfaceService
    from src.sandy.cognition.learning.learning import LearningService
    from src.sandy.perception.text.perception import PerceptionService
    from src.sandy.self.personality.personality import PersonalityService
    from src.sandy.cognition.planning.planning import PlanningService


@dataclass(frozen=True)
class CurrentSituation:
    """Derived/explicit representation of what is currently relevant."""

    current_focus: str | None = None
    active_project: WorldEntity | None = None
    active_task: WorldEntity | None = None
    active_goal: WorldEntity | None = None
    recent_activity: WorldEntity | None = None
    upcoming_event: WorldEntity | None = None
    current_location: WorldEntity | None = None
    notes: str | None = None


@dataclass(frozen=True)
class CurrentInteraction:
    """Explicit current user interaction for one intelligence request."""

    input_text: str
    request_id: str
    conversation_id: str


@dataclass(frozen=True)
class ContextItem:
    """Normalized context fragment with explicit provenance."""

    source: str
    identifier: str | None
    content: str


@dataclass(frozen=True)
class ContextSnapshot:
    """Structured, inspectable context for future reasoning layers."""

    identity: dict[str, Any]
    conversation_id: str | None
    current_conversation: Conversation | None
    recent_conversation: list[ConversationMessage]
    active_projects: list[WorldEntity]
    active_tasks: list[WorldEntity]
    active_goals: list[WorldEntity]
    relevant_people: list[WorldEntity]
    relevant_preferences: list[WorldEntity]
    recent_events: list[WorldEntity]
    relevant_places: list[WorldEntity]
    relevant_organizations: list[WorldEntity]
    relationships: list[WorldRelationship]
    current_situation: CurrentSituation
    created_at: str
    # Structured Goals / Values / Motivation layer (additive; defaults keep
    # existing callers/tests compatible). Distinct from world-model active_goals.
    user_goals: list[Any] = field(default_factory=list)
    important_values: list[Any] = field(default_factory=list)
    relevant_motivations: list[Any] = field(default_factory=list)
    goal_conflicts: list[str] = field(default_factory=list)
    # Planning / Decision / Prediction slice (additive).
    active_plans: list[Any] = field(default_factory=list)
    active_plan_steps: list[Any] = field(default_factory=list)
    open_decisions: list[Any] = field(default_factory=list)
    active_predictions: list[Any] = field(default_factory=list)
    planning_blockers: list[str] = field(default_factory=list)
    # Personality / Presence / Relationship slice (additive).
    personality_profile: Any | None = None
    interaction_preferences: Any | None = None
    relationship_profile: Any | None = None
    presence_state: Any | None = None
    # Agency / Action slice (additive).
    pending_actions: list[Any] = field(default_factory=list)
    awaiting_approval_actions: list[Any] = field(default_factory=list)
    recent_action_outcomes: list[Any] = field(default_factory=list)
    recent_action_failures: list[Any] = field(default_factory=list)
    # Capability / Multi-Agent / Learning slice (additive).
    active_agents: list[Any] = field(default_factory=list)
    active_agent_tasks: list[Any] = field(default_factory=list)
    recent_experiences: list[Any] = field(default_factory=list)
    pending_learning_signals: list[Any] = field(default_factory=list)
    recent_learning_signals: list[Any] = field(default_factory=list)
    # Perception / Interface slice (additive).
    interface: Any | None = None
    interaction_session: Any | None = None
    perception_input: Any | None = None
    interaction_metadata: dict[str, Any] = field(default_factory=dict)
    # Persistence / Infrastructure slice (additive).
    infrastructure_status: str | None = None
    runtime_status: str | None = None
    persistence_status: str | None = None
    recovery_status: str | None = None
    # Memory relevance slice (additive; Phase 1 closure).
    relevant_memories: list[Any] = field(default_factory=list)
    memory_query: str | None = None
    # Stage 3 — intelligence assembly fields (additive).
    request_id: str | None = None
    current_interaction: CurrentInteraction | None = None
    relevant_knowledge: list[Any] = field(default_factory=list)
    # Stage 5/6 — canonical personal entity/relationship facts, bounded at assembly.
    relevant_personal_knowledge: list[Any] = field(default_factory=list)
    assembly_sources: tuple[str, ...] = ()
    # Stage 6 — conversation-scoped intelligence (not durable memory).
    conversational_state: Any | None = None
    # Phase 4 temporary observation/situation slice.
    current_situation_model: Any | None = None
    context_observation_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the snapshot into plain Python data."""

        def entity_dict(entity: WorldEntity | None) -> dict[str, Any] | None:
            return asdict(entity) if entity is not None else None

        def entities(items: list[WorldEntity]) -> list[dict[str, Any]]:
            return [asdict(item) for item in items]

        def model_dicts(items: list[Any]) -> list[dict[str, Any]]:
            result: list[dict[str, Any]] = []
            for item in items:
                if hasattr(item, "to_dict"):
                    result.append(item.to_dict())
                else:
                    result.append(asdict(item))
            return result

        situation = self.current_situation
        return {
            "identity": dict(self.identity),
            "conversation_id": self.conversation_id,
            "current_conversation": (
                asdict(self.current_conversation)
                if self.current_conversation is not None
                else None
            ),
            "recent_conversation": [asdict(item) for item in self.recent_conversation],
            "active_projects": entities(self.active_projects),
            "active_tasks": entities(self.active_tasks),
            "active_goals": entities(self.active_goals),
            "relevant_people": entities(self.relevant_people),
            "relevant_preferences": entities(self.relevant_preferences),
            "recent_events": entities(self.recent_events),
            "relevant_places": entities(self.relevant_places),
            "relevant_organizations": entities(self.relevant_organizations),
            "relationships": [asdict(item) for item in self.relationships],
            "current_situation": {
                "current_focus": situation.current_focus,
                "active_project": entity_dict(situation.active_project),
                "active_task": entity_dict(situation.active_task),
                "active_goal": entity_dict(situation.active_goal),
                "recent_activity": entity_dict(situation.recent_activity),
                "upcoming_event": entity_dict(situation.upcoming_event),
                "current_location": entity_dict(situation.current_location),
                "notes": situation.notes,
            },
            "created_at": self.created_at,
            "user_goals": model_dicts(self.user_goals),
            "important_values": model_dicts(self.important_values),
            "relevant_motivations": model_dicts(self.relevant_motivations),
            "goal_conflicts": list(self.goal_conflicts),
            "active_plans": model_dicts(self.active_plans),
            "active_plan_steps": model_dicts(self.active_plan_steps),
            "open_decisions": model_dicts(self.open_decisions),
            "active_predictions": model_dicts(self.active_predictions),
            "planning_blockers": list(self.planning_blockers),
            "personality_profile": (
                self.personality_profile.to_dict()
                if self.personality_profile is not None
                and hasattr(self.personality_profile, "to_dict")
                else self.personality_profile
            ),
            "interaction_preferences": (
                self.interaction_preferences.to_dict()
                if self.interaction_preferences is not None
                and hasattr(self.interaction_preferences, "to_dict")
                else self.interaction_preferences
            ),
            "relationship_profile": (
                self.relationship_profile.to_dict()
                if self.relationship_profile is not None
                and hasattr(self.relationship_profile, "to_dict")
                else self.relationship_profile
            ),
            "presence_state": (
                self.presence_state.to_dict()
                if self.presence_state is not None
                and hasattr(self.presence_state, "to_dict")
                else self.presence_state
            ),
            "pending_actions": model_dicts(self.pending_actions),
            "awaiting_approval_actions": model_dicts(self.awaiting_approval_actions),
            "recent_action_outcomes": model_dicts(self.recent_action_outcomes),
            "recent_action_failures": model_dicts(self.recent_action_failures),
            "active_agents": model_dicts(self.active_agents),
            "active_agent_tasks": model_dicts(self.active_agent_tasks),
            "recent_experiences": model_dicts(self.recent_experiences),
            "pending_learning_signals": model_dicts(self.pending_learning_signals),
            "recent_learning_signals": model_dicts(self.recent_learning_signals),
            "interface": (
                self.interface.to_dict()
                if self.interface is not None and hasattr(self.interface, "to_dict")
                else self.interface
            ),
            "interaction_session": (
                self.interaction_session.to_dict()
                if self.interaction_session is not None
                and hasattr(self.interaction_session, "to_dict")
                else self.interaction_session
            ),
            "perception_input": (
                self.perception_input.to_dict()
                if self.perception_input is not None
                and hasattr(self.perception_input, "to_dict")
                else self.perception_input
            ),
            "interaction_metadata": dict(self.interaction_metadata),
            "infrastructure_status": self.infrastructure_status,
            "runtime_status": self.runtime_status,
            "persistence_status": self.persistence_status,
            "recovery_status": self.recovery_status,
            "relevant_memories": model_dicts(self.relevant_memories),
            "memory_query": self.memory_query,
            "request_id": self.request_id,
            "current_interaction": (
                asdict(self.current_interaction)
                if self.current_interaction is not None
                else None
            ),
            "relevant_knowledge": model_dicts(self.relevant_knowledge),
            "relevant_personal_knowledge": model_dicts(
                self.relevant_personal_knowledge
            ),
            "assembly_sources": list(self.assembly_sources),
            "conversational_state": (
                self.conversational_state.to_dict()
                if self.conversational_state is not None
                and hasattr(self.conversational_state, "to_dict")
                else self.conversational_state
            ),
            "current_situation_model": (
                self.current_situation_model.to_dict()
                if self.current_situation_model is not None
                and hasattr(self.current_situation_model, "to_dict")
                else self.current_situation_model
            ),
            "context_observation_ids": list(self.context_observation_ids),
        }


@dataclass
class SituationOverrides:
    """Optional explicit situation fields persisted separately from derivation."""

    current_focus: str | None = None
    active_project_id: str | None = None
    active_task_id: str | None = None
    active_goal_id: str | None = None
    current_location_id: str | None = None
    notes: str | None = None
    updated_at: str | None = None


class ContextService:
    """Assembles world-model context without reasoning or model execution."""

    def __init__(
        self,
        world: WorldStore,
        identity: SandyIdentity,
        conversation: ConversationService | None = None,
        recent_events_limit: int = 5,
        goals_service: GoalsService | None = None,
        planning_service: PlanningService | None = None,
        personality_service: PersonalityService | None = None,
        agency_service: AgencyService | None = None,
        agent_service: AgentService | None = None,
        learning_service: LearningService | None = None,
        interface_service: InterfaceService | None = None,
        perception_service: PerceptionService | None = None,
        persistence_service: Any | None = None,
        memory_store: Any | None = None,
        relevant_memory_limit: int = 5,
        observation_service: Any | None = None,
    ) -> None:
        self.world = world
        self.identity = identity
        self.conversation = conversation
        self.recent_events_limit = recent_events_limit
        self.goals_service = goals_service
        self.planning_service = planning_service
        self.personality_service = personality_service
        self.agency_service = agency_service
        self.agent_service = agent_service
        self.learning_service = learning_service
        self.interface_service = interface_service
        self.perception_service = perception_service
        self.persistence_service = persistence_service
        self.memory_store = memory_store
        self.relevant_memory_limit = max(1, relevant_memory_limit)
        self.observation_service = observation_service

    def initialize(self) -> None:
        self.world.initialize()
        self.world.state.execute(
            """
            CREATE TABLE IF NOT EXISTS context_situation (
                id TEXT PRIMARY KEY CHECK (id = 'current'),
                current_focus TEXT,
                active_project_id TEXT,
                active_task_id TEXT,
                active_goal_id TEXT,
                current_location_id TEXT,
                notes TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (active_project_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE SET NULL,
                FOREIGN KEY (active_task_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE SET NULL,
                FOREIGN KEY (active_goal_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE SET NULL,
                FOREIGN KEY (current_location_id)
                    REFERENCES world_entities(entity_id)
                    ON DELETE SET NULL
            )
            """
        )

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    # --- Entity / relationship pass-through API ---

    def create_entity(self, *args: Any, **kwargs: Any) -> WorldEntity:
        return self.world.create_entity(*args, **kwargs)

    def get_entity(self, entity_id: str) -> WorldEntity | None:
        return self.world.get_entity(entity_id)

    def update_entity(self, *args: Any, **kwargs: Any) -> WorldEntity:
        return self.world.update_entity(*args, **kwargs)

    def delete_entity(self, entity_id: str) -> bool:
        return self.world.delete_entity(entity_id)

    def create_relationship(self, *args: Any, **kwargs: Any) -> WorldRelationship:
        return self.world.create_relationship(*args, **kwargs)

    def get_relationship(self, relationship_id: str) -> WorldRelationship | None:
        return self.world.get_relationship(relationship_id)

    def delete_relationship(self, relationship_id: str) -> bool:
        return self.world.delete_relationship(relationship_id)

    def list_relationships(
        self,
        entity_id: str | None = None,
    ) -> list[WorldRelationship]:
        return self.world.list_relationships(entity_id=entity_id)

    # --- Deterministic retrieval ---

    def get_active_projects(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="project", status="active")

    def get_active_tasks(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="task", status="active")

    def get_active_goals(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="goal", status="active")

    def get_people(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="person")

    def get_preferences(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="preference", status="active")

    def get_places(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="place", status="active")

    def get_organizations(self) -> list[WorldEntity]:
        return self.world.list_entities(entity_type="organization", status="active")

    def get_recent_events(self, limit: int | None = None) -> list[WorldEntity]:
        window = self.recent_events_limit if limit is None else limit
        if window < 1:
            raise WorldModelError("limit must be >= 1")

        events = self.world.list_entities(entity_type="event")
        # Prefer observed_at, then updated_at, then created_at; newest first.
        def sort_key(entity: WorldEntity) -> str:
            return entity.observed_at or entity.updated_at or entity.created_at

        ordered = sorted(events, key=sort_key, reverse=True)
        return list(reversed(ordered[:window]))

    # --- Situation overrides ---

    def _load_overrides(self) -> SituationOverrides:
        row = self.world.state.fetch_one(
            """
            SELECT
                current_focus,
                active_project_id,
                active_task_id,
                active_goal_id,
                current_location_id,
                notes,
                updated_at
            FROM context_situation
            WHERE id = 'current'
            """
        )
        if row is None:
            return SituationOverrides()
        return SituationOverrides(
            current_focus=row[0],
            active_project_id=row[1],
            active_task_id=row[2],
            active_goal_id=row[3],
            current_location_id=row[4],
            notes=row[5],
            updated_at=row[6],
        )

    def set_situation(
        self,
        *,
        current_focus: str | None = None,
        active_project_id: str | None = None,
        active_task_id: str | None = None,
        active_goal_id: str | None = None,
        current_location_id: str | None = None,
        notes: str | None = None,
        clear_focus: bool = False,
        clear_notes: bool = False,
        clear_active_project: bool = False,
        clear_active_task: bool = False,
        clear_active_goal: bool = False,
        clear_current_location: bool = False,
    ) -> SituationOverrides:
        """Persist explicit situation overrides. Does not invent missing world data."""
        current = self._load_overrides()

        def resolve_entity(entity_id: str | None, label: str) -> str | None:
            if entity_id is None:
                return None
            entity = self.world.require_entity(entity_id)
            expected = {
                "active_project_id": "project",
                "active_task_id": "task",
                "active_goal_id": "goal",
                "current_location_id": "place",
            }[label]
            if entity.entity_type != expected:
                raise WorldModelError(
                    f"{label} must reference a {expected}, got {entity.entity_type}"
                )
            return entity_id

        next_focus = None if clear_focus else (
            current.current_focus if current_focus is None else current_focus
        )
        next_notes = None if clear_notes else (
            current.notes if notes is None else notes
        )
        next_project = None if clear_active_project else (
            current.active_project_id
            if active_project_id is None
            else resolve_entity(active_project_id, "active_project_id")
        )
        next_task = None if clear_active_task else (
            current.active_task_id
            if active_task_id is None
            else resolve_entity(active_task_id, "active_task_id")
        )
        next_goal = None if clear_active_goal else (
            current.active_goal_id
            if active_goal_id is None
            else resolve_entity(active_goal_id, "active_goal_id")
        )
        next_location = None if clear_current_location else (
            current.current_location_id
            if current_location_id is None
            else resolve_entity(current_location_id, "current_location_id")
        )

        updated_at = self._now()
        self.world.state.execute(
            """
            INSERT INTO context_situation (
                id,
                current_focus,
                active_project_id,
                active_task_id,
                active_goal_id,
                current_location_id,
                notes,
                updated_at
            )
            VALUES ('current', ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                current_focus = excluded.current_focus,
                active_project_id = excluded.active_project_id,
                active_task_id = excluded.active_task_id,
                active_goal_id = excluded.active_goal_id,
                current_location_id = excluded.current_location_id,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (
                next_focus,
                next_project,
                next_task,
                next_goal,
                next_location,
                next_notes,
                updated_at,
            ),
        )
        return self._load_overrides()

    def _newest_active(self, entities: list[WorldEntity]) -> WorldEntity | None:
        if not entities:
            return None
        return max(entities, key=lambda item: (item.updated_at, item.entity_id))

    def get_current_situation(self) -> CurrentSituation:
        """
        Build current situation from explicit overrides + stored world data.

        Never fabricates entities that do not exist.
        """
        overrides = self._load_overrides()
        active_projects = self.get_active_projects()
        active_tasks = self.get_active_tasks()
        active_goals = self.get_active_goals()
        places = self.get_places()
        recent_events = self.get_recent_events()
        upcoming_events = [
            entity
            for entity in self.world.list_entities(entity_type="event")
            if entity.temporal_class == "upcoming" and entity.status == "active"
        ]

        def pick(
            override_id: str | None,
            candidates: list[WorldEntity],
        ) -> WorldEntity | None:
            if override_id is not None:
                entity = self.world.get_entity(override_id)
                return entity
            return self._newest_active(candidates)

        recent_activity = recent_events[-1] if recent_events else None
        upcoming = self._newest_active(upcoming_events)

        return CurrentSituation(
            current_focus=overrides.current_focus,
            active_project=pick(overrides.active_project_id, active_projects),
            active_task=pick(overrides.active_task_id, active_tasks),
            active_goal=pick(overrides.active_goal_id, active_goals),
            recent_activity=recent_activity,
            upcoming_event=upcoming,
            current_location=pick(overrides.current_location_id, places),
            notes=overrides.notes,
        )

    def build_context_snapshot(
        self,
        conversation_id: str | None = None,
        session_id: str | None = None,
        *,
        memory_query: str | None = None,
    ) -> ContextSnapshot:
        """
        Assemble a deterministic context snapshot.

        Conversation fields are isolated to the requested conversation_id.
        World entities are global shared state unless filtered by retrieval APIs.
        When memory_query is provided, relevant durable memories are ranked
        and included without requiring memory IDs.
        """
        current_conversation: Conversation | None = None
        recent_conversation: list[ConversationMessage] = []

        if conversation_id is not None:
            if self.conversation is None:
                raise WorldModelError(
                    "Conversation service is required for conversation context"
                )
            current_conversation = self.conversation.get_conversation(conversation_id)
            if current_conversation is None:
                raise WorldModelError(f"Unknown conversation: {conversation_id}")
            recent_conversation = self.conversation.build_short_term_context(
                conversation_id
            )

        active_projects = self.get_active_projects()
        active_tasks = self.get_active_tasks()
        active_goals = self.get_active_goals()
        people = self.get_people()
        preferences = self.get_preferences()
        recent_events = self.get_recent_events()
        places = self.get_places()
        organizations = self.get_organizations()

        entity_ids = {
            entity.entity_id
            for entity in (
                active_projects
                + active_tasks
                + active_goals
                + people
                + preferences
                + recent_events
                + places
                + organizations
            )
        }
        relationships = [
            relationship
            for relationship in self.world.list_relationships()
            if (
                relationship.source_entity_id in entity_ids
                or relationship.target_entity_id in entity_ids
            )
        ]

        situation = self.get_current_situation()
        user_goals: list[Any] = []
        important_values: list[Any] = []
        relevant_motivations: list[Any] = []
        goal_conflicts: list[str] = []
        if self.goals_service is not None:
            active_ids = {entity.entity_id for entity in active_projects + active_tasks}
            if situation.active_project is not None:
                active_ids.add(situation.active_project.entity_id)
            if situation.active_task is not None:
                active_ids.add(situation.active_task.entity_id)
            user_goals = self.goals_service.relevant_goals(
                active_entity_ids=active_ids,
                current_focus=situation.current_focus,
            )
            # Important values: globally important + values linked to relevant goals.
            important = {
                value.value_id: value
                for value in self.goals_service.list_important_values()
            }
            for goal in user_goals:
                for value in self.goals_service.list_goal_values(goal.goal_id):
                    important[value.value_id] = value
            important_values = sorted(
                important.values(),
                key=lambda item: (-item.importance, item.value_id),
            )
            relevant_motivations = self.goals_service.relevant_motivations_for_goals(
                user_goals
            )
            goal_conflicts = self.goals_service.detect_conflicts()

        active_plans: list[Any] = []
        active_plan_steps: list[Any] = []
        open_decisions: list[Any] = []
        active_predictions: list[Any] = []
        planning_blockers: list[str] = []
        if self.planning_service is not None:
            slice_data = self.planning_service.context_slice(
                relevant_goal_ids={goal.goal_id for goal in user_goals}
            )
            active_plans = slice_data["active_plans"]
            active_plan_steps = slice_data["active_plan_steps"]
            open_decisions = slice_data["open_decisions"]
            active_predictions = slice_data["active_predictions"]
            planning_blockers = slice_data["planning_blockers"]

        personality_profile = None
        interaction_preferences = None
        relationship_profile = None
        presence_state = None
        if self.personality_service is not None:
            personality_profile = self.personality_service.get_personality()
            interaction_preferences = (
                self.personality_service.get_interaction_preferences()
            )
            relationship_profile = self.personality_service.get_relationship()
            if conversation_id is not None:
                presence_state = self.personality_service.get_presence(conversation_id)

        pending_actions: list[Any] = []
        awaiting_approval_actions: list[Any] = []
        recent_action_outcomes: list[Any] = []
        recent_action_failures: list[Any] = []
        if self.agency_service is not None:
            agency_slice = self.agency_service.context_slice()
            pending_actions = agency_slice["pending_actions"]
            awaiting_approval_actions = agency_slice["awaiting_approval_actions"]
            recent_action_outcomes = agency_slice["recent_action_outcomes"]
            recent_action_failures = agency_slice["recent_action_failures"]

        active_agents: list[Any] = []
        active_agent_tasks: list[Any] = []
        if self.agent_service is not None:
            agent_slice = self.agent_service.context_slice()
            active_agents = agent_slice["active_agents"]
            active_agent_tasks = agent_slice["active_agent_tasks"]

        recent_experiences: list[Any] = []
        pending_learning_signals: list[Any] = []
        recent_learning_signals: list[Any] = []
        if self.learning_service is not None:
            learning_slice = self.learning_service.context_slice()
            recent_experiences = learning_slice["recent_experiences"]
            pending_learning_signals = learning_slice["pending_learning_signals"]
            recent_learning_signals = learning_slice["recent_learning_signals"]

        interface = None
        interaction_session = None
        perception_input = None
        interaction_metadata: dict[str, Any] = {}
        if self.interface_service is not None:
            interface_slice = self.interface_service.context_slice(session_id=session_id)
            interface = interface_slice["interface"]
            interaction_session = interface_slice["interaction_session"]
            if interaction_session is not None:
                interaction_metadata = {
                    "session_id": interaction_session.session_id,
                    "interface_id": interaction_session.interface_id,
                    "session_status": interaction_session.status,
                }
        if self.perception_service is not None and session_id is not None:
            perception_slice = self.perception_service.context_slice(
                session_id=session_id
            )
            perception_input = perception_slice["perception_input"]

        infrastructure_status = None
        runtime_status = None
        persistence_status = None
        recovery_status = None
        if self.persistence_service is not None:
            infra = self.persistence_service.context_slice()
            infrastructure_status = infra.get("infrastructure_status")
            runtime_status = infra.get("runtime_status")
            persistence_status = infra.get("persistence_status")
            recovery_status = infra.get("recovery_status")

        relevant_memories: list[Any] = []
        if memory_query and self.memory_store is not None:
            matches = self.memory_store.search_relevant(
                memory_query,
                limit=self.relevant_memory_limit,
            )
            relevant_memories = [match.memory for match in matches]

        current_situation_model = None
        context_observation_ids: list[str] = []
        if self.observation_service is not None:
            observation_scope = (
                f"{self.identity.identity_id}:{conversation_id}"
                if conversation_id is not None
                else self.identity.identity_id
            )
            current_situation_model = self.observation_service.current_situation(
                observation_scope
            )
            context_observation_ids = [
                observation_id
                for claim in current_situation_model.claims
                for observation_id in claim.supporting_observation_ids
            ]

        return ContextSnapshot(
            identity={
                "name": self.identity.name,
                "identity_id": self.identity.identity_id,
                "version": self.identity.version,
                "created_at": self.identity.created_at,
            },
            conversation_id=conversation_id,
            current_conversation=current_conversation,
            recent_conversation=recent_conversation,
            active_projects=active_projects,
            active_tasks=active_tasks,
            active_goals=active_goals,
            relevant_people=people,
            relevant_preferences=preferences,
            recent_events=recent_events,
            relevant_places=places,
            relevant_organizations=organizations,
            relationships=relationships,
            current_situation=situation,
            created_at=self._now(),
            user_goals=user_goals,
            important_values=important_values,
            relevant_motivations=relevant_motivations,
            goal_conflicts=goal_conflicts,
            active_plans=active_plans,
            active_plan_steps=active_plan_steps,
            open_decisions=open_decisions,
            active_predictions=active_predictions,
            planning_blockers=planning_blockers,
            personality_profile=personality_profile,
            interaction_preferences=interaction_preferences,
            relationship_profile=relationship_profile,
            presence_state=presence_state,
            pending_actions=pending_actions,
            awaiting_approval_actions=awaiting_approval_actions,
            recent_action_outcomes=recent_action_outcomes,
            recent_action_failures=recent_action_failures,
            active_agents=active_agents,
            active_agent_tasks=active_agent_tasks,
            recent_experiences=recent_experiences,
            pending_learning_signals=pending_learning_signals,
            recent_learning_signals=recent_learning_signals,
            interface=interface,
            interaction_session=interaction_session,
            perception_input=perception_input,
            interaction_metadata=interaction_metadata,
            infrastructure_status=infrastructure_status,
            runtime_status=runtime_status,
            persistence_status=persistence_status,
            recovery_status=recovery_status,
            relevant_memories=relevant_memories,
            memory_query=memory_query,
            current_situation_model=current_situation_model,
            context_observation_ids=context_observation_ids,
        )
