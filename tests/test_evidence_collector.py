from types import SimpleNamespace

from core.investigation.evidence_collector import EvidenceCollector
from core.models.issue import Issue
from core.models.snapshot import Snapshot


def test_evidence_collector_collects_cpu_snapshot_processes_and_history():
    snapshot = Snapshot(
        cpu=92,
        ram=70,
        cpu_cores=[92, 88],
        cpu_frequency_mhz=2400,
        ram_available_bytes=8 * 1024 * 1024,
    )
    processes = [
        {"pid": 10, "name": "worker", "cpu": 40, "ram": 900},
    ]
    history = [
        {"cpu": 70},
        {"cpu": 90},
    ]

    evidence = EvidenceCollector(
        process_provider=lambda: processes,
        history_provider=lambda limit=30: history,
    ).collect(Issue("HIGH_CPU", "CPU", "high"), snapshot)

    assert evidence["category"] == "cpu"
    assert evidence["current"]["cpu_percent"] == 92
    assert evidence["processes"] == processes
    assert evidence["history"] == history


def test_evidence_collector_handles_unavailable_telemetry_and_process_errors():
    import psutil

    evidence = EvidenceCollector(
        process_provider=lambda: (_ for _ in ()).throw(
            psutil.AccessDenied(pid=123)
        ),
    ).collect(Issue("HIGH_CPU", "CPU", "high"), Snapshot(cpu=90))

    assert evidence["processes"] == []
    assert evidence["errors"]
    assert "Process access failed" in evidence["errors"][0]


def test_evidence_collector_handles_missing_battery_and_network_data():
    snapshot = Snapshot(
        battery={"available": False},
        network={"available": True, "connected": True, "traffic_sampled": False},
    )

    battery = EvidenceCollector().collect(
        Issue("LOW_BATTERY", "Battery", "critical"),
        snapshot,
    )
    network = EvidenceCollector().collect(
        Issue("NETWORK_UNKNOWN", "Network", "warning"),
        snapshot,
    )

    assert "Battery telemetry is unavailable." in battery["missing"]
    assert any("one network sample" in item for item in network["missing"])
