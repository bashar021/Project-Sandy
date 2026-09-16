from __future__ import annotations

from src.sandy.cognition.context import ContextService


def test_no_hallucination_when_world_is_empty(context_service: ContextService):
    snapshot = context_service.build_context_snapshot()
    situation = snapshot.current_situation

    assert snapshot.active_projects == []
    assert snapshot.active_tasks == []
    assert snapshot.active_goals == []
    assert snapshot.recent_events == []
    assert snapshot.relevant_places == []
    assert snapshot.relevant_organizations == []

    assert situation.active_project is None
    assert situation.active_task is None
    assert situation.active_goal is None
    assert situation.recent_activity is None
    assert situation.upcoming_event is None
    assert situation.current_location is None

    payload = snapshot.to_dict()
    assert payload["active_projects"] == []
    assert payload["current_situation"]["active_project"] is None
