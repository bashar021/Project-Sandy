from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState
from src.sandy.cognition.context.world import PROVENANCE_SOURCES


PRIMARY_PERSONALITY_ID = "personality-primary"
PRIMARY_PREFERENCE_ID = "preference-primary"
PRIMARY_RELATIONSHIP_ID = "relationship-primary"
PRIMARY_SUBJECT_ID = "user-primary"

COMMUNICATION_STYLES = frozenset(
    {"clear", "conversational", "technical", "concise", "detailed"}
)
VERBOSITY = frozenset({"low", "medium", "high"})
FORMALITY = frozenset({"casual", "neutral", "formal"})
WARMTH = frozenset({"reserved", "balanced", "warm"})
DIRECTNESS = frozenset({"gentle", "balanced", "direct"})
HUMOR = frozenset({"none", "light", "moderate"})
EXPLANATION_DEPTH = frozenset({"minimal", "standard", "deep"})
INITIATIVE = frozenset({"reactive", "balanced", "proactive"})

RESPONSE_STYLES = frozenset({"conversational", "technical", "concise", "detailed"})
TECHNICAL_DEPTH = frozenset({"low", "medium", "high", "detailed"})
PROACTIVE_SUGGESTIONS = frozenset({"enabled", "disabled"})
CLARIFICATION = frozenset({"minimal", "standard", "frequent"})
FORMATTING = frozenset({"plain", "structured", "mixed"})

INTERACTION_MODES = frozenset(
    {"normal", "focused", "technical", "planning", "exploratory", "supportive"}
)
TONES = frozenset({"neutral", "warm", "direct", "formal", "casual"})
RELATIONSHIP_TYPES = frozenset(
    {"user", "collaborator", "operator", "administrator", "developer", "other"}
)
MILESTONE_TYPES = frozenset(
    {
        "first_conversation",
        "important_project_started",
        "major_correction",
        "preference_updated",
        "phase_completed",
        "other",
    }
)


