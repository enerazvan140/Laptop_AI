import json
import subprocess

import pytest

from core.actions.registry import create_power_plan_registry
from core.actions.windows_power import PowerPlan
from core.capabilities import (
    CapabilityManager,
    CapabilityResult,
    CapabilityStatus,
)


PLAN_A = PowerPlan("11111111-1111-1111-1111-111111111111", "Balanced")
PLAN_B = PowerPlan("22222222-2222-2222-2222-222222222222", "Saver")


class FakeAdapter:
    def __init__(self, plans=None, active=PLAN_A):
        self.plans = plans if plans is not None else [PLAN_A, PLAN_B]
        self.active = active
        self.set_calls = []
        self.plan_reads = 0
        self.active_reads = 0

    def get_power_plans(self):
        self.plan_reads += 1
        if isinstance(self.plans, Exception):
            raise self.plans
        return self.plans

    def get_active_power_plan(self):
        self.active_reads += 1
        if isinstance(self.active, Exception):
            raise self.active
        return self.active

    def set_active_power_plan(self, guid):
        self.set_calls.append(guid)


def make_manager(adapter=None, is_windows=True):
    adapter = adapter or FakeAdapter()
    registry = create_power_plan_registry(adapter)
    manager = CapabilityManager(
        registry=registry,
        adapter=adapter,
        platform_provider=lambda: is_windows,
    )
    return manager, adapter


def test_registry_contains_expected_power_plan_actions():
    manager, _ = make_manager()
    assert {
        item["type_id"] for item in manager.registry.list_actions()
    } == {
        "power_plan.change",
        "power_plan.restore",
    }


def test_metadata_listing_does_not_access_windows():
    adapter = FakeAdapter()
    manager, adapter = make_manager(adapter)

    listed = manager.list_capabilities()

    assert len(listed) == 2
    assert all(item.status == CapabilityStatus.UNKNOWN for item in listed)
    assert adapter.plan_reads == 0
    assert adapter.active_reads == 0
    assert adapter.set_calls == []


def test_constructor_does_not_execute_windows_checks():
    adapter = FakeAdapter()

    CapabilityManager(
        registry=create_power_plan_registry(adapter),
        adapter=adapter,
        platform_provider=lambda: True,
    )

    assert adapter.plan_reads == 0
    assert adapter.active_reads == 0
    assert adapter.set_calls == []


def test_windows_with_two_plans_reports_available():
    manager, adapter = make_manager()
    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.AVAILABLE
    assert result.implemented is True
    assert adapter.set_calls == []


def test_windows_with_one_plan_reports_unavailable():
    manager, adapter = make_manager(
        FakeAdapter(plans=[PLAN_A], active=PLAN_A)
    )
    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNAVAILABLE
    assert "Only the active power plan" in result.reason
    assert adapter.set_calls == []


def test_non_windows_reports_unavailable_without_adapter_reads():
    adapter = FakeAdapter()
    manager, adapter = make_manager(adapter, is_windows=False)

    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNAVAILABLE
    assert adapter.plan_reads == 0
    assert adapter.active_reads == 0
    assert adapter.set_calls == []


@pytest.mark.parametrize(
    ("plans", "active", "expected_error"),
    [
        (OSError("powercfg unavailable"), PLAN_A, "could not be read"),
        (
            subprocess.TimeoutExpired(["powercfg", "/list"], 10),
            PLAN_A,
            "timed out",
        ),
        ("invalid", PLAN_A, "invalid"),
        ([{"guid": None, "name": "Invalid"}], PLAN_A, "invalid"),
        ([PLAN_A, PLAN_B], OSError("active read failed"), "could not be identified"),
        ([PLAN_A, PLAN_B], {"guid": None, "name": "Invalid"}, "could not be identified"),
    ],
)
def test_operational_errors_and_invalid_data_become_unknown(
    plans,
    active,
    expected_error,
):
    manager, adapter = make_manager(
        FakeAdapter(plans=plans, active=active)
    )
    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNKNOWN
    assert expected_error in result.reason
    assert adapter.set_calls == []


def test_adapter_missing_powercfg_and_invalid_active_are_handled():
    adapter = FakeAdapter(plans=[PLAN_A, PLAN_B], active=None)
    manager, adapter = make_manager(adapter)
    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNKNOWN
    assert "could not be identified" in result.reason
    assert adapter.set_calls == []


def test_unknown_action_is_rejected():
    manager, _ = make_manager()

    with pytest.raises(ValueError, match="Unknown capability"):
        manager.get_capability("process.kill")
    with pytest.raises(ValueError, match="Unknown capability"):
        manager.check_capability("process.kill")


def test_restore_remains_unknown_without_concrete_rollback_evidence():
    manager, adapter = make_manager()
    result = manager.check_capability("power_plan.restore")

    assert result.status == CapabilityStatus.UNKNOWN
    assert result.implemented is True
    assert "no concrete prior action" in result.reason
    assert adapter.plan_reads == 0
    assert adapter.active_reads == 0
    assert adapter.set_calls == []


def test_result_serializes_to_json_and_copies_mutable_inputs():
    external_permissions = {"scope": "power"}
    external_limitations = ["Only read state."]
    external_evidence = [{"stage": "test", "value": "original"}]

    result = CapabilityResult(
        capability_id="power_plan.change",
        name="Change power plan",
        implemented=True,
        status=CapabilityStatus.AVAILABLE,
        reason="Test",
        permissions=external_permissions,
        limitations=tuple(external_limitations),
        verification_supported=True,
        rollback_supported=False,
        evidence=tuple(external_evidence),
    )
    external_permissions["scope"] = "changed"
    external_limitations[0] = "changed"
    external_evidence[0]["value"] = "changed"

    serialized = result.to_dict()

    assert serialized["status"] == "available"
    assert serialized["permissions"]["scope"] == "power"
    assert serialized["limitations"] == ["Only read state."]
    assert serialized["evidence"][0]["value"] == "original"
    json.dumps(serialized)


