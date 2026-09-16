from __future__ import annotations

import pytest

from src.sandy.agency.actions import AgencyService, TEST_ECHO_CAPABILITY_ID


def test_capability_discovery_and_inspection(agency_service: AgencyService):
    available = agency_service.list_available_capabilities()
    ids = {item.capability_id for item in available}
    assert TEST_ECHO_CAPABILITY_ID in ids
    found = agency_service.find_capability(name_contains="echo")
    assert any(item.capability_id == TEST_ECHO_CAPABILITY_ID for item in found)
    inspection = agency_service.inspect_capability(TEST_ECHO_CAPABILITY_ID)
    assert inspection["capability"]["version"] == "1.0"
    assert inspection["executor_registered"] is True
    assert inspection["health_status"] == "available"
    validation = agency_service.check_capability_available(TEST_ECHO_CAPABILITY_ID)
    assert validation.available is True
    assert validation.enabled is True


def test_capability_requirements_and_disabled(agency_service: AgencyService):
    agency_service.capabilities.add_requirement(
        TEST_ECHO_CAPABILITY_ID,
        "configuration",
        "Requires message parameter",
        required=True,
    )
    inspection = agency_service.inspect_capability(TEST_ECHO_CAPABILITY_ID)
    assert len(inspection["requirements"]) == 1
    agency_service.capabilities.set_enabled(TEST_ECHO_CAPABILITY_ID, False)
    validation = agency_service.check_capability_available(TEST_ECHO_CAPABILITY_ID)
    assert validation.available is False
    assert validation.health_status == "disabled"


def test_no_host_executable_discovery(agency_service: AgencyService):
    validation = agency_service.check_capability_available("/bin/ls")
    assert validation.available is False
    assert agency_service.get_capability("python") is None
    assert agency_service.find_capability(name_contains="shell") == []


def test_unmet_requirement_blocks_availability(agency_service: AgencyService):
    agency_service.capabilities.create_capability(
        "info.needcfg",
        "Needs Config",
        category="information",
        risk_level="low",
        enabled=True,
        requires_approval=False,
    )
    agency_service.register_executor(
        "info.needcfg", agency_service._executors[TEST_ECHO_CAPABILITY_ID]
    )
    agency_service.capabilities.add_requirement(
        "info.needcfg",
        "configuration",
        "[unmet] missing API key",
        required=True,
    )
    result = agency_service.check_capability_available("info.needcfg")
    assert result.available is False
    assert result.requirements_met is False
