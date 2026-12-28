from core.investigation.investigation_result import InvestigationResult


class CauseAnalyzer:
    def analyze(self, issue, evidence, knowledge=None):
        category = evidence.get("category", "unknown")
        analyzer = {
            "cpu": self._analyze_cpu,
            "ram": self._analyze_ram,
            "disk": self._analyze_disk,
            "battery": self._analyze_battery,
            "network": self._analyze_network,
        }.get(category)
        if analyzer is None:
            return InvestigationResult.create(
                issue_code=getattr(issue, "code", "UNKNOWN"),
                category=category,
                analyzed_data=evidence,
                evidence=[{
                    "type": "category",
                    "statement": "This issue category has no implemented investigation rules.",
                    "supports": "insufficient",
                }],
                missing_data=["No rule set is available for this issue category."],
                possible_solutions=self._knowledge_solutions(issue, knowledge),
                status="inconclusive",
                confidence="low",
                explanation="Investigation has not identified a confirmed cause.",
            )
        return analyzer(issue, evidence, knowledge)

    @staticmethod
    def _knowledge_solutions(issue, knowledge):
        if knowledge is None:
            return []
        getter = getattr(knowledge, "get_solutions", None)
        if getter is None:
            return []
        try:
            solutions = getter(getattr(issue, "code", ""))
        except (OSError, RuntimeError, ValueError, TypeError):
            return []
        return list(solutions) if isinstance(solutions, list) else []

    def _analyze_cpu(self, issue, evidence, knowledge):
        current = evidence["current"]
        cpu = current.get("cpu_percent")
        history = evidence["history"]
        process_candidates = evidence["processes"][:5]
        samples = [
            record.get("cpu")
            for record in history
            if isinstance(record.get("cpu"), (int, float))
        ]
        high_samples = [value for value in samples if value >= 85]
        persistent = len(high_samples) >= 2
        temporary = len(samples) >= 2 and not persistent

        proof = []
        possible = []
        missing = list(evidence["missing"])
        checks = []

        if isinstance(cpu, (int, float)):
            proof.append({
                "type": "current_cpu",
                "statement": f"Current CPU utilization is {cpu:.1f}%.",
                "supports": "problem_present" if cpu >= 85 else "not_supported",
            })
        else:
            missing.append("Current CPU utilization is unavailable.")

        if persistent:
            proof.append({
                "type": "cpu_history",
                "statement": (
                    f"{len(high_samples)} historical samples were at least 85%."
                ),
                "supports": "persistent",
            })
            possible.append({
                "cause": "Sustained processor workload",
                "basis": "Multiple recent samples meet or exceed the existing 85% CPU threshold.",
            })
        elif temporary:
            proof.append({
                "type": "cpu_history",
                "statement": "Historical samples show a peak but not two persistent high samples.",
                "supports": "temporary_or_insufficient",
            })

        for process in process_candidates:
            if isinstance(process.get("cpu"), (int, float)) and process["cpu"] >= 20:
                possible.append({
                    "cause": f"Process {process.get('name', 'Unknown')} may contribute",
                    "basis": (
                        f"The process has an observed CPU sample of "
                        f"{process['cpu']:.1f}%."
                    ),
                    "process_pid": process.get("pid"),
                })

        probable = None
        confidence = "low"
        if persistent and process_candidates:
            top = process_candidates[0]
            probable = {
                "cause": "Sustained workload with one or more resource-consuming processes",
                "basis": (
                    "Persistence is supported by multiple CPU samples; a process "
                    "is only identified as a possible contributor."
                ),
                "highest_observed_process": top,
            }
            confidence = "medium"
        elif persistent:
            probable = {
                "cause": "Sustained processor workload",
                "basis": "Multiple recent CPU samples meet or exceed 85%.",
            }
            confidence = "medium"

        if not persistent:
            checks.append("Collect additional CPU samples over time.")
        checks.append("Compare process CPU samples over several intervals.")
        risks = [
            "A process with high CPU is not proven to be the root cause.",
            "Temporary peaks can be expected during compilation, updates, or startup.",
        ]

        status = "completed" if persistent or possible else "inconclusive"
        if isinstance(cpu, (int, float)) and cpu >= 85:
            status = "completed" if persistent or process_candidates else "inconclusive"
        explanation = (
            "CPU usage was correlated with historical samples and process observations."
            if proof
            else "Not enough CPU evidence was available."
        )
        return InvestigationResult.create(
            issue_code=getattr(issue, "code", "UNKNOWN"),
            category="cpu",
            analyzed_data=evidence,
            evidence=proof,
            possible_causes=possible,
            probable_cause=probable,
            confidence=confidence,
            missing_data=list(dict.fromkeys(missing)),
            recommended_checks=checks,
            possible_solutions=self._knowledge_solutions(issue, knowledge),
            risks=risks,
            status=status,
            explanation=explanation,
        )

    def _analyze_ram(self, issue, evidence, knowledge):
        ram = evidence["current"].get("ram_percent")
        available = evidence["current"].get("ram_available_bytes")
        history = evidence["history"]
        processes = evidence["processes"][:5]
        proof = []
        possible = []
        missing = list(evidence["missing"])

        if isinstance(ram, (int, float)):
            proof.append({
                "type": "current_ram",
                "statement": f"Current RAM utilization is {ram:.1f}%.",
                "supports": "problem_present" if ram >= 85 else "not_supported",
            })
        if isinstance(available, (int, float)) and available >= 0:
            proof.append({
                "type": "available_ram",
                "statement": f"Approximately {available / 1024 / 1024:.0f} MiB of RAM is available.",
                "supports": "pressure_context",
            })
        if len(history) >= 2:
            ram_samples = [
                record["ram"] for record in history
                if isinstance(record.get("ram"), (int, float))
            ]
            if ram_samples:
                proof.append({
                    "type": "ram_history",
                    "statement": (
                        f"RAM history contains {len(ram_samples)} valid samples "
                        f"with a maximum of {max(ram_samples):.1f}%."
                    ),
                    "supports": "trend_available",
                })

        for process in processes:
            process_ram = process.get("ram")
            if isinstance(process_ram, (int, float)) and process_ram >= 500:
                possible.append({
                    "cause": f"Process {process.get('name', 'Unknown')} may contribute",
                    "basis": f"The process was observed using {process_ram:.1f} MiB.",
                    "process_pid": process.get("pid"),
                })
        possible.append({
            "cause": "Memory pressure or working-set growth",
            "basis": "The diagnosis is supported by the high RAM percentage.",
        })
        probable = possible[-1]
        confidence = "medium" if isinstance(ram, (int, float)) and ram >= 85 else "low"
        if not processes:
            missing.append("No process-level RAM attribution was available.")

        return InvestigationResult.create(
            issue_code=getattr(issue, "code", "UNKNOWN"),
            category="ram",
            analyzed_data=evidence,
            evidence=proof,
            possible_causes=possible,
            probable_cause=probable,
            confidence=confidence,
            missing_data=list(dict.fromkeys(missing)),
            recommended_checks=[
                "Review the largest memory consumers over multiple intervals.",
                "Compare available memory with the RAM trend.",
            ],
            possible_solutions=self._knowledge_solutions(issue, knowledge),
            risks=["High percentage alone does not prove a memory leak."],
            status="completed" if proof else "insufficient_data",
            explanation="RAM usage was correlated with available memory, history and process observations.",
        )

    def _analyze_disk(self, issue, evidence, knowledge):
        current = evidence["current"]
        disk = current.get("disk_percent")
        partitions = current.get("disk_partitions", [])
        history = evidence["history"]
        proof = []
        missing = list(evidence["missing"])
        possible = [{
            "cause": "Persistent file growth or limited local storage",
            "basis": "Disk occupancy is above the existing warning threshold.",
        }]
        for partition in partitions:
            mountpoint = partition.get("mountpoint")
            percent = partition.get("percent")
            free = partition.get("free_bytes")
            if isinstance(percent, (int, float)):
                proof.append({
                    "type": "partition_usage",
                    "statement": (
                        f"Partition {mountpoint or 'unknown'} is {percent:.1f}% "
                        f"used"
                        + (
                            f" with {free / 1024 / 1024 / 1024:.1f} GiB free."
                            if isinstance(free, (int, float))
                            else "."
                        )
                    ),
                    "supports": "problem_present" if percent >= 85 else "not_supported",
                })
        if isinstance(disk, (int, float)):
            proof.append({
                "type": "disk_usage",
                "statement": f"System disk utilization is {disk:.1f}%.",
                "supports": "problem_present" if disk >= 85 else "not_supported",
            })
        if len(history) >= 2:
            free_samples = [
                record.get("disk")
                for record in history
                if isinstance(record.get("disk"), (int, float))
            ]
            if free_samples:
                proof.append({
                    "type": "disk_history",
                    "statement": (
                        f"{len(free_samples)} valid disk-usage samples are available."
                    ),
                    "supports": "trend_available",
                })
        if not partitions:
            missing.append("No partition-level information was available.")

        return InvestigationResult.create(
            issue_code=getattr(issue, "code", "UNKNOWN"),
            category="disk",
            analyzed_data=evidence,
            evidence=proof,
            possible_causes=possible,
            probable_cause=possible[0] if proof else None,
            confidence="medium" if isinstance(disk, (int, float)) and disk >= 85 else "low",
            missing_data=list(dict.fromkeys(missing)),
            recommended_checks=[
                "Review disk usage by directory with a dedicated storage tool.",
                "Compare free-space samples over time.",
            ],
            possible_solutions=self._knowledge_solutions(issue, knowledge),
            risks=["No files will be deleted and no cleanup is inferred as necessary."],
            status="completed" if proof else "insufficient_data",
            explanation="Disk occupancy was correlated with partition and available history data.",
        )

    def _analyze_battery(self, issue, evidence, knowledge):
        battery = evidence["current"]
        history = evidence["history"]
        proof = []
        possible = []
        missing = list(evidence["missing"])
        available = battery.get("available", False)
        if available:
            percent = battery.get("percent")
            plugged = battery.get("plugged")
            proof.append({
                "type": "battery_state",
                "statement": (
                    f"Battery level is {percent}% and {'plugged in' if plugged else 'not plugged in'}."
                    if isinstance(percent, (int, float)) and isinstance(plugged, bool)
                    else "Battery telemetry is incomplete."
                ),
                "supports": "present" if isinstance(percent, (int, float)) else "insufficient",
            })
            if isinstance(percent, (int, float)) and percent <= 10 and not plugged:
                possible.append({
                    "cause": "Low charge level",
                    "basis": "The low-battery diagnostic threshold and unplugged state are both present.",
                })
        battery_history = [
            record["battery"] for record in history
            if isinstance(record.get("battery"), dict)
            and record["battery"].get("available", False)
        ]
        if len(battery_history) >= 2:
            proof.append({
                "type": "battery_history",
                "statement": f"{len(battery_history)} available battery samples were found.",
                "supports": "trend_available",
            })
        if not available:
            missing.append("Battery degradation cannot be determined without telemetry.")
        if len(battery_history) < 2:
            missing.append("Insufficient battery history for discharge or health trends.")

        return InvestigationResult.create(
            issue_code=getattr(issue, "code", "UNKNOWN"),
            category="battery",
            analyzed_data=evidence,
            evidence=proof,
            possible_causes=possible,
            probable_cause=possible[0] if possible else None,
            confidence="medium" if possible and len(battery_history) >= 2 else "low",
            missing_data=list(dict.fromkeys(missing)),
            recommended_checks=[
                "Observe battery percentage while unplugged over several intervals.",
                "Review estimated autonomy if the operating system provides it.",
            ],
            possible_solutions=self._knowledge_solutions(issue, knowledge),
            risks=["A low charge percentage does not establish battery degradation."],
            status="completed" if possible else ("insufficient_data" if not available else "inconclusive"),
            explanation="Battery findings are limited to available level, power state and history.",
        )

    def _analyze_network(self, issue, evidence, knowledge):
        network = evidence["current"]
        proof = []
        possible = []
        missing = list(evidence["missing"])
        available = network.get("available", True)
        connected = network.get("connected")
        sampled = network.get("traffic_sampled", False)
        if available is False:
            missing.append("Network counters are unavailable.")
        if isinstance(connected, bool):
            proof.append({
                "type": "connectivity",
                "statement": (
                    "At least one network interface is active."
                    if connected
                    else "No active network interface was detected."
                ),
                "supports": "connected" if connected else "offline",
            })
        if sampled:
            sent = network.get("sent_delta", 0)
            received = network.get("received_delta", 0)
            proof.append({
                "type": "network_traffic",
                "statement": f"The latest interval recorded {sent} sent and {received} received bytes.",
                "supports": "traffic_available",
            })
            if sent == 0 and received == 0:
                possible.append({
                    "cause": "Network activity is currently idle",
                    "basis": "The most recent traffic sample has zero sent and received deltas.",
                })
        else:
            missing.append("Internet speed cannot be inferred without a valid network-speed test.")
        if connected is False:
            possible.append({
                "cause": "No active network interface",
                "basis": "The network monitor reported that no interface is active.",
            })

        status = "completed" if possible else ("inconclusive" if proof else "insufficient_data")
        probable = possible[0] if possible else None
        return InvestigationResult.create(
            issue_code=getattr(issue, "code", "UNKNOWN"),
            category="network",
            analyzed_data=evidence,
            evidence=proof,
            possible_causes=possible,
            probable_cause=probable,
            confidence="medium" if probable and sampled else ("low" if probable else "low"),
            missing_data=list(dict.fromkeys(missing)),
            recommended_checks=[
                "Check network interface state and connectivity.",
                "Collect several traffic intervals before assessing performance.",
            ],
            possible_solutions=self._knowledge_solutions(issue, knowledge),
            risks=[
                "Traffic counters do not measure internet speed.",
                "A real speed test was not performed.",
            ],
            status=status,
            explanation="Network conclusions distinguish connectivity, counters and internet speed.",
        )