class PersonalityError(ValueError):
    """Raised for invalid personality/presence/relationship operations."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class PersonalityProfile:
    personality_id: str
    name: str
    description: str
    communication_style: str
    verbosity: str
    formality: str
    warmth: str
    directness: str
    humor: str
    explanation_depth: str
    initiative: str
    version: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionPreferences:
    preference_id: str
    subject_id: str
    verbosity: str
    response_style: str
    technical_depth: str
    explanation_preference: str
    proactive_suggestions: str
    clarification_preference: str
    formatting_preference: str
    language: str
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PresenceState:
    presence_id: str
    conversation_id: str
    interaction_mode: str
    tone: str
    focus: str | None
    active_preference_source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RelationshipProfile:
    relationship_id: str
    subject_id: str
    relationship_type: str
    familiarity: str
    communication_notes: str
    source: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RelationshipFact:
    fact_id: str
    relationship_id: str
    content: str
    source: str
    memory_id: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RelationshipMilestone:
    milestone_id: str
    relationship_id: str
    milestone_type: str
    description: str
    conversation_id: str | None
    source: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionContext:
    """Structured presentation context for the model boundary (not persisted)."""

    personality: dict[str, Any] | None
    preferences: dict[str, Any] | None
    presence: dict[str, Any] | None
    relationship: dict[str, Any] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "personality": self.personality,
            "preferences": self.preferences,
            "presence": self.presence,
            "relationship": self.relationship,
        }


DEFAULT_PERSONALITY = {
    "name": "Sandy Default",
    "description": "Default Phase 1 interaction personality",
    "communication_style": "conversational",
    "verbosity": "medium",
    "formality": "neutral",
    "warmth": "warm",
    "directness": "balanced",
    "humor": "light",
    "explanation_depth": "standard",
    "initiative": "balanced",
    "version": "1.0.0",
}

DEFAULT_PREFERENCES = {
    "verbosity": "medium",
    "response_style": "conversational",
    "technical_depth": "medium",
    "explanation_preference": "standard",
    "proactive_suggestions": "enabled",
    "clarification_preference": "minimal",
    "formatting_preference": "structured",
    "language": "en",
}


class PersonalityStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS personality_profiles (
                personality_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                communication_style TEXT NOT NULL,
                verbosity TEXT NOT NULL,
                formality TEXT NOT NULL,
                warmth TEXT NOT NULL,
                directness TEXT NOT NULL,
                humor TEXT NOT NULL,
                explanation_depth TEXT NOT NULL,
                initiative TEXT NOT NULL,
                version TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS interaction_preferences (
                preference_id TEXT PRIMARY KEY,
                subject_id TEXT NOT NULL,
                verbosity TEXT NOT NULL,
                response_style TEXT NOT NULL,
                technical_depth TEXT NOT NULL,
                explanation_preference TEXT NOT NULL,
                proactive_suggestions TEXT NOT NULL,
                clarification_preference TEXT NOT NULL,
                formatting_preference TEXT NOT NULL,
                language TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS relationship_profiles (
                relationship_id TEXT PRIMARY KEY,
                subject_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                familiarity TEXT NOT NULL,
                communication_notes TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS relationship_facts (
                fact_id TEXT PRIMARY KEY,
                relationship_id TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                memory_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (relationship_id)
                    REFERENCES relationship_profiles(relationship_id)
                    ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS relationship_milestones (
                milestone_id TEXT PRIMARY KEY,
                relationship_id TEXT NOT NULL,
                milestone_type TEXT NOT NULL,
                description TEXT NOT NULL,
                conversation_id TEXT,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (relationship_id)
                    REFERENCES relationship_profiles(relationship_id)
                    ON DELETE CASCADE
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS presence_states (
                presence_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL UNIQUE,
                interaction_mode TEXT NOT NULL,
                tone TEXT NOT NULL,
                focus TEXT,
                active_preference_source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_relationship_profiles_subject
            ON relationship_profiles (subject_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_relationship_facts_rel
            ON relationship_facts (relationship_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_relationship_milestones_rel
            ON relationship_milestones (relationship_id)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_presence_conversation
            ON presence_states (conversation_id)
            """
        )

    def get_profile(self, personality_id: str = PRIMARY_PERSONALITY_ID) -> PersonalityProfile | None:
        row = self.state.fetch_one(
            """
            SELECT personality_id, name, description, communication_style, verbosity,
                   formality, warmth, directness, humor, explanation_depth, initiative,
                   version, created_at, updated_at
            FROM personality_profiles WHERE personality_id = ?
            """,
            (personality_id,),
        )
        if row is None:
            return None
        return PersonalityProfile(
            personality_id=row[0],
            name=row[1],
            description=row[2],
            communication_style=row[3],
            verbosity=row[4],
            formality=row[5],
            warmth=row[6],
            directness=row[7],
            humor=row[8],
            explanation_depth=row[9],
            initiative=row[10],
            version=row[11],
            created_at=row[12],
            updated_at=row[13],
        )

    def upsert_profile(self, **kwargs: Any) -> PersonalityProfile:
        current = self.get_profile(kwargs.get("personality_id", PRIMARY_PERSONALITY_ID))
        now = _now()
        data = {**DEFAULT_PERSONALITY}
        if current is not None:
            data.update(current.to_dict())
        data.update(kwargs)
        data["personality_id"] = data.get("personality_id", PRIMARY_PERSONALITY_ID)
        self._validate_personality(data)
        if current is None:
            data["created_at"] = now
        else:
            data["created_at"] = current.created_at
        data["updated_at"] = now
        self.state.execute(
            """
            INSERT INTO personality_profiles (
                personality_id, name, description, communication_style, verbosity,
                formality, warmth, directness, humor, explanation_depth, initiative,
                version, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(personality_id) DO UPDATE SET
                name=excluded.name,
                description=excluded.description,
                communication_style=excluded.communication_style,
                verbosity=excluded.verbosity,
                formality=excluded.formality,
                warmth=excluded.warmth,
                directness=excluded.directness,
                humor=excluded.humor,
                explanation_depth=excluded.explanation_depth,
                initiative=excluded.initiative,
                version=excluded.version,
                updated_at=excluded.updated_at
            """,
            (
                data["personality_id"],
                data["name"],
                data["description"],
                data["communication_style"],
                data["verbosity"],
                data["formality"],
                data["warmth"],
                data["directness"],
                data["humor"],
                data["explanation_depth"],
                data["initiative"],
                data["version"],
                data["created_at"],
                data["updated_at"],
            ),
        )
        profile = self.get_profile(data["personality_id"])
        assert profile is not None
        return profile

    def _validate_personality(self, data: dict[str, Any]) -> None:
        checks = {
            "communication_style": COMMUNICATION_STYLES,
            "verbosity": VERBOSITY,
            "formality": FORMALITY,
            "warmth": WARMTH,
            "directness": DIRECTNESS,
            "humor": HUMOR,
            "explanation_depth": EXPLANATION_DEPTH,
            "initiative": INITIATIVE,
        }
        for key, allowed in checks.items():
            if data.get(key) not in allowed:
                raise PersonalityError(f"Invalid {key}: {data.get(key)}")
        if not isinstance(data.get("name"), str) or not data["name"].strip():
            raise PersonalityError("Personality name must be non-empty")
        if not isinstance(data.get("version"), str) or not data["version"].strip():
            raise PersonalityError("Personality version must be non-empty")


class PreferenceStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        # Tables created by PersonalityStore.initialize in service.
        return None

    def get_preferences(
        self,
        preference_id: str = PRIMARY_PREFERENCE_ID,
    ) -> InteractionPreferences | None:
        row = self.state.fetch_one(
            """
            SELECT preference_id, subject_id, verbosity, response_style,
                   technical_depth, explanation_preference, proactive_suggestions,
                   clarification_preference, formatting_preference, language,
                   source, created_at, updated_at
            FROM interaction_preferences WHERE preference_id = ?
            """,
            (preference_id,),
        )
        if row is None:
            return None
        return InteractionPreferences(
            preference_id=row[0],
            subject_id=row[1],
            verbosity=row[2],
            response_style=row[3],
            technical_depth=row[4],
            explanation_preference=row[5],
            proactive_suggestions=row[6],
            clarification_preference=row[7],
            formatting_preference=row[8],
            language=row[9],
            source=row[10],
            created_at=row[11],
            updated_at=row[12],
        )

    def upsert_preferences(self, **kwargs: Any) -> InteractionPreferences:
        preference_id = kwargs.get("preference_id", PRIMARY_PREFERENCE_ID)
        current = self.get_preferences(preference_id)
        now = _now()
        data = {
            "preference_id": preference_id,
            "subject_id": PRIMARY_SUBJECT_ID,
            **DEFAULT_PREFERENCES,
            "source": "system",
        }
        if current is not None:
            data.update(current.to_dict())
        data.update(kwargs)
        self._validate(data)
        if current is None:
            data["created_at"] = now
        else:
            data["created_at"] = current.created_at
        data["updated_at"] = now
        if data.get("source") not in PROVENANCE_SOURCES:
            raise PersonalityError(f"Invalid provenance source: {data.get('source')}")
        self.state.execute(
            """
            INSERT INTO interaction_preferences (
                preference_id, subject_id, verbosity, response_style,
                technical_depth, explanation_preference, proactive_suggestions,
                clarification_preference, formatting_preference, language,
                source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(preference_id) DO UPDATE SET
                subject_id=excluded.subject_id,
                verbosity=excluded.verbosity,
                response_style=excluded.response_style,
                technical_depth=excluded.technical_depth,
                explanation_preference=excluded.explanation_preference,
                proactive_suggestions=excluded.proactive_suggestions,
                clarification_preference=excluded.clarification_preference,
                formatting_preference=excluded.formatting_preference,
                language=excluded.language,
                source=excluded.source,
                updated_at=excluded.updated_at
            """,
            (
                data["preference_id"],
                data["subject_id"],
                data["verbosity"],
                data["response_style"],
                data["technical_depth"],
                data["explanation_preference"],
                data["proactive_suggestions"],
                data["clarification_preference"],
                data["formatting_preference"],
                data["language"],
                data["source"],
                data["created_at"],
                data["updated_at"],
            ),
        )
        prefs = self.get_preferences(preference_id)
        assert prefs is not None
        return prefs

    def _validate(self, data: dict[str, Any]) -> None:
        checks = {
            "verbosity": VERBOSITY,
            "response_style": RESPONSE_STYLES,
            "technical_depth": TECHNICAL_DEPTH,
            "explanation_preference": EXPLANATION_DEPTH,
            "proactive_suggestions": PROACTIVE_SUGGESTIONS,
            "clarification_preference": CLARIFICATION,
            "formatting_preference": FORMATTING,
        }
        for key, allowed in checks.items():
            if data.get(key) not in allowed:
                raise PersonalityError(f"Invalid {key}: {data.get(key)}")
        if not isinstance(data.get("language"), str) or not data["language"].strip():
            raise PersonalityError("language must be non-empty")


class RelationshipStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def get_relationship(
        self,
        relationship_id: str = PRIMARY_RELATIONSHIP_ID,
    ) -> RelationshipProfile | None:
        row = self.state.fetch_one(
            """
            SELECT relationship_id, subject_id, relationship_type, familiarity,
                   communication_notes, source, created_at, updated_at
            FROM relationship_profiles WHERE relationship_id = ?
            """,
            (relationship_id,),
        )
        if row is None:
            return None
        return RelationshipProfile(
            relationship_id=row[0],
            subject_id=row[1],
            relationship_type=row[2],
            familiarity=row[3],
            communication_notes=row[4],
            source=row[5],
            created_at=row[6],
            updated_at=row[7],
        )

    def upsert_relationship(self, **kwargs: Any) -> RelationshipProfile:
        relationship_id = kwargs.get("relationship_id", PRIMARY_RELATIONSHIP_ID)
        current = self.get_relationship(relationship_id)
        now = _now()
        data = {
            "relationship_id": relationship_id,
            "subject_id": PRIMARY_SUBJECT_ID,
            "relationship_type": "user",
            "familiarity": "new",
            "communication_notes": "",
            "source": "system",
        }
        if current is not None:
            data.update(current.to_dict())
        data.update(kwargs)
        # Reject psychologically loaded relationship types that are not allowed.
        banned = {"friend", "partner", "family", "best_friend", "lover"}
        if str(data["relationship_type"]).lower() in banned:
            raise PersonalityError(
                "Relationship type must be explicit operational category, not social label"
            )
        if data["relationship_type"] not in RELATIONSHIP_TYPES:
            raise PersonalityError(
                f"Invalid relationship_type: {data['relationship_type']}"
            )
        if data["source"] not in PROVENANCE_SOURCES:
            raise PersonalityError(f"Invalid provenance source: {data['source']}")
        if not isinstance(data.get("familiarity"), str) or not data["familiarity"].strip():
            raise PersonalityError("familiarity must be non-empty")
        data["created_at"] = current.created_at if current else now
        data["updated_at"] = now
        self.state.execute(
            """
            INSERT INTO relationship_profiles (
                relationship_id, subject_id, relationship_type, familiarity,
                communication_notes, source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(relationship_id) DO UPDATE SET
                subject_id=excluded.subject_id,
                relationship_type=excluded.relationship_type,
                familiarity=excluded.familiarity,
                communication_notes=excluded.communication_notes,
                source=excluded.source,
                updated_at=excluded.updated_at
            """,
            (
                data["relationship_id"],
                data["subject_id"],
                data["relationship_type"],
                data["familiarity"],
                data["communication_notes"],
                data["source"],
                data["created_at"],
                data["updated_at"],
            ),
        )
        relationship = self.get_relationship(relationship_id)
        assert relationship is not None
        return relationship

    def add_fact(
        self,
        content: str,
        *,
        relationship_id: str = PRIMARY_RELATIONSHIP_ID,
        source: str = "explicit",
        memory_id: str | None = None,
        fact_id: str | None = None,
    ) -> RelationshipFact:
        if self.get_relationship(relationship_id) is None:
            raise PersonalityError(f"Unknown relationship: {relationship_id}")
        if not isinstance(content, str) or not content.strip():
            raise PersonalityError("Fact content must be non-empty")
        if source not in PROVENANCE_SOURCES:
            raise PersonalityError(f"Invalid provenance source: {source}")
        if fact_id is None:
            fact_id = f"relfact-{uuid4().hex}"
        now = _now()
        self.state.execute(
            """
            INSERT INTO relationship_facts (
                fact_id, relationship_id, content, source, memory_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (fact_id, relationship_id, content.strip(), source, memory_id, now, now),
        )
        return RelationshipFact(
            fact_id=fact_id,
            relationship_id=relationship_id,
            content=content.strip(),
            source=source,
            memory_id=memory_id,
            created_at=now,
            updated_at=now,
        )

    def remove_fact(self, fact_id: str) -> bool:
        row = self.state.fetch_one(
            "SELECT fact_id FROM relationship_facts WHERE fact_id = ?",
            (fact_id,),
        )
        if row is None:
            return False
        self.state.execute(
            "DELETE FROM relationship_facts WHERE fact_id = ?",
            (fact_id,),
        )
        return True

    def list_facts(
        self,
        relationship_id: str = PRIMARY_RELATIONSHIP_ID,
    ) -> list[RelationshipFact]:
        rows = self.state.fetch_all(
            """
            SELECT fact_id, relationship_id, content, source, memory_id,
                   created_at, updated_at
            FROM relationship_facts
            WHERE relationship_id = ?
            ORDER BY created_at ASC, fact_id ASC
            """,
            (relationship_id,),
        )
        return [
            RelationshipFact(
                fact_id=row[0],
                relationship_id=row[1],
                content=row[2],
                source=row[3],
                memory_id=row[4],
                created_at=row[5],
                updated_at=row[6],
            )
            for row in rows
        ]

    def add_milestone(
        self,
        milestone_type: str,
        description: str,
        *,
        relationship_id: str = PRIMARY_RELATIONSHIP_ID,
        conversation_id: str | None = None,
        source: str = "system",
        milestone_id: str | None = None,
    ) -> RelationshipMilestone:
        if self.get_relationship(relationship_id) is None:
            raise PersonalityError(f"Unknown relationship: {relationship_id}")
        if milestone_type not in MILESTONE_TYPES:
            raise PersonalityError(f"Invalid milestone_type: {milestone_type}")
        if not isinstance(description, str) or not description.strip():
            raise PersonalityError("Milestone description must be non-empty")
        if source not in PROVENANCE_SOURCES:
            raise PersonalityError(f"Invalid provenance source: {source}")
        if milestone_id is None:
            milestone_id = f"milestone-{uuid4().hex}"
        now = _now()
        self.state.execute(
            """
            INSERT INTO relationship_milestones (
                milestone_id, relationship_id, milestone_type, description,
                conversation_id, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                milestone_id,
                relationship_id,
                milestone_type,
                description.strip(),
                conversation_id,
                source,
                now,
            ),
        )
        return RelationshipMilestone(
            milestone_id=milestone_id,
            relationship_id=relationship_id,
            milestone_type=milestone_type,
            description=description.strip(),
            conversation_id=conversation_id,
            source=source,
            created_at=now,
        )

    def list_milestones(
        self,
        relationship_id: str = PRIMARY_RELATIONSHIP_ID,
    ) -> list[RelationshipMilestone]:
        rows = self.state.fetch_all(
            """
            SELECT milestone_id, relationship_id, milestone_type, description,
                   conversation_id, source, created_at
            FROM relationship_milestones
            WHERE relationship_id = ?
            ORDER BY created_at ASC, milestone_id ASC
            """,
            (relationship_id,),
        )
        return [
            RelationshipMilestone(
                milestone_id=row[0],
                relationship_id=row[1],
                milestone_type=row[2],
                description=row[3],
                conversation_id=row[4],
                source=row[5],
                created_at=row[6],
            )
            for row in rows
        ]


class PresenceStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def get_presence(self, conversation_id: str) -> PresenceState | None:
        row = self.state.fetch_one(
            """
            SELECT presence_id, conversation_id, interaction_mode, tone, focus,
                   active_preference_source, created_at, updated_at
            FROM presence_states WHERE conversation_id = ?
            """,
            (conversation_id,),
        )
        if row is None:
            return None
        return PresenceState(
            presence_id=row[0],
            conversation_id=row[1],
            interaction_mode=row[2],
            tone=row[3],
            focus=row[4],
            active_preference_source=row[5],
            created_at=row[6],
            updated_at=row[7],
        )

    def set_presence(
        self,
        conversation_id: str,
        *,
        interaction_mode: str = "normal",
        tone: str = "neutral",
        focus: str | None = None,
        active_preference_source: str = "explicit",
        presence_id: str | None = None,
    ) -> PresenceState:
        if not conversation_id:
            raise PersonalityError("conversation_id is required")
        if interaction_mode not in INTERACTION_MODES:
            raise PersonalityError(f"Invalid interaction_mode: {interaction_mode}")
        if tone not in TONES:
            raise PersonalityError(f"Invalid tone: {tone}")
        if active_preference_source not in PROVENANCE_SOURCES:
            raise PersonalityError(
                f"Invalid provenance source: {active_preference_source}"
            )
        current = self.get_presence(conversation_id)
        now = _now()
        if presence_id is None:
            presence_id = current.presence_id if current else f"presence-{uuid4().hex}"
        created_at = current.created_at if current else now
        self.state.execute(
            """
            INSERT INTO presence_states (
                presence_id, conversation_id, interaction_mode, tone, focus,
                active_preference_source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(conversation_id) DO UPDATE SET
                interaction_mode=excluded.interaction_mode,
                tone=excluded.tone,
                focus=excluded.focus,
                active_preference_source=excluded.active_preference_source,
                updated_at=excluded.updated_at
            """,
            (
                presence_id,
                conversation_id,
                interaction_mode,
                tone,
                focus,
                active_preference_source,
                created_at,
                now,
            ),
        )
        presence = self.get_presence(conversation_id)
        assert presence is not None
        return presence

    def clear_presence(self, conversation_id: str) -> bool:
        row = self.state.fetch_one(
            "SELECT presence_id FROM presence_states WHERE conversation_id = ?",
            (conversation_id,),
        )
        if row is None:
            return False
        self.state.execute(
            "DELETE FROM presence_states WHERE conversation_id = ?",
            (conversation_id,),
        )
        return True


