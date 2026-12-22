import socket
from types import SimpleNamespace

import psutil

from core.diagnostics.network_diagnostic import NetworkDiagnostic
from core.monitor.battery import BatteryMonitor
from core.monitor.network import NetworkMonitor
from core.monitor.processes import ProcessManager
from core.monitor.system_monitor import SystemMonitor


def test_battery_monitor_reports_unavailable_battery(monkeypatch):
    monkeypatch.setattr(psutil, "sensors_battery", lambda: None)

    assert BatteryMonitor.get_battery() == {
        "available": False,
        "percent": 0,
        "plugged": False,
        "seconds_left": None,
    }
    assert BatteryMonitor.get_status() == "Baterie nedetectată"


def test_battery_monitor_reports_status_from_battery_state(monkeypatch):
    battery = SimpleNamespace(percent=15.8, power_plugged=False, secsleft=1200)
    monkeypatch.setattr(psutil, "sensors_battery", lambda: battery)

    assert BatteryMonitor.get_battery() == {
        "available": True,
        "percent": 15,
        "plugged": False,
        "seconds_left": 1200,
    }
    assert BatteryMonitor.get_status() == "Nivel critic"

    battery.power_plugged = True
    assert BatteryMonitor.get_status() == "La încărcat"


def test_network_monitor_lists_only_active_interfaces_and_ipv4(monkeypatch):
    monkeypatch.setattr(
        psutil,
        "net_if_stats",
        lambda: {
            "wifi": SimpleNamespace(isup=True, speed=100),
            "offline": SimpleNamespace(isup=False, speed=0),
        },
    )
    monkeypatch.setattr(
        psutil,
        "net_if_addrs",
        lambda: {
            "wifi": [
                SimpleNamespace(family=socket.AF_INET6, address="::1"),
                SimpleNamespace(family=socket.AF_INET, address="192.168.1.2"),
            ]
        },
    )

    assert NetworkMonitor().get_interfaces() == [
        {"name": "wifi", "ip": "192.168.1.2", "speed": 100}
    ]


def test_network_monitor_reports_traffic_and_connection(monkeypatch):
    counters = SimpleNamespace(bytes_recv=2_097_152, bytes_sent=524_288)
    monkeypatch.setattr(psutil, "net_io_counters", lambda: counters)
    monkeypatch.setattr(
        psutil,
        "net_if_stats",
        lambda: {"wifi": SimpleNamespace(isup=True)},
    )
    monitor = NetworkMonitor()

    assert monitor.get_traffic() == {
        "available": True,
        "download_mb": 2.0,
        "upload_mb": 0.5,
        "bytes_recv": 2_097_152,
        "bytes_sent": 524_288,
    }
    assert monitor.get_connection_status() is True


def test_network_monitor_combines_connectivity_and_traffic(monkeypatch):
    monitor = NetworkMonitor()
    monkeypatch.setattr(monitor, "get_connection_status", lambda: True)
    monkeypatch.setattr(
        monitor,
        "get_traffic",
        lambda: {
            "download_mb": 2.0,
            "upload_mb": 0.5,
            "bytes_recv": 2_097_152,
            "bytes_sent": 524_288,
        },
    )

    assert monitor.get_network() == {
        "available": True,
        "available": True,
        "connected": True,
        "sent": 524_288,
        "received": 2_097_152,
        "traffic_sampled": False,
        "sent_delta": 0,
        "received_delta": 0,
    }


def test_network_monitor_reports_interval_traffic_after_initial_sample(monkeypatch):
    monitor = NetworkMonitor()
    values = iter((
        {"bytes_sent": 100, "bytes_recv": 200},
        {"bytes_sent": 125, "bytes_recv": 260},
        {"bytes_sent": 125, "bytes_recv": 260},
    ))
    monkeypatch.setattr(monitor, "get_traffic", lambda: next(values))
    monkeypatch.setattr(monitor, "get_connection_status", lambda: True)

    initial = monitor.get_network()
    active = monitor.get_network()
    idle = monitor.get_network()

    assert initial["traffic_sampled"] is False
    assert active["sent_delta"] == 25
    assert active["received_delta"] == 60
    assert idle["sent_delta"] == 0
    assert idle["received_delta"] == 0
    assert idle["traffic_sampled"] is True


