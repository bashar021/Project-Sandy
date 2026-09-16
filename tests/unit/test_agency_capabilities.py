from __future__ import annotations

import pytest

from src.sandy.agency.actions import AgencyError, AgencyService, TEST_ECHO_CAPABILITY_ID


def test_capability_create_get_list(agency_service: AgencyService):
    cap = agency_service.capabilities.create_capability(
        "info.summarize",
        "Summarize",
        category="information",
        risk_level="low",
        enabled=True,
        requires_approval=False,
    )
    assert cap.capability_id == "info.summarize"
    assert agency_service.capabilities.get_capability("info.summarize") is not None
    ids = {item.capability_id for item in agency_service.capabilities.list_capabilities()}
    assert "info.summarize" in ids
    assert TEST_ECHO_CAPABILITY_ID in ids


def test_capability_duplicate_and_risk_validation(agency_service: AgencyService):
    with pytest.raises(AgencyError, match="already exists"):
        agency_service.capabilities.create_capability(
            TEST_ECHO_CAPABILITY_ID, "Echo again"
        )
    with pytest.raises(AgencyError, match="Invalid risk_level"):
        agency_service.capabilities.create_capability(
            "bad.risk", "Bad", risk_level="extreme"
        )


def test_capability_enable_disable_and_approval(agency_service: AgencyService):
    agency_service.capabilities.create_capability(
        "sys.ping",
        "Ping",
        category="system",
        risk_level="medium",
        enabled=True,
        requires_approval=True,
    )
    disabled = agency_service.capabilities.set_enabled("sys.ping", False)
    assert disabled.enabled is False
    updated = agency_service.capabilities.set_requires_approval("sys.ping", False)
    assert updated.requires_approval is False
