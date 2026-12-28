from datetime import datetime, timezone

import pytest

from src.sandy.cognition.context.observations import (
    ContextObservationError,
    ContextObservationService,
)


def test_observation_requires_registered_real_source(state):
    service = ContextObservationService(state)
    service.initialize()
    with pytest.raises(ContextObservationError, match="source is not registered"):
        service.record_observation(
            source_id="clock",
            subject="user",
            predicate="time.current",
            value="10:00",
            observed_at="2026-10-07T10:00:00+00:00",
            received_at="2026-10-07T10:00:01+00:00",
            scope="user:test",
            confidence=1.0,
        )


def test_observation_is_persistent_idempotent_and_source_scoped(state):
    service = ContextObservationService(state)
    service.initialize()
    service.register_source(
        source_id="clock",
        source_kind="system_clock",
        scope="user:test",
        trust_profile="authoritative-time",
    )
    kwargs = dict(
        source_id="clock",
        subject="user",
        predicate="time.current",
        value="10:00",
        observed_at="2026-10-07T10:00:00+00:00",
        received_at="2026-10-07T10:00:01+00:00",
        scope="user:test",
        confidence=1.0,
        observation_id="obs-clock-1",
    )
    first = service.record_observation(**kwargs)
    second = service.record_observation(**kwargs)
    assert first == second
    model = service.current_situation("user:test", now="2026-10-07T10:00:02+00:00")
    assert model.claims[0].value == "10:00"
    assert model.claims[0].supporting_observation_ids == ("obs-clock-1",)


def test_newer_observation_wins_and_conflict_remains_visible(state):
    service = ContextObservationService(state)
    service.initialize()
    service.register_source(source_id="calendar", source_kind="calendar", scope="user:test")
    service.register_source(source_id="screen", source_kind="screen", scope="user:test")
    service.record_observation(
        source_id="calendar", subject="user", predicate="active.project", value="Orion",
        observed_at="2026-10-07T10:00:00+00:00", received_at="2026-10-07T10:00:01+00:00",
        scope="user:test", confidence=0.8, observation_id="obs-orion",
    )
    service.record_observation(
        source_id="screen", subject="user", predicate="active.project", value="Atlas",
        observed_at="2026-10-07T10:02:00+00:00", received_at="2026-10-07T10:02:01+00:00",
        scope="user:test", confidence=0.9, observation_id="obs-atlas",
    )
    model = service.current_situation("user:test", now="2026-10-07T10:03:00+00:00")
    claim = model.claims[0]
    assert claim.value == "Atlas"
    assert claim.status == "conflicted"
    assert claim.conflict_observation_ids == ("obs-orion",)


def test_expired_observation_is_not_current(state):
    service = ContextObservationService(state)
    service.initialize()
    service.register_source(source_id="meeting", source_kind="calendar", scope="user:test")
    service.record_observation(
        source_id="meeting", subject="user", predicate="meeting.active", value=True,
        observed_at="2026-10-07T10:00:00+00:00", received_at="2026-10-07T10:00:01+00:00",
        expires_at="2026-10-07T10:30:00+00:00", scope="user:test", confidence=0.9,
    )
    model = service.current_situation("user:test", now="2026-10-07T10:31:00+00:00")
    assert model.claims == ()


def test_out_of_order_observation_does_not_replace_newer_state(state):
    service = ContextObservationService(state)
    service.initialize()
    service.register_source(source_id="location", source_kind="location", scope="user:test")
    service.record_observation(
        source_id="location", subject="user", predicate="location.current", value="Office",
        observed_at="2026-10-07T11:00:00+00:00", received_at="2026-10-07T11:00:01+00:00",
        scope="user:test", confidence=0.9,
    )
    service.record_observation(
        source_id="location", subject="user", predicate="location.current", value="Home",
        observed_at="2026-10-07T10:00:00+00:00", received_at="2026-10-07T11:01:00+00:00",
        scope="user:test", confidence=0.9,
    )
    model = service.current_situation("user:test", now="2026-10-07T11:02:00+00:00")
    assert model.claims[0].value == "Office"
