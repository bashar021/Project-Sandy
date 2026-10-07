from src.sandy.cognition.context.digital import DigitalContextAdapter, DigitalFreshness, DigitalLifecycle, DigitalState, MacOSDigitalProvider


def test_digital_provider_returns_real_device_boundary(kernel):
    provider = MacOSDigitalProvider()
    observation = provider.active_device()
    assert observation.subject == "device:current"
    assert observation.state == DigitalState.AVAILABLE
    assert observation.provenance["provider"] == "macos-digital"
    assert observation.source_device
    assert observation.freshness == DigitalFreshness.FRESH


def test_digital_provider_does_not_guess_account_identity(kernel):
    observation = MacOSDigitalProvider().account("personal")
    assert observation.state == DigitalState.UNKNOWN
    assert observation.value == {}


def test_digital_observation_projects_through_context_state(kernel):
    kernel.context_observations.register_source(
        source_id="macos-digital", source_kind="digital", scope=kernel.identity.identity_id
    )
    observation = MacOSDigitalProvider().active_device()
    DigitalContextAdapter(kernel.context_domains).observe(observation, scope=kernel.identity.identity_id)
    model = kernel.context_observations.current_situation(kernel.identity.identity_id)
    assert any(claim.predicate == "active_device" for claim in model.claims)


def test_digital_activity_remains_evidence_not_semantic_inference():
    observation = MacOSDigitalProvider().active_activity()
    assert observation.predicate == "active_digital_activity"
    assert "user_is_working" not in observation.value
    assert observation.lifecycle in {DigitalLifecycle.AVAILABLE, DigitalLifecycle.UNKNOWN, DigitalLifecycle.PERMISSION_DENIED, DigitalLifecycle.UNAVAILABLE}
