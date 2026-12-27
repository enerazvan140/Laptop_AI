from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.actions.executor import WindowsActionExecutor
from core.actions.windows_power import PowerPlan, WindowsPowerPlanAdapter
from core.memory.experience import Experience
from core.memory.history import History


PLAN_A = PowerPlan("11111111-1111-1111-1111-111111111111", "Balanced")
PLAN_B = PowerPlan("22222222-2222-2222-2222-222222222222", "Power saver")


class FakeHistory:
    def __init__(self):
        self.records = []

    def add(self, action, details):
        self.records.append({"action": action, "details": details})

    def get_all(self):
        return list(self.records)


class FakeExperience:
    def __init__(self):
        self.records = []

    def record(self, **record):
        self.records.append(record)


class FakePowerAdapter:
    def __init__(self):
        self.plans = [PLAN_A, PLAN_B]
        self.active = PLAN_A
        self.set_calls = []

    def get_power_plans(self):
        return list(self.plans)

    def get_active_power_plan(self):
        return self.active

    def set_active_power_plan(self, guid):
        self.set_calls.append(guid)
        self.active = next(plan for plan in self.plans if plan.guid == guid)


def make_executor(snapshot_provider=None):
    history = FakeHistory()
    experience = FakeExperience()
    adapter = FakePowerAdapter()
    executor = WindowsActionExecutor(
        history=history,
        experience=experience,
        snapshot_provider=snapshot_provider,
        adapter=adapter,
    )
    return executor, adapter, history, experience


def test_refused_proposal_is_recorded_without_modifying_windows():
    executor, adapter, history, experience = make_executor()

    proposal = executor.propose_power_plan(PLAN_B.guid)
    result = executor.execute(proposal["action_id"], approved=False)

    assert result["status"] == "refused"
    assert result["verified"] is False
    assert adapter.set_calls == []
    assert [item["action"] for item in history.records] == [
        "WINDOW_ACTION_PROPOSED",
        "WINDOW_ACTION_REFUSED",
    ]
    assert [item["event_type"] for item in experience.records] == [
        "proposed",
        "refused",
    ]


def test_approved_change_is_verified_and_reports_unproven_improvement():
    snapshots = iter([
        SimpleNamespace(to_dict=lambda: {
            "timestamp": "before",
            "cpu": 70,
            "ram": 60,
            "disk_partitions": [],
            "battery": {"available": False},
            "network": {"available": True, "traffic_sampled": True,
                        "download_speed": 100, "upload_speed": 20},
        }),
        SimpleNamespace(to_dict=lambda: {
            "timestamp": "after",
            "cpu": 30,
            "ram": 55,
            "disk_partitions": [],
            "battery": {"available": False},
            "network": {"available": True, "traffic_sampled": True,
                        "download_speed": 120, "upload_speed": 15},
        }),
    ])
    executor, adapter, history, experience = make_executor(
        snapshot_provider=lambda: next(snapshots)
    )
    proposal = executor.propose_power_plan(PLAN_B.guid)

    result = executor.execute(proposal["action_id"], approved=True)

    assert adapter.set_calls == [PLAN_B.guid]
    assert result["status"] == "verified"
    assert result["applied"] is True
    assert result["verification_evidence"]["reads_match_desired"] is True
    assert result["measurement"]["observed_deltas"] == {
        "cpu_percent": -40,
        "ram_percent": -5,
        "download_bytes_per_sec": 20,
        "upload_bytes_per_sec": -5,
    }
    assert result["measurement"]["improvement_demonstrated"] is False
    assert history.records[-1]["action"] == "WINDOW_ACTION_VERIFIED"
    assert experience.records[-1]["event_type"] == "execution"
    assert experience.records[-1]["success"] is True


def test_stale_proposal_never_applies_a_change():
    executor, adapter, history, _ = make_executor()
    proposal = executor.propose_power_plan(PLAN_B.guid)
    adapter.active = PLAN_B

    result = executor.execute(proposal["action_id"], approved=True)

    assert result["status"] == "stale"
    assert result["verified"] is False
    assert adapter.set_calls == []
    assert history.records[-1]["action"] == "WINDOW_ACTION_FAILED"


def test_invalid_target_and_mutated_display_data_cannot_change_approved_parameters():
    executor, adapter, history, _ = make_executor()

    with pytest.raises(ValueError, match="not currently installed"):
        executor.propose_power_plan("not-a-guid")

    proposal = executor.propose_power_plan(PLAN_B.guid)
    proposal["desired_value"]["guid"] = "not-a-guid"
    proposal["current_value"]["guid"] = PLAN_B.guid

    with pytest.raises(TypeError, match="explicit boolean"):
        executor.execute(proposal["action_id"], approved=cast(Any, 1))
    result = executor.execute(proposal["action_id"], approved=True)

    assert result["desired_value"]["guid"] == PLAN_B.guid
    assert adapter.set_calls == [PLAN_B.guid]
    assert history.records[-1]["details"]["action_id"] == proposal["action_id"]


