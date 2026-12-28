import pytest

from core.actions.registry import create_power_plan_registry
from core.actions.windows_power import PowerPlan


PLAN_A = PowerPlan("11111111-1111-1111-1111-111111111111", "Balanced")
PLAN_B = PowerPlan("22222222-2222-2222-2222-222222222222", "Saver")


class FakeAdapter:
    def __init__(self):
        self.active = PLAN_A
        self.plans = [PLAN_A, PLAN_B]
        self.set_calls = []

    def get_power_plans(self):
        return self.plans

    def get_active_power_plan(self):
        return self.active

    def set_active_power_plan(self, guid):
        self.set_calls.append(guid)
        self.active = next(plan for plan in self.plans if plan.guid == guid)


def test_registry_exposes_only_validated_power_plan_actions():
    adapter = FakeAdapter()
    registry = create_power_plan_registry(adapter)

    assert {item["type_id"] for item in registry.list_actions()} == {
        "power_plan.change",
        "power_plan.restore",
    }
    registry.validate_parameters(
        "power_plan.change",
        {"target_guid": PLAN_B.guid},
    )
    registry.get("power_plan.change").execute({"target_guid": PLAN_B.guid})
    assert adapter.set_calls == [PLAN_B.guid]


def test_registry_rejects_unknown_actions_and_invalid_parameters():
    registry = create_power_plan_registry(FakeAdapter())

    with pytest.raises(ValueError, match="not registered"):
        registry.get("process.kill")
    with pytest.raises(ValueError, match="valid Windows power plan"):
        registry.validate_parameters(
            "power_plan.change",
            {"target_guid": "not-a-guid"},
        )
    with pytest.raises(ValueError, match="do not match"):
        registry.validate_parameters(
            "power_plan.change",
            {"target_guid": PLAN_B.guid, "command": "arbitrary"},
        )
