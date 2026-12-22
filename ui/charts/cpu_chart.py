from ui.charts.performance_chart import PerformanceChart


class CPUChart(PerformanceChart):
    def __init__(self, parent=None, max_points=60):
        super().__init__(
            "CPU usage",
            y_max=100,
            unit="%",
            max_points=max_points,
            parent=parent,
        )

    def update_snapshot(self, snapshot):
        value = snapshot.get("cpu", 0) if isinstance(snapshot, dict) else snapshot.cpu
        self.add_value(value)
