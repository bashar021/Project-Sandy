"""Stage 3 Context Assembler — deterministic, bounded, read-only assembly."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from src.sandy.cognition.context.context import (
    ContextSnapshot,
    CurrentInteraction,
)
from src.sandy.cognition.orchestration.requests import IntelligenceRequest

if TYPE_CHECKING:
    from src.sandy.cognition.context.context import ContextService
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
    This component only selects, bounds, orders, and labels provenance.
    It must not persist, mutate domain state, call the model, or execute Agency.
    """

    def __init__(
        self,
        context_service: ContextService,
        *,
        knowledge_store: KnowledgeStore | None = None,
        limits: ContextAssemblyLimits | None = None,
    ) -> None:
        if context_service is None:
            raise TypeError("context_service is required")
        self._context = context_service
        self._knowledge = knowledge_store
        self.limits = limits or ContextAssemblyLimits()

    @property
    def context_service(self) -> ContextService:
        return self._context

    def assemble(self, request: IntelligenceRequest) -> ContextSnapshot:
        """
        Build an immutable ContextSnapshot for the intelligence request.

        Required:
          - valid IntelligenceRequest
          - conversation-backed snapshot via ContextService

        Optional:
          - knowledge lexical selection (degrades to empty on failure)
        """
        if not isinstance(request, IntelligenceRequest):
            raise ContextAssemblyError("request must be an IntelligenceRequest")
        if not request.request_id or not str(request.request_id).strip():
            raise ContextAssemblyError("request_id is required")
        if not request.conversation_id or not str(request.conversation_id).strip():
            raise ContextAssemblyError("conversation_id is required")
        if not request.input_text or not str(request.input_text).strip():
            raise ContextAssemblyError("input_text is required")

        try:
            base = self._context.build_context_snapshot(
                conversation_id=request.conversation_id,
                memory_query=request.input_text,
            )
        except Exception as exc:  # noqa: BLE001 — required failure
            raise ContextAssemblyError(
                f"Failed to assemble required context: {type(exc).__name__}"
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
        if base.relevant_memories:
            sources.append("memory")

        knowledge_items = self._select_knowledge(request.input_text)
        if knowledge_items:
            sources.append("knowledge")

        limits = self.limits
        interaction = CurrentInteraction(
            input_text=request.input_text,
            request_id=str(request.request_id),
            conversation_id=request.conversation_id,
        )

        # Bound + dedupe collections deterministically (preserve existing order).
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
        memories = _limit(
            _dedupe(list(base.relevant_memories)),
            limits.max_memories,
        )
        knowledge_items = _limit(_dedupe(knowledge_items), limits.max_knowledge_items)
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
        )

    def _select_knowledge(self, query: str) -> list[Any]:
        """Optional bounded lexical knowledge selection (not RAG/embeddings)."""
        if self._knowledge is None:
            return []
        try:
            items = list(self._knowledge.recall_all())
        except Exception:  # noqa: BLE001 — optional degradation
            return []
        query_tokens = _tokens(query)
        if not query_tokens:
            # Deterministic fallback: stable id order, still bounded later.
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
