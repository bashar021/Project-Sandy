from src.sandy.cognition.context.fusion import FusionService


def add_source(kernel, source_id):
    kernel.context_observations.register_source(
        source_id=source_id, source_kind="test-evidence", scope=kernel.identity.identity_id
    )


def add_observation(kernel, source_id, observation_id, value, observed_at="2026-10-07T10:00:00+00:00", confidence=0.6):
    return kernel.context_observations.record_observation(
        source_id=source_id, subject="meeting:orion", predicate="state", value=value,
        observed_at=observed_at, received_at=observed_at, scope=kernel.identity.identity_id,
        confidence=confidence, observation_id=observation_id,
    )


def test_fusion_requires_evidence_and_preserves_support_ids(kernel):
    scope = kernel.identity.identity_id
    add_source(kernel, "calendar")
    add_source(kernel, "application")
    calendar = add_observation(kernel, "calendar", "calendar-1", "active")
    application = add_observation(kernel, "application", "application-1", "active")
    result = FusionService().fuse([calendar, application], scope=scope, now="2026-10-07T10:01:00+00:00")
    claim = result.claims[0]
    assert claim.status == "current"
    assert claim.confidence == 0.7
    assert set(claim.supporting_observation_ids) == {"calendar-1", "application-1"}
    assert FusionService().fuse([], scope=scope, now="2026-10-07T10:01:00+00:00").claims == ()


def test_fusion_exposes_conflicts_and_excludes_stale_evidence(kernel):
    scope = kernel.identity.identity_id
    add_source(kernel, "calendar")
    add_source(kernel, "screen")
    current = add_observation(kernel, "calendar", "calendar-2", "orion", confidence=0.8)
    conflict = add_observation(kernel, "screen", "screen-2", "atlas", confidence=0.8)
    result = FusionService(freshness_seconds=900).fuse(
        [current, conflict], scope=scope, now="2026-10-07T10:01:00+00:00"
    )
    claim = result.claims[0]
    assert claim.status == "conflicted"
    assert set(claim.conflict_observation_ids) == {"calendar-2"}
    stale = add_observation(kernel, "screen", "screen-old", "stale", "2026-10-07T05:00:00+00:00")
    fresh_result = FusionService().fuse([stale], scope=scope, now="2026-10-07T10:00:00+00:00")
    assert all(item.observation_id != "screen-old" for item in fresh_result.claims[0].supporting_observation_ids) if fresh_result.claims else True


def test_fusion_scope_prevents_conversation_leakage(kernel):
    kernel.context_observations.register_source(source_id="calendar", source_kind="calendar", scope="conversation-a")
    observation = kernel.context_observations.record_observation(
        source_id="calendar", subject="meeting:a", predicate="state", value="active",
        observed_at="2026-10-07T10:00:00+00:00", received_at="2026-10-07T10:00:00+00:00",
        scope="conversation-a", confidence=0.9, observation_id="private-a",
    )
    result = FusionService().fuse([observation], scope="conversation-b", now="2026-10-07T10:01:00+00:00")
    assert result.claims == ()
