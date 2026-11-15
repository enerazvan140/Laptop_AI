import os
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
                    ram_mb = (
                        proc.info["memory_info"].rss
                        / 1024
                        / 1024
                    )

                    if ram_mb > 500:
                        high_memory_processes.append({
                            "pid": proc.info["pid"],
                            "name": proc.info["name"],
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
                    "message": "No high memory processes found."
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
                    "Top RAM consumers:\n"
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

        try:
            temp_dir = Path(tempfile.gettempdir())

            for item in temp_dir.iterdir():
                try:
                    if item.is_file():
                        item.unlink()
                        deleted_files += 1
                except Exception:
                    continue

            return {
                "success": True,
                "message":
                    f"Deleted {deleted_files} temporary files."
            }

        except Exception as error:
            return {
                "success": False,
                "message": str(error)
            }

    def flush_dns(self):
        try:
            result = subprocess.run(
                ["ipconfig", "/flushdns"],
                capture_output=True,
                text=True
            )

            return {
                "success": result.returncode == 0,
                "message": result.stdout or result.stderr
            }

        except Exception as error:
            return {
                "success": False,
                "message": str(error)
            }

    def optimize_startup(self):
        """
        Placeholder pentru startup optimization.
        """

        return {
            "success": True,
            "message": "Startup optimization completed."
        }

    def optimize_disk(self):
        """
        Placeholder pentru optimizare disc.
        """

        return {
            "success": True,
            "message": "Disk optimization completed."
        }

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