import psutil


class ProcessManager:

    def get_processes(self) -> list[dict]:
        attrs = ["pid", "name", "cpu_percent", "memory_info"]
        processes = []

        for proc in psutil.process_iter(attrs):
            try:
                info = proc.info
                cpu = info.get("cpu_percent", 0.0)
                if cpu is None:
                    cpu = 0.0

                memory_info = info.get("memory_info")
                ram = (
                    round(memory_info.rss / 1024 / 1024, 2)
                    if memory_info is not None
                    else 0.0
                )

                # protecție suplimentară
                if cpu > 100:
                    cpu = 100

                processes.append({
                    "pid": info.get("pid"),
                    "name": info.get("name", "Unknown"),
                    "cpu": round(cpu, 1),
                    "ram": ram,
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