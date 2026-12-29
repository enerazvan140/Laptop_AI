import pytest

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
    assert network.possible_causes == []
    assert any(
        evidence["type"] == "network_idle"
        for evidence in network.evidence
    )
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


@pytest.mark.parametrize("ram", [0, 45, 84.9])
def test_normal_ram_does_not_create_a_probable_cause(ram):
    result = CauseAnalyzer().analyze(
        Issue("HIGH_RAM", "RAM", "high"),
        {
            "category": "ram",
            "current": {"ram_percent": ram, "ram_available_bytes": 8 * 1024**3},
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes == []
    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "inconclusive"


@pytest.mark.parametrize("ram", [85, 90])
def test_ram_at_or_above_existing_threshold_is_only_a_low_confidence_hypothesis(ram):
    result = CauseAnalyzer().analyze(
        Issue("HIGH_RAM", "RAM", "high"),
        {
            "category": "ram",
            "current": {"ram_percent": ram, "ram_available_bytes": 1024**3},
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes
    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "completed"


def test_ram_persistence_strengthens_but_does_not_confirm_the_hypothesis():
    result = CauseAnalyzer().analyze(
        Issue("HIGH_RAM", "RAM", "high"),
        {
            "category": "ram",
            "current": {"ram_percent": 90, "ram_available_bytes": 1024**3},
            "history": [{"ram": 88}, {"ram": 90}],
            "processes": [],
            "missing": [],
        },
    )

    assert result.probable_cause is not None
    assert result.confidence == "medium"
    assert result.status == "completed"


@pytest.mark.parametrize(
    ("ram", "history"),
    [
        (None, []),
        ("invalid", []),
        (90, [{"ram": 40}, {"ram": 50}]),
    ],
)
def test_ram_missing_invalid_or_contradictory_data_remains_uncertain(ram, history):
    result = CauseAnalyzer().analyze(
        Issue("HIGH_RAM", "RAM", "high"),
        {
            "category": "ram",
            "current": {"ram_percent": ram, "ram_available_bytes": 1024**3},
            "history": history,
            "processes": [],
            "missing": [],
        },
    )

    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "inconclusive"
    assert result.missing_data


@pytest.mark.parametrize("disk", [0, 45, 84.9])
def test_normal_disk_does_not_create_a_probable_cause(disk):
    result = CauseAnalyzer().analyze(
        Issue("LOW_DISK_SPACE", "Disk", "medium"),
        {
            "category": "disk",
            "current": {
                "disk_percent": disk,
                "disk_partitions": [{"mountpoint": "C:", "percent": disk, "free_bytes": 100 * 1024**3}],
            },
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes == []
    assert result.probable_cause is None
    assert result.status == "inconclusive"


@pytest.mark.parametrize("disk", [85, 90])
def test_disk_at_or_above_existing_threshold_is_only_a_low_confidence_hypothesis(disk):
    result = CauseAnalyzer().analyze(
        Issue("LOW_DISK_SPACE", "Disk", "medium"),
        {
            "category": "disk",
            "current": {
                "disk_percent": disk,
                "disk_partitions": [{"mountpoint": "C:", "percent": disk, "free_bytes": 10 * 1024**3}],
            },
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes
    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "completed"


@pytest.mark.parametrize(
    ("disk", "partitions"),
    [
        (None, []),
        ("invalid", []),
        (120, [{"mountpoint": "C:", "percent": "invalid"}]),
    ],
)
def test_disk_missing_or_invalid_data_remains_uncertain(disk, partitions):
    result = CauseAnalyzer().analyze(
        Issue("LOW_DISK_SPACE", "Disk", "medium"),
        {
            "category": "disk",
            "current": {
                "disk_percent": disk,
                "disk_partitions": partitions,
            },
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "inconclusive"
    assert result.missing_data


def test_disk_persistence_strengthens_but_does_not_confirm_the_hypothesis():
    result = CauseAnalyzer().analyze(
        Issue("LOW_DISK_SPACE", "Disk", "medium"),
        {
            "category": "disk",
            "current": {
                "disk_percent": 90,
                "disk_partitions": [{"mountpoint": "C:", "percent": 90, "free_bytes": 10 * 1024**3}],
            },
            "history": [{"disk": 88}, {"disk": 90}],
            "processes": [],
            "missing": [],
        },
    )

    assert result.probable_cause is not None
    assert result.confidence == "medium"
    assert result.status == "completed"


@pytest.mark.parametrize("cpu", [0, 45, 84.9])
def test_normal_cpu_does_not_create_a_persistent_cause(cpu):
    result = CauseAnalyzer().analyze(
        Issue("HIGH_CPU", "CPU", "high"),
        {
            "category": "cpu",
            "current": {"cpu_percent": cpu},
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.probable_cause is None
    assert result.status == "inconclusive"


def test_cpu_high_process_without_history_is_only_a_possible_contributor():
    result = CauseAnalyzer().analyze(
        Issue("HIGH_CPU", "CPU", "high"),
        {
            "category": "cpu",
            "current": {"cpu_percent": 90},
            "history": [],
            "processes": [{"pid": 7, "name": "worker", "cpu": 70, "ram": 100}],
            "missing": [],
        },
    )

    assert result.possible_causes
    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status == "inconclusive"


def test_zero_network_traffic_with_active_connection_is_not_a_problem_cause():
    result = CauseAnalyzer().analyze(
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

    assert result.possible_causes == []
    assert result.probable_cause is None
    assert result.status == "inconclusive"
    assert any(
        evidence["type"] == "network_idle"
        for evidence in result.evidence
    )


@pytest.mark.parametrize(
    "network",
    [
        {
            "available": True,
            "connected": None,
            "traffic_sampled": True,
            "sent_delta": 0,
            "received_delta": 0,
        },
        {
            "available": False,
            "connected": None,
            "traffic_sampled": False,
            "sent_delta": 0,
            "received_delta": 0,
        },
        {
            "available": True,
            "connected": True,
            "traffic_sampled": True,
            "sent_delta": "invalid",
            "received_delta": 0,
        },
    ],
)
def test_network_missing_or_invalid_data_is_not_a_confirmed_cause(network):
    result = CauseAnalyzer().analyze(
        Issue("NETWORK_UNKNOWN", "Network", "warning"),
        {
            "category": "network",
            "current": network,
            "history": [],
            "processes": [],
            "missing": [],
        },
    )

    assert result.possible_causes == []
    assert result.probable_cause is None
    assert result.confidence == "low"
    assert result.status in {"inconclusive", "insufficient_data"}
