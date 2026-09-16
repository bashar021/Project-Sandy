from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.reasoning import ReasoningEngine, ReasoningRequest
from src.sandy.cognition.context import WorldStore


def test_prioritization_is_deterministic_and_constraint_aware(
    context_service: ContextService,
    world_store: WorldStore,
    reasoning_engine: ReasoningEngine,
):
    world_store.create_entity("goal", "Finish docs", entity_id="entity-goal")
    context_service.set_situation(
        active_goal_id="entity-goal",
        current_focus="documentation",
    )
    snapshot = context_service.build_context_snapshot()

    first = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Prioritize next action",
            context=snapshot,
            constraints={
                "options": [
                    "Write documentation now",
                    "Ignore documentation",
                    "Take a random detour",
                ],
                "avoid": "Ignore documentation",
            },
            reasoning_id="reasoning-prio-1",
        )
    )
    second = reasoning_engine.reason(
        ReasoningRequest(
            mode="decide",
            question="Prioritize next action",
            context=snapshot,
            constraints={
                "options": [
                    "Write documentation now",
                    "Ignore documentation",
                    "Take a random detour",
                ],
                "avoid": "Ignore documentation",
            },
            reasoning_id="reasoning-prio-2",
        )
    )

    assert first.status == "completed"
    assert first.conclusion == second.conclusion
    assert "Write documentation now" in first.conclusion
    assert first.decision_factors
    # No autonomous planning artifacts.
    assert "schedule" not in first.conclusion.lower()
    assert "execute" not in first.conclusion.lower()
