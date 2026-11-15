import psutil
import time


class ProcessManager:

    def get_processes(self) -> list[dict]:

        # inițializare măsurare
        for proc in psutil.process_iter():
            try:
                proc.cpu_percent()
            except Exception:
                pass

        time.sleep(0.1)

        processes = []

        for proc in psutil.process_iter(
            ["pid", "name", "memory_info"]
        ):
            try:
                cpu = proc.cpu_percent()

                # protecție suplimentară
                if cpu > 100:
                    cpu = 100

                processes.append({
                    "pid": proc.pid,
                    "name": proc.name(),
                    "cpu": round(cpu, 1),
                    "ram": round(
                        proc.memory_info().rss / 1024 / 1024,
                        2
                    )
                })

            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess,
            ):
                continue

        return sorted(
            processes,
            key=lambda p: p["cpu"],
            reverse=True
        )

    def kill_process(self, pid: int) -> bool:
        try:
            process = psutil.Process(pid)
            process.terminate()
            return True

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess,
        ):
            return False