def test_network_monitor_reports_unavailable_counters(monkeypatch):
    monitor = NetworkMonitor()
    monkeypatch.setattr(psutil, "net_io_counters", lambda: None)
    monkeypatch.setattr(monitor, "get_connection_status", lambda: False)

    snapshot = monitor.get_network()

    assert snapshot["available"] is False
    assert NetworkDiagnostic().analyze(
        SimpleNamespace(network=snapshot)
    )[0].code == "NETWORK_UNKNOWN"


def test_network_monitor_checks_internet_without_making_a_real_connection(
    monkeypatch,
):
    class FakeConnection:
        closed = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.closed = True

    connection = FakeConnection()
    monkeypatch.setattr(
        socket,
        "create_connection",
        lambda address, timeout: connection,
    )
    assert NetworkMonitor().has_internet() is True
    assert connection.closed is True

    def fail_connection(address, timeout):
        raise OSError("offline")

    monkeypatch.setattr(socket, "create_connection", fail_connection)
    assert NetworkMonitor().has_internet() is False


def test_process_manager_sorts_processes_by_cpu_and_skips_inaccessible(
    monkeypatch,
):
    class FakeProcess:
        def __init__(self, info):
            self.info = info

    class InaccessibleProcess:
        @property
        def info(self):
            raise psutil.AccessDenied(3)

    processes = [
        FakeProcess(
            {
                "pid": 1,
                "name": "idle",
                "cpu_percent": 1.0,
                "memory_info": SimpleNamespace(rss=1_048_576),
            }
        ),
        FakeProcess(
            {
                "pid": 2,
                "name": "busy",
                "cpu_percent": 30.0,
                "memory_info": SimpleNamespace(rss=2_097_152),
            }
        ),
        InaccessibleProcess(),
    ]
    monkeypatch.setattr(psutil, "process_iter", lambda attrs: processes)

    assert ProcessManager().get_processes() == [
        {"pid": 2, "name": "busy", "cpu": 30.0, "ram": 2.0},
        {"pid": 1, "name": "idle", "cpu": 1.0, "ram": 1.0},
    ]


def test_process_manager_uses_cpu_sample_from_process_info(monkeypatch):
    class SampledProcess:
        info = {
            "pid": 7,
            "name": "sampled",
            "cpu_percent": 27.5,
            "memory_info": SimpleNamespace(rss=1_048_576),
        }

    monkeypatch.setattr(
        psutil,
        "process_iter",
        lambda attrs: [SampledProcess()],
    )

    assert ProcessManager().get_processes()[0]["cpu"] == 27.5


def test_process_manager_returns_false_when_process_cannot_be_terminated(
    monkeypatch,
):
    def inaccessible_process(pid):
        raise psutil.AccessDenied(pid)

    monkeypatch.setattr(psutil, "Process", inaccessible_process)

    assert ProcessManager().kill_process(42) is False


def test_system_monitor_collects_snapshot_from_system_and_submonitors(
    monkeypatch,
):
    monkeypatch.setattr(
        psutil,
        "cpu_percent",
        lambda interval, percpu: [12.5] if percpu else 12.5,
    )
    monkeypatch.setattr(
        psutil,
        "virtual_memory",
        lambda: SimpleNamespace(percent=45.0, available=1024),
    )
    monkeypatch.setattr(psutil, "disk_partitions", lambda all=False: [])
    monkeypatch.setattr(
        psutil, "disk_usage", lambda path: SimpleNamespace(percent=70.0)
    )
    recorded = []
    performance_history = SimpleNamespace(
        record=recorded.append,
        close=lambda: None,
    )
    monitor = SystemMonitor(performance_history=performance_history)
    monkeypatch.setattr(monitor.battery_monitor, "get_battery", lambda: {"percent": 80})
    monkeypatch.setattr(
        monitor.network_monitor,
        "get_network",
        lambda: {"connected": True},
    )

    snapshot = monitor.get_snapshot()

    assert (snapshot.cpu, snapshot.ram, snapshot.disk) == (12.5, 45.0, 70.0)
    assert snapshot.battery == {"percent": 80}
    assert snapshot.network == {"connected": True}
    assert recorded == [snapshot]
