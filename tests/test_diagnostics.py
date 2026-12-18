import pytest

from core.diagnostics.battery_diagnostic import BatteryDiagnostic
from core.diagnostics.cpu_diagnostic import CpuDiagnostic
from core.diagnostics.diagnostic_engine import DiagnosticEngine
from core.diagnostics.disk_diagnostic import DiskDiagnostic
from core.diagnostics.network_diagnostic import NetworkDiagnostic
from core.diagnostics.ram_diagnostic import RamDiagnostic
from core.models.snapshot import Snapshot


@pytest.mark.parametrize(
    ("diagnostic", "metric", "value", "expected_code"),
    [
        (CpuDiagnostic(), "cpu", 95, "CRITICAL_CPU"),
        (CpuDiagnostic(), "cpu", 85, "HIGH_CPU"),
        (RamDiagnostic(), "ram", 95, "CRITICAL_RAM"),
        (RamDiagnostic(), "ram", 85, "HIGH_RAM"),
        (DiskDiagnostic(), "disk", 95, "CRITICAL_DISK"),
        (DiskDiagnostic(), "disk", 85, "LOW_DISK_SPACE"),
    ],
)
def test_resource_diagnostics_report_threshold_issues(
    diagnostic, metric, value, expected_code
):
    snapshot = Snapshot(**{metric: value})

    issues = diagnostic.analyze(snapshot)

    assert [issue.code for issue in issues] == [expected_code]


@pytest.mark.parametrize(
    "diagnostic",
    [
        CpuDiagnostic(),
        RamDiagnostic(),
        DiskDiagnostic(),
    ],
)
def test_resource_diagnostics_do_not_report_below_warning_threshold(diagnostic):
    snapshot = Snapshot(cpu=84.9, ram=84.9, disk=84.9)

    assert diagnostic.analyze(snapshot) == []


def test_battery_diagnostic_only_reports_low_unplugged_battery():
    diagnostic = BatteryDiagnostic()

    assert diagnostic.analyze(Snapshot()) == []
    assert diagnostic.analyze(
        Snapshot(battery={"available": True, "percent": 10, "plugged": False})
    )[0].code == "LOW_BATTERY"
    assert diagnostic.analyze(
        Snapshot(battery={"available": True, "percent": 10, "plugged": True})
    ) == []


def test_network_diagnostic_distinguishes_unknown_offline_and_idle():
    diagnostic = NetworkDiagnostic()

    assert diagnostic.analyze(Snapshot())[0].code == "NETWORK_UNKNOWN"
    assert diagnostic.analyze(
        Snapshot(network={"connected": False})
    )[0].code == "NO_NETWORK"
    assert diagnostic.analyze(
        Snapshot(network={"connected": True, "sent": 0, "received": 0})
    )[0].code == "NETWORK_IDLE"
    assert diagnostic.analyze(
        Snapshot(network={
            "connected": True,
            "traffic_sampled": False,
            "sent": 0,
            "received": 0,
        })
    ) == []
    assert diagnostic.analyze(
        Snapshot(network={"connected": True, "sent": 1, "received": 0})
    ) == []


def test_diagnostic_engine_collects_cpu_ram_disk_and_battery_issues():
    snapshot = Snapshot(
        cpu=96,
        ram=96,
        disk=96,
        battery={"available": True, "percent": 5, "plugged": False},
    )

    issues = DiagnosticEngine().analyze(snapshot)

    assert [issue.code for issue in issues] == [
        "CRITICAL_CPU",
        "CRITICAL_RAM",
        "CRITICAL_DISK",
        "LOW_BATTERY",
        "NETWORK_UNKNOWN",
    ]