def test_verified_change_can_be_restored_only_through_another_approval():
    executor, adapter, _, _ = make_executor()
    proposal = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(proposal["action_id"], approved=True)

    restore_proposal = executor.propose_restore(changed["action_id"])
    assert restore_proposal["current_value"]["guid"] == PLAN_B.guid
    assert restore_proposal["desired_value"]["guid"] == PLAN_A.guid

    restored = executor.execute(restore_proposal["action_id"], approved=True)

    assert restored["status"] == "verified"
    assert restored["restore_of_action_id"] == changed["action_id"]
    assert adapter.active == PLAN_A
    assert executor.get_latest_reversible_action() is None


def test_restore_refuses_to_overwrite_an_external_change():
    executor, adapter, _, _ = make_executor()
    proposal = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(proposal["action_id"], approved=True)
    adapter.active = PLAN_A

    try:
        executor.propose_restore(changed["action_id"])
    except ValueError as error:
        assert "changed after the original action" in str(error)
    else:
        raise AssertionError("A stale restoration proposal should be rejected.")

    assert adapter.set_calls == [PLAN_B.guid]


def test_power_plan_parser_and_setter_use_fixed_argument_lists(monkeypatch):
    import core.actions.windows_power as windows_power

    calls = []

    def fake_run(arguments, **kwargs):
        calls.append((arguments, kwargs))
        if arguments[-1] == "/list":
            return SimpleNamespace(
                returncode=0,
                stdout=(
                    "Power Scheme GUID: "
                    f"{PLAN_A.guid}  (Balanced) *\n"
                    "Power Scheme GUID: "
                    f"{PLAN_B.guid}  (Power saver)\n"
                ),
                stderr="",
            )
        if arguments[-1] == "/getactivescheme":
            return SimpleNamespace(
                returncode=0,
                stdout=f"Power Scheme GUID: {PLAN_A.guid}  (Balanced)\n",
                stderr="",
            )
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(windows_power.os, "name", "nt")
    monkeypatch.setattr(windows_power.subprocess, "run", fake_run)
    adapter = WindowsPowerPlanAdapter()

    assert adapter.get_power_plans() == [PLAN_A, PLAN_B]
    assert adapter.get_active_power_plan() == PLAN_A
    adapter.set_active_power_plan(PLAN_B.guid)
    assert calls[0][0] == ["powercfg", "/list"]
    assert calls[1][0] == ["powercfg", "/getactivescheme"]
    assert calls[2][0] == ["powercfg", "/list"]
    assert calls[3][0] == ["powercfg", "/setactive", PLAN_B.guid]
    assert all(call[1]["shell"] is False for call in calls)


def test_action_and_restore_evidence_persist_in_history_and_experience(tmp_path):
    history = History(data_dir=tmp_path)
    experience = Experience(data_dir=tmp_path)
    adapter = FakePowerAdapter()
    executor = WindowsActionExecutor(
        history=history,
        experience=experience,
        adapter=adapter,
    )

    proposal = executor.propose_power_plan(PLAN_B.guid)
    changed = executor.execute(proposal["action_id"], approved=True)
    restore_proposal = executor.propose_restore(changed["action_id"])
    restored = executor.execute(restore_proposal["action_id"], approved=True)

    persisted = History(data_dir=tmp_path).get_all()
    events = [item["action"] for item in persisted]
    change_evidence = next(
        item["details"]
        for item in persisted
        if item["action"] == "WINDOW_ACTION_VERIFIED"
        and item["details"]["action_type"] == "power_plan.change"
    )
    restore_evidence = next(
        item["details"]
        for item in persisted
        if item["action"] == "WINDOW_ACTION_VERIFIED"
        and item["details"]["action_type"] == "power_plan.restore"
    )

    assert events == [
        "WINDOW_ACTION_PROPOSED",
        "WINDOW_ACTION_APPROVED",
        "WINDOW_ACTION_VERIFIED",
        "WINDOW_ACTION_PROPOSED",
        "WINDOW_ACTION_APPROVED",
        "WINDOW_ACTION_VERIFIED",
    ]
    assert change_evidence["schema_version"] == 1
    assert change_evidence["current_value"] == PLAN_A.to_dict()
    assert change_evidence["desired_value"] == PLAN_B.to_dict()
    assert change_evidence["verification_evidence"]["reads_match_desired"] is True
    assert restore_evidence["restore_of_action_id"] == changed["action_id"]
    assert restore_evidence["verification_evidence"]["delayed_read"] == PLAN_A.to_dict()
    assert restored["verified"] is True
    assert len(experience.get_all()) == 6
