from datetime import datetime

from core.models.issue import Issue
from core.models.recommendation import Recommendation
from core.models.snapshot import Snapshot


def test_issue_defaults_to_low_severity_and_serializes_fields():
    issue = Issue("TEST", "Test issue", "Description")

    assert issue.severity == "low"
    assert issue.to_dict() == {
        "code": "TEST",
        "title": "Test issue",
        "description": "Description",
        "severity": "low",
    }


def test_snapshot_serializes_values_and_iso_timestamp():
    timestamp = datetime(2026, 10, 26, 8, 0)
    snapshot = Snapshot(
        cpu=10.5,
        ram=20,
        disk=30,
        battery={"percent": 90},
        network={"connected": True},
        timestamp=timestamp,
        ram_available_bytes=4096,
        cpu_cores=[10.0, 11.0],
        cpu_frequency_mhz=3200.0,
        disk_partitions=[{"mountpoint": "C:\\", "percent": 30.0}],
    )

    assert snapshot.to_dict() == {
        "cpu": 10.5,
        "ram": 20,
        "disk": 30,
        "battery": {"percent": 90},
        "network": {"connected": True},
        "timestamp": timestamp.isoformat(),
        "ram_available_bytes": 4096,
        "cpu_cores": [10.0, 11.0],
        "cpu_frequency_mhz": 3200.0,
        "disk_partitions": [{"mountpoint": "C:\\", "percent": 30.0}],
    }


def test_snapshot_default_dicts_are_independent():
    first = Snapshot()
    second = Snapshot()

    first.battery["percent"] = 50
    first.network["connected"] = True

    assert second.battery == {}
    assert second.network == {}


def test_recommendation_serializes_action_and_reports_solution_count():
    recommendation = Recommendation(
        code="HIGH_CPU",
        title="CPU load",
        description="Reduce CPU usage.",
        severity="high",
        solutions=["Close unused apps.", "Check processes."],
        action="OPTIMIZE_MEMORY",
    )

    assert recommendation.has_action()
    assert recommendation.get_solution_count() == 2
    assert recommendation.to_dict() == {
        "code": "HIGH_CPU",
        "title": "CPU load",
        "description": "Reduce CPU usage.",
        "severity": "high",
        "solutions": ["Close unused apps.", "Check processes."],
        "action": "OPTIMIZE_MEMORY",
    }
