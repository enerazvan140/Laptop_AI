import pytest

from core.actions.executor import WindowsActionExecutor
from core.actions.windows_power import PowerPlan


PLAN_A = PowerPlan("11111111-1111-1111-1111-111111111111", "Balanced")
PLAN_B = PowerPlan("22222222-2222-2222-2222-222222222222", "Saver")


class FakeHistory:
    def __init__(self):
        self.records = []

    def add(self, action, details):
        self.records.append({"action": action, "details": details})

    def get_all(self):
        return list(self.records)


class FakeExperience:
    def record(self, **record):
        return None


class FakeAdapter:
    def __init__(self):
        self.active = PLAN_A
        self.plans = [PLAN_A, PLAN_B]
        self.set_calls = []

    def get_power_plans(self):
        return list(self.plans)

    def get_active_power_plan(self):
        return self.active

    def set_active_power_plan(self, guid):
        self.set_calls.append(guid)
        self.active = next(plan for plan in self.plans if plan.guid == guid)


def make_executor():
    history = FakeHistory()
    adapter = FakeAdapter()
    executor = WindowsActionExecutor(
        history=history,
        experience=FakeExperience(),
        adapter=adapter,
    )
    return executor, adapter, history


def test_restore_requires_its_own_approval_and_verifies_original_value():
    executor, adapter, _ = make_executor()
    change = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(change["action_id"], approved=True)
    restore = executor.propose_restore(changed["action_id"])

    refused = executor.execute(restore["action_id"], approved=False)
    assert refused["status"] == "refused"
    assert adapter.active == PLAN_B

    restore = executor.propose_restore(changed["action_id"])
    restored = executor.execute(restore["action_id"], approved=True)
    assert restored["status"] == "verified"
    assert restored["persistence_verified"] is True
    assert adapter.active == PLAN_A


def test_failed_restore_is_not_reported_as_restored():
    executor, adapter, history = make_executor()
    change = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(change["action_id"], approved=True)
    restore = executor.propose_restore(changed["action_id"])
    adapter.set_active_power_plan = lambda guid: adapter.set_calls.append(guid)

    result = executor.execute(restore["action_id"], approved=True)

    assert result["execution_status"] == "executed"
    assert result["status"] == "verification_failed"
    assert result["verified"] is False
    assert adapter.active == PLAN_B
    assert history.records[-1]["action"] == "WINDOW_ACTION_FAILED"


def test_external_change_after_restore_proposal_is_not_overwritten():
    executor, adapter, _ = make_executor()
    change = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(change["action_id"], approved=True)
    restore = executor.propose_restore(changed["action_id"])
    adapter.active = PLAN_A

    result = executor.execute(restore["action_id"], approved=True)

    assert result["status"] == "stale"
    assert result["execution_status"] == "not_executed"
    assert adapter.set_calls == [PLAN_B.guid]


def test_external_change_before_restore_proposal_is_rejected():
    executor, adapter, _ = make_executor()
    change = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(change["action_id"], approved=True)
    adapter.active = PLAN_A

    with pytest.raises(ValueError, match="changed after the original action"):
        executor.propose_restore(changed["action_id"])
