import os
from pathlib import Path
import psutil


class OptimizationEngine:
    def __init__(self):
        pass

    def optimize_memory(self):
        try:
            high_memory_processes = []

            for proc in psutil.process_iter(
                ["pid", "name", "memory_info"]
            ):
                try:
                    info = proc.info
                    memory_info = info.get("memory_info")
                    if memory_info is None:
                        continue

                    ram_mb = memory_info.rss / 1024 / 1024

                    if ram_mb > 500:
                        high_memory_processes.append({
                            "pid": info.get("pid"),
                            "name": info.get("name") or "Unknown",
                            "ram": round(ram_mb, 2)
                        })

                except (
                    psutil.NoSuchProcess,
                    psutil.AccessDenied,
                    psutil.ZombieProcess,
                ):
                    continue

            high_memory_processes.sort(
                key=lambda p: p["ram"],
                reverse=True
            )

            if not high_memory_processes:
                return {
                    "success": True,
                    "message": "Memory usage review completed; no high-memory processes found."
                }

            top = high_memory_processes[:5]

            text = "\n".join(
                [
                    f"{p['name']} ({p['ram']} MB)"
                    for p in top
                ]
            )

            return {
                "success": True,
                "message": (
                    "Memory usage review completed. Top RAM consumers:\n"
                    + text
                )
            }

        except Exception as error:
            return {
                "success": False,
                "message": str(error)
            }

    def clear_temp(self):
        return {
            "success": False,
            "message": (
                "Temporary-file cleanup is disabled until it has a "
                "file-specific proposal and explicit approval flow."
            ),
        }

    def flush_dns(self):
        return {
            "success": False,
            "message": (
                "DNS changes are disabled until they have a detailed "
                "proposal and explicit approval flow."
            ),
        }

    def optimize_startup(self):
        """
        Inspectează intrările de pornire fără a modifica automat sistemul.
        """
        if os.name != "nt":
            return {
                "success": False,
                "message": "Startup inspection is only supported on Windows.",
            }

        try:
            startup_dirs = []
            for variable in ("APPDATA", "PROGRAMDATA"):
                base = os.environ.get(variable)
                if base:
                    startup_dirs.append(
                        Path(base)
                        / "Microsoft"
                        / "Windows"
                        / "Start Menu"
                        / "Programs"
                        / "Startup"
                    )

            count = sum(
                len([item for item in directory.iterdir() if item.is_file()])
                for directory in startup_dirs
                if directory.exists()
            )

            return {
                "success": True,
                "message": f"Startup check completed. Found {count} startup entries.",
            }
        except Exception as error:
            return {"success": False, "message": str(error)}

    def optimize_disk(self):
        """
        Diagnostic non-distructiv pentru spațiul disponibil pe disc.
        """
        try:
            usage = psutil.disk_usage(os.path.abspath(os.sep))
            free_gb = round(usage.free / 1024 / 1024 / 1024, 2)
            used_percent = usage.percent

            return {
                "success": True,
                "message": (
                    f"Disk check completed: {free_gb} GB free "
                    f"({used_percent}% used)."
                ),
            }
        except Exception as error:
            return {"success": False, "message": str(error)}

    def execute(self, action):
        """
        Execută o acțiune pe baza codului primit.
        """

        action_map = {
            "OPTIMIZE_MEMORY": self.optimize_memory,
            "OPTIMIZE_STARTUP": self.optimize_startup,
            "OPTIMIZE_DISK": self.optimize_disk
        }

        method = action_map.get(action)

        if not method:
            if action in {"CLEAR_TEMP", "FLUSH_DNS"}:
                return {
                    "success": False,
                    "message": (
                        f"{action} is disabled until it has a detailed "
                        "proposal and explicit approval flow."
                    ),
                }
            return {
                "success": False,
                "message": f"Unknown action: {action}"
            }

        return method()