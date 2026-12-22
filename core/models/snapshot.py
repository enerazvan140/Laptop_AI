from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Snapshot:
    cpu: float = 0.0
    ram: float = 0.0
    disk: float = 0.0

    battery: dict = field(default_factory=dict)
    network: dict = field(default_factory=dict)

    timestamp: datetime = field(default_factory=datetime.now)

    ram_available_bytes: int = 0
    cpu_cores: list = field(default_factory=list)
    cpu_frequency_mhz: float | None = None
    disk_partitions: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cpu": self.cpu,
            "ram": self.ram,
            "disk": self.disk,
            "battery": self.battery,
            "network": self.network,
            "timestamp": self.timestamp.isoformat(),
            "ram_available_bytes": self.ram_available_bytes,
            "cpu_cores": self.cpu_cores,
            "cpu_frequency_mhz": self.cpu_frequency_mhz,
            "disk_partitions": self.disk_partitions,
        }