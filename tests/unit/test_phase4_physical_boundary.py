from datetime import datetime, timezone

import pytest

from src.sandy.cognition.context.physical import (
    PhysicalError,
    PhysicalFreshness,
    PhysicalObservation,
    PhysicalObservationService,
    PhysicalState,
    PhysicalType,
)


def test_physical_observation_supports_bounded_types_and_freshness(kernel):
    kernel.context_observations.register_source(
        source_id="camera-provider", source_kind="physical", scope=kernel.identity.identity_id
    )
    observation = PhysicalObservation(
        "physical-1", PhysicalType.OBJECT, {"label": "package"},
        "2026-10-07T10:00:00+00:00", "camera-1", "camera-provider", "device-1",
        0.9, {"capture": "image-1"},
    )
    service = PhysicalObservationService(kernel.context_domains, freshness_seconds=600)
    service.accept(observation, scope=kernel.identity.identity_id,
                   now=datetime(2026, 10, 7, 10, 5, tzinfo=timezone.utc))
    model = kernel.context_observations.current_situation(kernel.identity.identity_id)
    claim = next(claim for claim in model.claims if claim.predicate == "object")
    assert claim.value["freshness"] == PhysicalFreshness.FRESH.value
    assert claim.value["execution_authority"] is False


def test_physical_unknown_cannot_contain_invented_value():
    with pytest.raises(PhysicalError):
        PhysicalObservation(
            "physical-2", PhysicalType.VEHICLE, "parked", "2026-10-07T10:00:00+00:00",
            "sensor", "provider", "device", None, {}, PhysicalState.UNKNOWN,
        )


def test_physical_observation_is_not_a_control_request():
    observation = PhysicalObservation(
        "physical-3", PhysicalType.PHYSICAL_DEVICE, {"state": "on"},
        "2026-10-07T10:00:00+00:00", "sensor", "provider", "device", 0.8, {},
    )
    assert observation.observation_type == PhysicalType.PHYSICAL_DEVICE
    assert "action" not in observation.provenance
