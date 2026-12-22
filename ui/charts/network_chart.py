from console_output import print_network_traffic
from ui.charts.performance_chart import PerformanceChart


class NetworkChart(PerformanceChart):
    DOWNLOAD = "Download"
    UPLOAD = "Upload"

    def __init__(self, parent=None, max_points=60):
        super().__init__(
            "Network traffic",
            series_names=[self.DOWNLOAD, self.UPLOAD],
            colors=["#3b82f6", "#f97316"],
            unit="KB/s",
            max_points=max_points,
            parent=parent,
        )

    def update_snapshot(self, snapshot):
        network = (
            snapshot.get("network", {})
            if isinstance(snapshot, dict)
            else getattr(snapshot, "network", {})
        ) or {}
        if not network.get("available", True):
            print_network_traffic(0.0, 0.0)
            return

        download = network.get(
            "download_speed",
            network.get("download_bytes_per_sec", 0),
        ) / 1024
        upload = network.get(
            "upload_speed",
            network.get("upload_bytes_per_sec", 0),
        ) / 1024

        self.add_value(download, self.DOWNLOAD)
        self.add_value(upload, self.UPLOAD)
        print_network_traffic(download, upload)