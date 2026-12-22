from ui.charts.performance_chart import PerformanceChart


class BatteryChart(PerformanceChart):
    def __init__(self, parent=None, max_points=60):
        super().__init__(
            "Battery level",
            y_max=100,
            unit="%",
            max_points=max_points,
            parent=parent,
        )

    def update_snapshot(self, snapshot):
        battery = (
            snapshot.get("battery", {})
            if isinstance(snapshot, dict)
            else getattr(snapshot, "battery", {})
        ) or {}
        if battery and battery.get("available", True):
            self.add_value(battery.get("percent", 0))
