from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.cognition.context import ConversationService
from src.sandy.self.goals import GoalsService
from src.sandy.cognition.context import WorldStore


def test_context_includes_structured_goals_values_motivations(
    context_service: ContextService,
    goals_service: GoalsService,
    world_store: WorldStore,
):
    project = world_store.create_entity(
        "project", "Project Sandy", entity_id="entity-sandy"
    )
    context_service.set_situation(
        active_project_id=project.entity_id,
        current_focus="Goals layer",
    )
    relevant = goals_service.create_goal(
        "Complete Goals Layer",
        goal_id="goal-relevant",
        priority=88,
        related_entity_ids=[project.entity_id],
        temporal_class="current",
    )
    unrelated = goals_service.create_goal(
        "Unrelated Hobby",
        goal_id="goal-unrelated",
        priority=10,
        temporal_class="historical",
    )
    value = goals_service.create_value(
        "reliability", importance=80, value_id="value-rel"
    )
    motivation = goals_service.create_motivation(
        "Explicitly stated to finish Phase 1 foundations",
        motivation_id="motivation-rel",
    )
    goals_service.attach_value(relevant.goal_id, value.value_id)
    goals_service.attach_motivation(relevant.goal_id, motivation.motivation_id)

    snapshot = context_service.build_context_snapshot()
    goal_ids = {goal.goal_id for goal in snapshot.user_goals}
    assert "goal-relevant" in goal_ids
    assert "goal-unrelated" not in goal_ids
    assert any(item.value_id == "value-rel" for item in snapshot.important_values)
    assert any(
        item.motivation_id == "motivation-rel"
        for item in snapshot.relevant_motivations
    )
    # Existing world-model fields remain intact.
    assert snapshot.active_projects
    assert snapshot.current_situation.active_project is not None
    payload = snapshot.to_dict()
    assert "user_goals" in payload
    assert "important_values" in payload
    assert "relevant_motivations" in payload


def test_conversation_does_not_auto_create_goals(
    context_service: ContextService,
    conversation_service: ConversationService,
    goals_service: GoalsService,
):
    conversation = conversation_service.create_conversation(conversation_id="no-auto")
    conversation_service.send_message(
        conversation.conversation_id,
        "I want to finish Project A.",
    )
    snapshot = context_service.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    assert goals_service.list_active_goals() == []
    assert snapshot.user_goals == []
