from __future__ import annotations

from src.sandy.cognition.context import ContextService
from src.sandy.self.goals import GoalsService
from src.sandy.self.personality import PersonalityService
from src.sandy.cognition.planning import PlanningService


def test_context_includes_personality_slice(
    context_service: ContextService,
    personality_service: PersonalityService,
    conversation_service,
):
    conversation = conversation_service.create_conversation(conversation_id="ctx-pers")
    personality_service.set_interaction_preference(verbosity="low", source="explicit")
    personality_service.update_relationship(
        relationship_type="collaborator",
        familiarity="established",
    )
    personality_service.set_presence(
        conversation.conversation_id,
        interaction_mode="technical",
        tone="direct",
    )
    snapshot = context_service.build_context_snapshot(
        conversation_id=conversation.conversation_id
    )
    assert snapshot.personality_profile is not None
    assert snapshot.interaction_preferences is not None
    assert snapshot.relationship_profile is not None
    assert snapshot.presence_state is not None
    assert snapshot.interaction_preferences.verbosity == "low"
    assert snapshot.presence_state.interaction_mode == "technical"
    payload = snapshot.to_dict()
    assert payload["personality_profile"]["warmth"] == "warm"
    assert payload["presence_state"]["tone"] == "direct"


def test_context_presence_absent_without_conversation(
    context_service: ContextService,
):
    snapshot = context_service.build_context_snapshot()
    assert snapshot.personality_profile is not None
    assert snapshot.interaction_preferences is not None
    assert snapshot.relationship_profile is not None
    assert snapshot.presence_state is None


def test_planning_isolation_from_personality(
    personality_service: PersonalityService,
    planning_service: PlanningService,
    goals_service: GoalsService,
):
    goal = goals_service.create_goal(
        "Plan Isolation",
        goal_id="goal-pers-iso",
        priority=80,
    )
    plan = planning_service.create_plan_from_goal(goal.goal_id, plan_id="plan-pers-iso")
    planning_service.plans.update_plan(plan.plan_id, status="active")
    step_a = planning_service.plans.add_step(plan.plan_id, "A", step_id="step-a")
    step_b = planning_service.plans.add_step(plan.plan_id, "B", step_id="step-b")
    planning_service.plans.add_dependency(step_b.step_id, step_a.step_id)

    decision = planning_service.decisions.create_decision(
        "Choose?",
        decision_id="decision-pers",
    )
    option_a = planning_service.decisions.add_option(
        decision.decision_id, "A", option_id="opt-a"
    )
    option_b = planning_service.decisions.add_option(
        decision.decision_id, "B", option_id="opt-b"
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_a.option_id, "quality", 1.0, 0.8
    )
    planning_service.decisions.add_factor(
        decision.decision_id, option_b.option_id, "quality", 1.0, 0.2
    )

    prediction = planning_service.predictions.create_prediction(
        "Plan success",
        "Plan likely succeeds if steps complete",
        "Plan completes",
        related_plan_id=plan.plan_id,
        prediction_id="pred-pers",
        confidence=0.7,
    )

    ready_before = planning_service.plans.ready_steps(plan.plan_id)
    progress_before = planning_service.plans.progress(plan.plan_id)
    scores_before = planning_service.evaluate_decision(decision.decision_id)
    conf_before = prediction.confidence

    personality_service.update_personality(
        warmth="warm",
        humor="moderate",
        initiative="proactive",
    )
    personality_service.set_interaction_preference(verbosity="high")

    ready_after = planning_service.plans.ready_steps(plan.plan_id)
    progress_after = planning_service.plans.progress(plan.plan_id)
    scores_after = planning_service.evaluate_decision(decision.decision_id)
    prediction_after = planning_service.predictions.get_prediction(
        prediction.prediction_id
    )

    assert [item.step_id for item in ready_before] == [
        item.step_id for item in ready_after
    ]
    assert progress_before == progress_after
    assert scores_before == scores_after
    assert prediction_after is not None
    assert prediction_after.confidence == conf_before


def test_relationship_does_not_alter_goals(
    personality_service: PersonalityService,
    goals_service: GoalsService,
):
    personality_service.add_relationship_fact(
        "User talked about finishing Project A several times."
    )
    personality_service.update_relationship(familiarity="established")
    assert goals_service.goals.list_goals() == []
    assert goals_service.values.list_values() == []
    assert goals_service.motivations.list_motivations() == []
