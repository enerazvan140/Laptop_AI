import pytest

from core.investigation.investigation_engine import InvestigationEngine
from core.models.issue import Issue
from core.models.snapshot import Snapshot


class FakeHistory:
    def __init__(self):
        self.records = []

    def add(self, action, details):
        self.records.append({"action": action, "details": details})


class FakeExperience:
    def __init__(self):
        self.records = []

    def record(self, **record):
        self.records.append(record)


class FakeKnowledge:
    def get_solutions(self, code):
        return ["Check the process list.", "Collect additional samples."]


class FakeProcessManager:
    def get_processes(self):
        return [{"pid": 8, "name": "worker", "cpu": 70, "ram": 700}]


class FakeMonitor:
    def __init__(self):
        self.process_manager = FakeProcessManager()

    def get_snapshot(self):
        return Snapshot(
            cpu=92,
            ram=90,
            disk=88,
            ram_available_bytes=1024,
            disk_partitions=[{
                "mountpoint": "C:",
                "percent": 88,
                "free_bytes": 5 * 1024**3,
            }],
        )

    def get_history(self, limit=None):
        return [{"cpu": 88}, {"cpu": 91}, {"ram": 89}, {"disk": 87}]


def test_investigation_engine_investigates_cpu_and_persists_result():
    history = FakeHistory()
    experience = FakeExperience()
    engine = InvestigationEngine(
        monitor=FakeMonitor(),
        knowledge=FakeKnowledge(),
        history=history,
        experience=experience,
        investigation_interval=0,
    )

    result = engine.investigate(Issue("HIGH_CPU", "CPU", "high"))

    assert result.status == "completed"
    assert result.category == "cpu"
    assert result.possible_causes
    assert history.records[-1]["action"] == "INVESTIGATION_RESULT"
    assert history.records[-1]["details"]["issue_code"] == "HIGH_CPU"
    assert experience.records[-1]["event_type"] == "investigation"
    assert experience.records[-1]["metadata"]["issue_code"] == "HIGH_CPU"


def test_investigation_engine_handles_missing_snapshot_data():
    engine = InvestigationEngine(
        monitor=FakeMonitor(),
        knowledge=FakeKnowledge(),
        investigation_interval=0,
    )
    result = engine.investigate(
        Issue("LOW_BATTERY", "Battery", "critical"),
        snapshot=Snapshot(battery={"available": False}),
    )

    assert result.category == "battery"
    assert result.status == "insufficient_data"
    assert result.missing_data


def test_investigation_cooldown_reuses_cached_result():
    engine = InvestigationEngine(
        monitor=FakeMonitor(),
        knowledge=FakeKnowledge(),
        investigation_interval=60,
    )
    issue = Issue("HIGH_CPU", "CPU", "high")
    snapshot = Snapshot(cpu=92)

    first = engine.investigate(issue, snapshot=snapshot)
    second = engine.investigate(issue, snapshot=Snapshot(cpu=20))

    assert second is first
    assert engine.get_investigations("HIGH_CPU") == [first]


def test_investigation_stop_prevents_new_collection():
    class StopMonitor(FakeMonitor):
        def get_snapshot(self):
            raise AssertionError("Stopped investigation attempted to collect.")

    engine = InvestigationEngine(
        monitor=StopMonitor(),
        investigation_interval=0,
    )
    engine.stop()

    assert engine.investigate(Issue("HIGH_CPU", "CPU", "high")) is None
    assert engine.get_investigations() == []


def test_investigation_engine_does_not_expose_windows_actions():
    engine = InvestigationEngine(
        monitor=FakeMonitor(),
        knowledge=FakeKnowledge(),
        investigation_interval=0,
    )

    result = engine.investigate(Issue("HIGH_CPU", "CPU", "high"))

    assert not hasattr(result, "execute")
    assert not hasattr(result, "approved")
