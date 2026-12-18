import os
import sys
import shutil
import tempfile
from pathlib import Path
import subprocess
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
        """
        Ștergere fișiere temporare.
        """

        deleted_files = 0
        failed_files = 0

        try:
            temp_dir = Path(tempfile.gettempdir())

            for item in temp_dir.iterdir():
                try:
                    if item.is_file():
                        item.unlink()
                        deleted_files += 1
                except OSError:
                    failed_files += 1

            message = f"Deleted {deleted_files} temporary files."
            if failed_files:
                message += f" Could not delete {failed_files} files."

            return {
                "success": failed_files == 0,
                "message": message,
            }

        except OSError as error:
            return {
                "success": False,
                "message": str(error)
            }

    def flush_dns(self):
        try:
            if os.name == "nt":
                command = ["ipconfig", "/flushdns"]
            elif sys.platform == "darwin":
                command = ["dscacheutil", "-flushcache"]
            else:
                command = None

                for candidate in (
                    ["resolvectl", "flush-caches"],
                    ["systemd-resolve", "--flush-caches"],
                    ["nscd", "-i", "hosts"],
                ):
                    if shutil.which(candidate[0]):
                        command = candidate
                        break

            if command is None:
                return {
                    "success": False,
                    "message": "No supported DNS cache service was found.",
                }

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode != 0:
                message = result.stdout or result.stderr
                if "elevation" in message.lower() or "administrator" in message.lower():
                    return {
                        "success": False,
                        "message": "DNS cache was not flushed; administrator elevation is required.",
                    }

            return {
                "success": result.returncode == 0,
                "message": (
                    result.stdout or result.stderr
                    or (
                        "DNS cache was flushed."
                        if result.returncode == 0
                        else "DNS cache flush failed."
                    )
                ),
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "message": "DNS cache flush timed out.",
            }
        except Exception as error:
            return {
                "success": False,
                "message": str(error)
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
            "CLEAR_TEMP": self.clear_temp,
            "FLUSH_DNS": self.flush_dns,
            "OPTIMIZE_STARTUP": self.optimize_startup,
            "OPTIMIZE_DISK": self.optimize_disk
        }

        method = action_map.get(action)

        if not method:
            return {
                "success": False,
                "message": f"Unknown action: {action}"
            }

        return method()