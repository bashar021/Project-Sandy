"""Stage 3/4 Context Assembler — deterministic, bounded, read-only assembly."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.context.context import (
    ContextSnapshot,
    CurrentInteraction,
)
from src.sandy.cognition.context.grounding import (
    KnowledgeGroundingService,
    MemoryGroundingService,
    grounding_request_from_intelligence,
)
from src.sandy.cognition.orchestration.requests import IntelligenceRequest

if TYPE_CHECKING:
    from src.sandy.cognition.context.context import ContextService
    from src.sandy.cognition.context.conversation_intelligence import (
        ConversationIntelligenceService,
    )
    from src.sandy.cognition.knowledge.knowledge import KnowledgeStore


class ContextAssemblyError(ValueError):
    """Required context could not be assembled for an intelligence request."""


@dataclass(frozen=True)
class ContextAssemblyLimits:
    """Deterministic budget caps for assembled context collections."""

    max_recent_conversation: int = 20
    max_goals: int = 5
    max_plans: int = 5
    max_preferences: int = 10
    max_relationships: int = 20
    max_memories: int = 5
    max_knowledge_items: int = 5
    max_world_entities_per_list: int = 10


_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1}


def _stable_id(item: Any) -> str | None:
    for attr in (
        "message_id",
        "memory_id",
        "knowledge_id",
        "goal_id",
        "plan_id",
        "entity_id",
        "relationship_id",
        "value_id",
        "decision_id",
        "prediction_id",
        "action_id",
    ):
        value = getattr(item, attr, None)
        if isinstance(value, str) and value.strip():
            return f"{attr}:{value.strip()}"
    return None


def _dedupe(items: list[Any]) -> list[Any]:
    seen: set[str] = set()
    out: list[Any] = []
    for item in items:
        key = _stable_id(item)
        if key is None:
            out.append(item)
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _limit(items: list[Any], n: int) -> list[Any]:
    if n <= 0:
        return []
    return list(items[:n])


class ContextAssembler:
    """
    Assembles a bounded ContextSnapshot for one IntelligenceRequest.

    ContextService remains the authority for contextual state.
    Stage 4 Memory/Knowledge grounding services select existing durable
    information when injected. This component must not persist, mutate domain
    state, call the model, or execute Agency.
    """

    def __init__(
        self,
        context_service: ContextService,
        *,
        knowledge_store: KnowledgeStore | None = None,
        memory_grounding: MemoryGroundingService | None = None,
        knowledge_grounding: KnowledgeGroundingService | None = None,
        knowledge_graph: Any | None = None,
        conversation_intelligence: ConversationIntelligenceService | None = None,
        limits: ContextAssemblyLimits | None = None,
    ) -> None:
        if context_service is None:
            raise TypeError("context_service is required")
        self._context = context_service
        self._knowledge = knowledge_store
        self._memory_grounding = memory_grounding
        self._knowledge_grounding = knowledge_grounding
        self._knowledge_graph = knowledge_graph
        self._conversation_intelligence = conversation_intelligence
        self.limits = limits or ContextAssemblyLimits()

    @property
    def context_service(self) -> ContextService:
        return self._context

    @property
    def memory_grounding(self) -> MemoryGroundingService | None:
        return self._memory_grounding

    @property
    def knowledge_grounding(self) -> KnowledgeGroundingService | None:
        return self._knowledge_grounding

    @property
    def has_grounding(self) -> bool:
        return (
            self._memory_grounding is not None
            or self._knowledge_grounding is not None
        )

    def assemble(self, request: IntelligenceRequest) -> ContextSnapshot:
        """
        Build an immutable ContextSnapshot for the intelligence request.

        Required:
          - valid IntelligenceRequest
          - conversation-backed snapshot via ContextService

        Optional:
          - MemoryGrounding / KnowledgeGrounding (degrade to empty on failure)
          - legacy knowledge_store lexical selection when grounding absent
        """
        if not isinstance(request, IntelligenceRequest):
            raise ContextAssemblyError("request must be an IntelligenceRequest")
        if not request.request_id or not str(request.request_id).strip():
            raise ContextAssemblyError("request_id is required")
        if not request.conversation_id or not str(request.conversation_id).strip():
            raise ContextAssemblyError("conversation_id is required")
        if not request.input_text or not str(request.input_text).strip():
            raise ContextAssemblyError("input_text is required")

        use_grounding = self.has_grounding
        # When grounding services own memory selection, skip duplicate ContextService
        # memory retrieval; conversation/world slices remain required.
        memory_query = None if use_grounding else request.input_text
        try:
            base = self._context.build_context_snapshot(
                conversation_id=request.conversation_id,
                memory_query=memory_query,
            )
        except Exception:  # noqa: BLE001 — required failure
            raise ContextAssemblyError(
                "Failed to assemble required context: ContextServiceError"
            ) from None

        sources: list[str] = ["identity", "interaction", "conversation", "world"]
        if base.user_goals:
            sources.append("goal")
        if base.active_plans:
            sources.append("plan")
        if base.personality_profile is not None:
            sources.append("personality")
        if base.interaction_preferences is not None or base.relevant_preferences:
            sources.append("preference")
        if base.relationship_profile is not None or base.relationships:
            sources.append("relationship")

        limits = self.limits
        grounded_memories: list[Any] = []
        grounded_knowledge: list[Any] = []
        personal_knowledge: list[Any] = []

        if use_grounding:
            grounding_req = grounding_request_from_intelligence(request)
            if self._memory_grounding is not None:
                try:
                    grounded_memories = list(
                        self._memory_grounding.ground(
                            grounding_req,
                            limit=limits.max_memories,
                        )
                    )
                except Exception:  # noqa: BLE001 — optional degradation
                    grounded_memories = []
            if self._knowledge_grounding is not None:
                try:
                    grounded_knowledge = list(
                        self._knowledge_grounding.ground(
                            grounding_req,
                            limit=limits.max_knowledge_items,
                        )
                    )
                except Exception:  # noqa: BLE001 — optional degradation
                    grounded_knowledge = []
        else:
            grounded_memories = list(base.relevant_memories)
            grounded_knowledge = self._select_knowledge(request.input_text)

        if grounded_memories:
            sources.append("memory")
        if grounded_knowledge:
            sources.append("knowledge")
        if self._knowledge_graph is not None:
            try:
                personal_knowledge = list(
                    self._knowledge_graph.ground(request.input_text, limit=5)
                )
            except Exception:  # noqa: BLE001 — optional degradation
                personal_knowledge = []
            if personal_knowledge:
                sources.append("personal_knowledge_graph")

        conversational_state = None
        if self._conversation_intelligence is not None:
            try:
                conversational_state = self._conversation_intelligence.get_state(
                    request.conversation_id
                )
            except Exception:  # noqa: BLE001 — optional
                conversational_state = None
            if conversational_state is not None:
                sources.append("conversation_intelligence")

        interaction = CurrentInteraction(
            input_text=request.input_text,
            request_id=str(request.request_id),
            conversation_id=request.conversation_id,
        )

        recent = _limit(
            _dedupe(list(base.recent_conversation)),
            limits.max_recent_conversation,
        )
        user_goals = _limit(_dedupe(list(base.user_goals)), limits.max_goals)
        plans = _limit(_dedupe(list(base.active_plans)), limits.max_plans)
        prefs = _limit(
            _dedupe(list(base.relevant_preferences)),
            limits.max_preferences,
        )
        rels = _limit(
            _dedupe(list(base.relationships)),
            limits.max_relationships,
        )
        memories = _limit(_dedupe(list(grounded_memories)), limits.max_memories)
        knowledge_items = _limit(
            _dedupe(list(grounded_knowledge)),
            limits.max_knowledge_items,
        )
        personal_items = _limit(_dedupe(personal_knowledge), 5)
        world_cap = limits.max_world_entities_per_list

        return replace(
            base,
            request_id=str(request.request_id),
            current_interaction=interaction,
            recent_conversation=recent,
            user_goals=user_goals,
            active_plans=plans,
            relevant_preferences=prefs,
            relationships=rels,
            relevant_memories=memories,
            relevant_knowledge=knowledge_items,
            relevant_personal_knowledge=personal_items,
            active_projects=_limit(
                _dedupe(list(base.active_projects)), world_cap
            ),
            active_tasks=_limit(_dedupe(list(base.active_tasks)), world_cap),
            active_goals=_limit(_dedupe(list(base.active_goals)), world_cap),
            relevant_people=_limit(
                _dedupe(list(base.relevant_people)), world_cap
            ),
            recent_events=_limit(_dedupe(list(base.recent_events)), world_cap),
            relevant_places=_limit(
                _dedupe(list(base.relevant_places)), world_cap
            ),
            relevant_organizations=_limit(
                _dedupe(list(base.relevant_organizations)), world_cap
            ),
            assembly_sources=tuple(sources),
            memory_query=request.input_text,
            conversational_state=conversational_state,
        )

    def _select_knowledge(self, query: str) -> list[Any]:
        """Legacy Stage 3 optional lexical knowledge selection (not RAG)."""
        if self._knowledge is None:
            return []
        try:
            items = list(self._knowledge.recall_all())
        except Exception:  # noqa: BLE001 — optional degradation
            return []
        query_tokens = _tokens(query)
        if not query_tokens:
            return sorted(
                items,
                key=lambda k: getattr(k, "knowledge_id", ""),
            )
        scored: list[tuple[int, str, Any]] = []
        for item in items:
            blob = " ".join(
                [
                    str(getattr(item, "subject", "") or ""),
                    str(getattr(item, "content", "") or ""),
                    str(getattr(item, "knowledge_type", "") or ""),
                ]
            )
            overlap = len(query_tokens & _tokens(blob))
            if overlap <= 0:
                continue
            kid = str(getattr(item, "knowledge_id", "") or "")
            scored.append((-overlap, kid, item))
        scored.sort()
        return [item for _, _, item in scored]
