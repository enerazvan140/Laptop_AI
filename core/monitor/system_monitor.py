import psutil
import os

from core.models.snapshot import Snapshot
from core.monitor.battery import BatteryMonitor
from core.monitor.network import NetworkMonitor
from core.monitor.performance_history import PerformanceHistory
from core.monitor.processes import ProcessManager


class SystemMonitor:
    def __init__(self, performance_history=None):
        self.battery_monitor = BatteryMonitor()
        self.process_manager = ProcessManager()
        self.network_monitor = NetworkMonitor()
        self.performance_history = (
            performance_history
            if performance_history is not None
            else PerformanceHistory()
        )


    def get_snapshot(self) -> Snapshot:
        memory = psutil.virtual_memory()
        cores = psutil.cpu_percent(interval=0.2, percpu=True)
        frequency = psutil.cpu_freq()
        partitions = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                partitions.append({
                    "mountpoint": part.mountpoint,
                    "percent": usage.percent,
                    "free_bytes": usage.free,
                    "total_bytes": usage.total,
                })
            except OSError:
                continue

        snapshot = Snapshot(
            cpu=sum(cores) / len(cores) if cores else 0.0,
            ram=memory.percent,
              ram_available_bytes=memory.available,
              cpu_cores=cores,
              cpu_frequency_mhz=frequency.current if frequency else None,
              disk_partitions=partitions,
            disk=psutil.disk_usage(
                    os.path.abspath(os.sep)
                ).percent,
            battery=self.battery_monitor.get_battery(),
            network=self.network_monitor.get_network(),
        )
        self.performance_history.record(snapshot)
        return snapshot

    def close(self):
        self.performance_history.close()

    def get_history(self, limit=None):
        getter = getattr(self.performance_history, "get_history", None)
        if getter is None:
            return []
        return getter(limit=limit)

    def flush_history(self):
        flusher = getattr(self.performance_history, "flush", None)
        if flusher is not None:
            flusher()