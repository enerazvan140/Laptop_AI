from core.investigation.cause_analyzer import CauseAnalyzer
from core.models.issue import Issue


def test_cpu_analyzer_distinguishes_temporary_peak_from_persistent_usage():
    analyzer = CauseAnalyzer()

    temporary = analyzer.analyze(
        Issue("HIGH_CPU", "CPU", "high"),
        {
            "category": "cpu",
            "current": {"cpu_percent": 90},
            "history": [{"cpu": 90}, {"cpu": 40}],
            "processes": [],
            "missing": [],
        },
    )
    persistent = analyzer.analyze(
        Issue("HIGH_CPU", "CPU", "high"),
        {
            "category": "cpu",
            "current": {"cpu_percent": 92},
            "history": [{"cpu": 88}, {"cpu": 91}],
            "processes": [{"pid": 7, "name": "worker", "cpu": 40, "ram": 100}],
            "missing": [],
        },
    )

    assert temporary.status == "inconclusive"
    assert persistent.status == "completed"
    assert persistent.confidence == "medium"
    assert persistent.probable_cause is not None
    assert persistent.possible_causes


def test_ram_disk_battery_and_network_rules_remain_explicit():
    analyzer = CauseAnalyzer()

    ram = analyzer.analyze(
        Issue("HIGH_RAM", "RAM", "high"),
        {
            "category": "ram",
            "current": {"ram_percent": 90, "ram_available_bytes": 1024 * 1024},
            "history": [{"ram": 88}, {"ram": 90}],
            "processes": [{"pid": 1, "name": "browser", "cpu": 10, "ram": 800}],
            "missing": [],
        },
    )
    disk = analyzer.analyze(
        Issue("LOW_DISK_SPACE", "Disk", "medium"),
        {
            "category": "disk",
            "current": {
                "disk_percent": 90,
                "disk_partitions": [
                    {"mountpoint": "C:", "percent": 90, "free_bytes": 10 * 1024**3}
                ],
            },
            "history": [{"disk": 88}, {"disk": 90}],
            "processes": [],
            "missing": [],
        },
    )
    battery = analyzer.analyze(
        Issue("LOW_BATTERY", "Battery", "critical"),
        {
            "category": "battery",
            "current": {"available": False},
            "history": [],
            "processes": [],
            "missing": ["Battery telemetry is unavailable."],
        },
    )
    network = analyzer.analyze(
        Issue("NETWORK_IDLE", "Network", "info"),
        {
            "category": "network",
            "current": {
                "available": True,
                "connected": True,
                "traffic_sampled": True,
                "sent_delta": 0,
                "received_delta": 0,
            },
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert ram.category == "ram"
    assert ram.probable_cause["cause"] == "Memory pressure or working-set growth"
    assert disk.category == "disk"
    assert disk.evidence
    assert battery.status == "insufficient_data"
    assert "battery degradation" in " ".join(battery.risks).lower()
    assert network.possible_causes[0]["cause"] == "Network activity is currently idle"
    assert all("internet speed" not in cause["cause"].lower() for cause in network.possible_causes)


def test_conflicting_network_data_does_not_confirm_speed():
    result = CauseAnalyzer().analyze(
        Issue("NO_NETWORK", "Network", "critical"),
        {
            "category": "network",
            "current": {
                "available": True,
                "connected": False,
                "traffic_sampled": True,
                "sent_delta": 100,
                "received_delta": 100,
            },
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes
    assert result.possible_causes[0]["cause"] == "No active network interface"
    assert any("internet speed" in risk for risk in result.risks)