def test_result_mutation_via_to_dict_does_not_change_internal_result():
    result = CapabilityResult(
        capability_id="power_plan.change",
        name="Change power plan",
        implemented=True,
        status=CapabilityStatus.AVAILABLE,
        reason="Test",
        permissions={"scope": "power"},
        limitations=("Read-only",),
        evidence=({"stage": "test", "value": "original"},),
    )
    exported = result.to_dict()
    exported["permissions"]["scope"] = "changed"
    exported["limitations"][0] = "changed"
    exported["evidence"][0]["value"] = "changed"

    assert result.permissions["scope"] == "power"
    assert result.limitations == ("Read-only",)
    assert result.evidence[0]["value"] == "original"


def test_permissions_and_evidence_are_deeply_immutable():
    result = CapabilityResult(
        capability_id="power_plan.change",
        name="Change power plan",
        implemented=True,
        status=CapabilityStatus.AVAILABLE,
        reason="Test",
        permissions={
            "scope": "power",
            "nested": {"flags": ["read"]},
        },
        limitations=("Read-only",),
        evidence=(
            {
                "stage": "test",
                "nested": {"values": ["one", {"label": "original"}]},
            },
        ),
    )

    with pytest.raises(TypeError):
        result.permissions["scope"] = "changed"
    with pytest.raises(TypeError):
        result.permissions["nested"]["flags"] = ("changed",)
    with pytest.raises(TypeError):
        result.evidence[0]["stage"] = "changed"
    with pytest.raises(TypeError):
        result.evidence[0]["nested"]["values"] = ("changed",)
    assert result.permissions["nested"]["flags"] == ("read",)
    assert result.evidence[0]["nested"]["values"][1]["label"] == "original"


def test_valid_guid_uppercase_is_normalized_lowercase():
    uppercase = PLAN_A.guid.upper()
    adapter = FakeAdapter(
        plans=[PowerPlan(uppercase, "Balanced"), PLAN_B],
        active=PLAN_A,
    )
    manager, adapter = make_manager(adapter)

    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.AVAILABLE
    assert adapter.set_calls == []


@pytest.mark.parametrize(
    "invalid_guid",
    [
        "not-a-guid",
        "",
        None,
        123,
        "{11111111-1111-1111-1111-111111111111}",
    ],
)
def test_invalid_plan_guid_returns_unknown(invalid_guid):
    invalid_plan = (
        invalid_guid
        if isinstance(invalid_guid, dict)
        else PowerPlan(invalid_guid, "Invalid")
    )
    adapter = FakeAdapter(
        plans=[invalid_plan, PLAN_B],
        active=PLAN_A,
    )
    manager, adapter = make_manager(adapter)

    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNKNOWN
    assert "invalid" in result.reason.lower()
    assert adapter.set_calls == []


def test_invalid_active_plan_guid_returns_unknown():
    adapter = FakeAdapter(
        plans=[PLAN_A, PLAN_B],
        active=PowerPlan("invalid-guid", "Invalid"),
    )
    manager, adapter = make_manager(adapter)

    result = manager.check_capability("power_plan.change")

    assert result.status == CapabilityStatus.UNKNOWN
    assert "invalid" in result.reason.lower()
    assert adapter.set_calls == []


def test_restore_platform_windows_linux_error_and_invalid_result():
    windows_manager, adapter = make_manager(is_windows=True)
    windows_result = windows_manager.check_capability("power_plan.restore")
    assert windows_result.status == CapabilityStatus.UNKNOWN
    assert windows_result.capability_id == "power_plan.restore"

    linux_manager, adapter = make_manager(
        FakeAdapter(),
        is_windows=False,
    )
    linux_result = linux_manager.check_capability("power_plan.restore")
    assert linux_result.status == CapabilityStatus.UNAVAILABLE
    assert linux_result.capability_id == "power_plan.restore"
    assert adapter.set_calls == []

    def failing_platform():
        raise OSError("platform detector failed")

    failing_manager = CapabilityManager(
        registry=linux_manager.registry,
        adapter=FakeAdapter(),
        platform_provider=failing_platform,
    )
    failing_result = failing_manager.check_capability("power_plan.restore")
    assert failing_result.status == CapabilityStatus.UNKNOWN
    assert "Platform detection failed" in failing_result.reason

    invalid_manager = CapabilityManager(
        registry=linux_manager.registry,
        adapter=FakeAdapter(),
        platform_provider=lambda: "maybe",
    )
    invalid_result = invalid_manager.check_capability("power_plan.restore")
    assert invalid_result.status == CapabilityStatus.UNKNOWN
    assert "invalid result" in invalid_result.reason


def test_check_all_returns_unique_valid_serializable_results():
    manager, adapter = make_manager()
    original_ids = [
        item["type_id"]
        for item in manager.registry.list_actions()
    ]

    results = manager.check_all_capabilities()

    assert [result.capability_id for result in results] == original_ids
    assert len(results) == len(set(result.capability_id for result in results))
    assert all(result.status in CapabilityStatus for result in results)
    assert adapter.set_calls == []
    for result in results:
        json.dumps(result.to_dict())


def test_check_all_on_non_windows_reports_all_windows_actions_unavailable():
    manager, adapter = make_manager(is_windows=False)

    results = manager.check_all_capabilities()

    assert {result.capability_id for result in results} == {
        "power_plan.change",
        "power_plan.restore",
    }
    assert all(
        result.status == CapabilityStatus.UNAVAILABLE
        for result in results
    )
    assert adapter.set_calls == []
