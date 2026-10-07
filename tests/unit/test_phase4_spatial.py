from datetime import datetime, timezone

import pytest

from src.sandy.cognition.context.spatial import (
    LocationObservation,
    LocationProviderStatus,
    LocationState,
    SpatialContextAdapter,
    SpatialError,
)


def test_spatial_context_projects_fresh_and_stale_location(kernel):
    adapter = SpatialContextAdapter(kernel.context_domains, freshness_seconds=600)
    observation = LocationObservation(
        latitude=28.6139, longitude=77.2090, accuracy_meters=25,
        observed_at="2026-10-07T10:00:00+00:00", source="location-device",
        provenance={"provider": "device-location"},
    )
    fresh = adapter.evaluate(observation, provider_status=LocationProviderStatus.AVAILABLE,
        now=datetime(2026, 10, 7, 10, 5, tzinfo=timezone.utc))
    stale = adapter.evaluate(observation, provider_status=LocationProviderStatus.AVAILABLE,
        now=datetime(2026, 10, 7, 10, 20, tzinfo=timezone.utc))
    assert fresh.state == LocationState.FRESH
    assert stale.state == LocationState.STALE
    assert fresh.observation == observation


def test_spatial_context_fails_closed_for_permission_and_provider_states(kernel):
    adapter = SpatialContextAdapter(kernel.context_domains)
    observation = LocationObservation(0, 0, 100, "2026-10-07T10:00:00+00:00", "device", {})
    for status in (LocationProviderStatus.DENIED, LocationProviderStatus.REVOKED,
                   LocationProviderStatus.FAILED, LocationProviderStatus.UNAVAILABLE):
        result = adapter.evaluate(observation, provider_status=status)
        assert result.state == LocationState.UNKNOWN
        assert result.observation is None


def test_spatial_context_rejects_invalid_location(kernel):
    with pytest.raises(SpatialError):
        LocationObservation(91, 0, 10, "2026-10-07T10:00:00+00:00", "device", {})
