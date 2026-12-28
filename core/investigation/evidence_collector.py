import psutil


class EvidenceCollector:
    def __init__(self, monitor=None, process_provider=None, history_provider=None):
        self.monitor = monitor
        self.process_provider = process_provider
        self.history_provider = history_provider

    def collect(self, issue, snapshot):
        if snapshot is None:
            return {
                "category": self._category(issue),
                "current": {},
                "processes": [],
                "history": [],
                "missing": ["System snapshot is unavailable."],
                "errors": [],
            }

        category = self._category(issue)
        processes, process_errors = self._collect_processes(category)
        history = self._collect_history(category)
        current = self._collect_current(category, snapshot)
        missing = self._find_missing(category, snapshot, history)
        return {
            "category": category,
            "current": current,
            "processes": processes,
            "history": history,
            "missing": missing,
            "errors": process_errors,
        }

    @staticmethod
    def _category(issue):
        code = str(getattr(issue, "code", "")).upper()
        if "CPU" in code:
            return "cpu"
        if "RAM" in code:
            return "ram"
        if "DISK" in code:
            return "disk"
        if "BATTERY" in code:
            return "battery"
        if "NETWORK" in code or "NO_NETWORK" in code:
            return "network"
        return "unknown"

    def _collect_processes(self, category):
        if category not in {"cpu", "ram"}:
            return [], []
        provider = self.process_provider
        if provider is None and self.monitor is not None:
            process_manager = getattr(self.monitor, "process_manager", None)
            provider = (
                process_manager.get_processes
                if process_manager is not None
                else None
            )
        if provider is None:
            return [], ["Process data is unavailable."]
        try:
            processes = provider()
            processes = [
                dict(process)
                for process in processes
                if isinstance(process, dict)
            ][:(10)]
            return processes, []
        except (OSError, RuntimeError, ValueError, psutil.Error) as error:
            return [], [f"Process access failed: {error}"]

    def _collect_history(self, category):
        provider = self.history_provider
        if provider is None and self.monitor is not None:
            provider = getattr(self.monitor, "get_history", None)
        if provider is None:
            return []
        try:
            records = provider(limit=30)
        except (OSError, RuntimeError, TypeError, ValueError):
            return []
        if not isinstance(records, list):
            return []
        if category not in {"cpu", "ram", "disk", "battery", "network"}:
            return []
        return [
            dict(record)
            for record in records
            if isinstance(record, dict)
        ]

    @staticmethod
    def _collect_current(category, snapshot):
        if category == "cpu":
            return {
                "cpu_percent": snapshot.cpu,
                "cpu_cores": list(snapshot.cpu_cores or []),
                "cpu_frequency_mhz": snapshot.cpu_frequency_mhz,
            }
        if category == "ram":
            return {
                "ram_percent": snapshot.ram,
                "ram_available_bytes": snapshot.ram_available_bytes,
            }
        if category == "disk":
            return {
                "disk_percent": snapshot.disk,
                "disk_partitions": [
                    dict(partition)
                    for partition in snapshot.disk_partitions
                    if isinstance(partition, dict)
                ] if isinstance(snapshot.disk_partitions, list) else [],
            }
        if category == "battery":
            battery = snapshot.battery
            return dict(battery) if isinstance(battery, dict) else {}
        if category == "network":
            network = snapshot.network
            return dict(network) if isinstance(network, dict) else {}
        return {}

    @staticmethod
    def _find_missing(category, snapshot, history):
        missing = []
        if category == "cpu" and snapshot.cpu is None:
            missing.append("CPU utilization is unavailable.")
        if category == "ram" and snapshot.ram is None:
            missing.append("RAM utilization is unavailable.")
        if category == "disk":
            if snapshot.disk is None:
                missing.append("Disk utilization is unavailable.")
            if not snapshot.disk_partitions:
                missing.append("Partition-level disk information is unavailable.")
        if category == "battery":
            battery = snapshot.battery if isinstance(snapshot.battery, dict) else {}
            if not battery.get("available", False):
                missing.append("Battery telemetry is unavailable.")
        if category == "network":
            network = snapshot.network if isinstance(snapshot.network, dict) else {}
            if not network or not network.get("available", True):
                missing.append("Network counter data is unavailable.")
            elif not network.get("traffic_sampled", False):
                missing.append("Only one network sample is available; traffic trend cannot be established.")
        if len(history) < 2:
            missing.append("There is insufficient performance history for a trend.")
        return missing
