from src.sandy.cognition.context.domains import ContextDomain, DomainObservation


def test_domain_event_preserves_domain_in_provenance(kernel):
    scope = kernel.identity.identity_id
    kernel.context_domains.observations.register_source(
        source_id="calendar-live", source_kind="calendar", scope=scope
    )
    observation = kernel.context_domains.record(
        source_id="calendar-live",
        event=DomainObservation(
            domain=ContextDomain.TEMPORAL,
            subject="meeting:orion",
            predicate="scheduled_state",
            value="active",
            observed_at="2026-10-07T10:00:00+05:30",
            scope=scope,
            confidence=0.8,
            provenance={"provider": "calendar"},
        ),
    )
    assert observation.provenance == {
        "domain": "temporal",
        "provider": "calendar",
    }


def test_domain_event_uses_existing_source_and_scope_authority(kernel):
    scope = kernel.identity.identity_id
    kernel.context_domains.observations.register_source(
        source_id="screen-live", source_kind="screen", scope=scope
    )
    event = DomainObservation(
        domain=ContextDomain.INFORMATION,
        subject="screen:1",
        predicate="title",
        value="Project Orion",
        observed_at="2026-10-07T10:01:00+05:30",
        scope="other-user",
        confidence=0.7,
    )
    try:
        kernel.context_domains.record(source_id="screen-live", event=event)
    except ValueError as exc:
        assert "scope" in str(exc)
    else:
        raise AssertionError("cross-scope domain evidence was accepted")
