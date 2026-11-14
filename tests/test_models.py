from datetime import datetime

from core.models.issue import Issue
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
    )

    assert snapshot.to_dict() == {
        "cpu": 10.5,
        "ram": 20,
        "disk": 30,
        "battery": {"percent": 90},
        "network": {"connected": True},
        "timestamp": timestamp.isoformat(),
    }


def test_snapshot_default_dicts_are_independent():
    first = Snapshot()
    second = Snapshot()

    first.battery["percent"] = 50
    first.network["connected"] = True

    assert second.battery == {}
    assert second.network == {}