class PersonalityService:
    """Explicit personality, preferences, presence, and relationship orchestration."""

    def __init__(self, state: SandyState) -> None:
        self.state = state
        self.personality_store = PersonalityStore(state)
        self.preference_store = PreferenceStore(state)
        self.relationship_store = RelationshipStore(state)
        self.presence_store = PresenceStore(state)

    def initialize(self) -> None:
        self.personality_store.initialize()
        # Ensure defaults exist.
        if self.personality_store.get_profile() is None:
            self.personality_store.upsert_profile(**DEFAULT_PERSONALITY)
        if self.preference_store.get_preferences() is None:
            self.preference_store.upsert_preferences(
                **DEFAULT_PREFERENCES, source="system"
            )
        if self.relationship_store.get_relationship() is None:
            self.relationship_store.upsert_relationship(
                relationship_type="user",
                familiarity="new",
                source="system",
            )

    def get_personality(self) -> PersonalityProfile:
        profile = self.personality_store.get_profile()
        if profile is None:
            return self.personality_store.upsert_profile(**DEFAULT_PERSONALITY)
        return profile

    def update_personality(self, **kwargs: Any) -> PersonalityProfile:
        # Bump version lightly when updated explicitly unless provided.
        current = self.get_personality()
        if "version" not in kwargs:
            parts = current.version.split(".")
            try:
                parts[-1] = str(int(parts[-1]) + 1)
                kwargs["version"] = ".".join(parts)
            except ValueError:
                kwargs["version"] = current.version
        return self.personality_store.upsert_profile(**kwargs)

    def reset_personality(self) -> PersonalityProfile:
        return self.personality_store.upsert_profile(**DEFAULT_PERSONALITY)

    def explain_personality(self) -> dict[str, Any]:
        profile = self.get_personality()
        return {
            "personality_profile": profile.to_dict(),
            "version": profile.version,
            "dimensions": {
                "communication_style": profile.communication_style,
                "verbosity": profile.verbosity,
                "formality": profile.formality,
                "warmth": profile.warmth,
                "directness": profile.directness,
                "humor": profile.humor,
                "explanation_depth": profile.explanation_depth,
                "initiative": profile.initiative,
            },
            "note": "Personality affects presentation, not factual reasoning or planning math.",
        }

    def get_interaction_preferences(self) -> InteractionPreferences:
        prefs = self.preference_store.get_preferences()
        if prefs is None:
            return self.preference_store.upsert_preferences(
                **DEFAULT_PREFERENCES, source="system"
            )
        return prefs

    def set_interaction_preference(self, **kwargs: Any) -> InteractionPreferences:
        kwargs.setdefault("source", "explicit")
        # Normalize natural-language presentation terms at the persistence
        # boundary; callers and proposal objects may retain the user's wording.
        if kwargs.get("verbosity") in {"concise", "brief", "short"}:
            kwargs["verbosity"] = "low"
        elif kwargs.get("verbosity") in {"detailed", "long"}:
            kwargs["verbosity"] = "high"
        elif kwargs.get("verbosity") == "normal":
            kwargs["verbosity"] = "medium"
        return self.preference_store.upsert_preferences(**kwargs)

    def clear_interaction_preference(self, field_name: str) -> InteractionPreferences:
        if field_name not in DEFAULT_PREFERENCES:
            raise PersonalityError(f"Unknown preference field: {field_name}")
        return self.preference_store.upsert_preferences(
            **{field_name: DEFAULT_PREFERENCES[field_name]},
            source="explicit",
        )

    def reset_interaction_preferences(self) -> InteractionPreferences:
        return self.preference_store.upsert_preferences(
            **DEFAULT_PREFERENCES, source="system"
        )

    def explain_preferences(self) -> dict[str, Any]:
        prefs = self.get_interaction_preferences()
        return {
            "interaction_preferences": prefs.to_dict(),
            "source": prefs.source,
            "updated_at": prefs.updated_at,
            "note": "Preferences are explicit user-controlled settings, separate from personality.",
        }

    def get_relationship(self) -> RelationshipProfile:
        relationship = self.relationship_store.get_relationship()
        if relationship is None:
            return self.relationship_store.upsert_relationship()
        return relationship

    def update_relationship(self, **kwargs: Any) -> RelationshipProfile:
        kwargs.setdefault("source", "explicit")
        return self.relationship_store.upsert_relationship(**kwargs)

    def add_relationship_fact(self, *args: Any, **kwargs: Any) -> RelationshipFact:
        return self.relationship_store.add_fact(*args, **kwargs)

    def remove_relationship_fact(self, fact_id: str) -> bool:
        return self.relationship_store.remove_fact(fact_id)

    def add_relationship_milestone(
        self, *args: Any, **kwargs: Any
    ) -> RelationshipMilestone:
        return self.relationship_store.add_milestone(*args, **kwargs)

    def list_relationship_milestones(self) -> list[RelationshipMilestone]:
        return self.relationship_store.list_milestones()

    def explain_relationship(self) -> dict[str, Any]:
        relationship = self.get_relationship()
        return {
            "relationship_profile": relationship.to_dict(),
            "facts": [item.to_dict() for item in self.relationship_store.list_facts()],
            "milestones": [
                item.to_dict() for item in self.relationship_store.list_milestones()
            ],
            "note": "Only explicitly recorded relationship metadata is returned.",
        }

    def get_presence(self, conversation_id: str) -> PresenceState | None:
        return self.presence_store.get_presence(conversation_id)

    def set_presence(self, conversation_id: str, **kwargs: Any) -> PresenceState:
        return self.presence_store.set_presence(conversation_id, **kwargs)

    def clear_presence(self, conversation_id: str) -> bool:
        return self.presence_store.clear_presence(conversation_id)

    def explain_presence(self, conversation_id: str) -> dict[str, Any]:
        return {
            "personality": self.get_personality().to_dict(),
            "preferences": self.get_interaction_preferences().to_dict(),
            "presence": (
                self.get_presence(conversation_id).to_dict()
                if self.get_presence(conversation_id)
                else None
            ),
            "relationship": self.get_relationship().to_dict(),
            "note": "Presence is temporary/conversation-scoped; personality and preferences persist.",
        }

    def build_interaction_context(
        self,
        conversation_id: str | None = None,
    ) -> InteractionContext:
        presence = (
            self.get_presence(conversation_id) if conversation_id is not None else None
        )
        return InteractionContext(
            personality=self.get_personality().to_dict(),
            preferences=self.get_interaction_preferences().to_dict(),
            presence=presence.to_dict() if presence else None,
            relationship=self.get_relationship().to_dict(),
        )
