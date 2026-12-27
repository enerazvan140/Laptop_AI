import json

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QProgressBar,
    QGridLayout,
    QGroupBox,
    QPushButton,
    QMessageBox,
)


from PySide6.QtCore import Signal, Slot
from console_output import print_dashboard_error, print_dashboard_updated
from ui.scrollable_page import create_scrollable_page
from ui.monitoring_service import MonitoringService
from ui.charts import (
    BatteryChart,
    CPUChart,
    DiskChart,
    NetworkChart,
    RamChart,
)
from utils.helpers import (
    clamp_percentage,
    format_battery_time,
    format_bytes,
    format_percentage,
    get_status_color,
    safe_text,
)


class DashboardPage(QWidget):
    data_updated = Signal()

    def __init__(self, ai, monitoring_service=None):
        super().__init__()
        self.ai = ai
        self._owns_monitoring_service = monitoring_service is None
        self.monitoring_service = (
            monitoring_service
            or MonitoringService(ai, self)
        )
        self._close_pending = False
        self._success_message_printed = False

        self.setup_ui()
        self.timer = self.monitoring_service.timer
        self.monitoring_service.report_updated.connect(
            self.on_dashboard_data
        )
        self.monitoring_service.processes_updated.connect(
            self.on_processes_updated
        )
        self.monitoring_service.error.connect(
            self.on_dashboard_error
        )
        self._restore_performance_history()

    def set_refresh_interval(self, interval):
        self.monitoring_service.set_refresh_interval(interval)

    def _restore_performance_history(self):
        getter = getattr(self.ai, "get_performance_history", None)
        if getter is None:
            return

        try:
            records = getter(limit=self.cpu_chart.max_points)
        except (OSError, RuntimeError, ValueError):
            print_dashboard_error("Could not restore performance history.")
            return

        for record in records:
            self.cpu_chart.add_value(record.get("cpu", 0))
            self.ram_chart.add_value(record.get("ram", 0))
            self.disk_chart.add_value(record.get("disk", 0))

            battery = record.get("battery")
            if isinstance(battery, dict) and battery.get("available", True):
                self.battery_chart.add_value(battery.get("percent", 0))

            self.network_chart.add_value(
                record.get("download_bytes_per_sec", 0) / 1024,
                self.network_chart.DOWNLOAD,
            )
            self.network_chart.add_value(
                record.get("upload_bytes_per_sec", 0) / 1024,
                self.network_chart.UPLOAD,
            )

    def closeEvent(self, event):
        if self._owns_monitoring_service:
            if not self.monitoring_service.stop():
                event.ignore()
                if not self._close_pending:
                    self._close_pending = True
                    self.monitoring_service.shutdown_complete.connect(
                        self.close
                    )
                return
        super().closeEvent(event)

    def setup_ui(self):

        (
            self.scroll_area,
            self.content_widget,
            self.main_layout,
        ) = create_scrollable_page(self)

        # HEADER

        self.title = QLabel("Laptop AI Dashboard")

        self.title.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            padding: 10px;
        """)

        self.main_layout.addWidget(self.title)

        # HEALTH CARD

        self.health_group = QGroupBox("System Health")

        health_layout = QVBoxLayout()

        self.health_label = QLabel()
        self.health_label.setStyleSheet("""
            font-size:22px;
            font-weight:bold;
        """)

        self.status_label = QLabel()

        health_layout.addWidget(self.health_label)
        health_layout.addWidget(self.status_label)

        self.health_group.setLayout(health_layout)

        self.main_layout.addWidget(self.health_group)

        # METRICS CARD

        metrics_group = QGroupBox("System Metrics")

        metrics_layout = QVBoxLayout()

        self.cpu_label = QLabel()
        self.cpu_bar = QProgressBar()

        self.ram_label = QLabel()
        self.ram_bar = QProgressBar()

        self.disk_label = QLabel()
        self.disk_bar = QProgressBar()

        self.battery_label = QLabel()
        self.battery_bar = QProgressBar()
        self.battery_time_label = QLabel()

        metrics_layout.addWidget(self.cpu_label)
        metrics_layout.addWidget(self.cpu_bar)

        metrics_layout.addWidget(self.ram_label)
        metrics_layout.addWidget(self.ram_bar)

        metrics_layout.addWidget(self.disk_label)
        metrics_layout.addWidget(self.disk_bar)

        metrics_layout.addWidget(self.battery_label)
        metrics_layout.addWidget(self.battery_bar)
        metrics_layout.addWidget(self.battery_time_label)

        metrics_group.setLayout(metrics_layout)

        self.main_layout.addWidget(metrics_group)

        charts_group = QGroupBox("Performance Charts")
        charts_layout = QGridLayout()
        self.cpu_chart = CPUChart(charts_group)
        self.ram_chart = RamChart(charts_group)
        self.disk_chart = DiskChart(charts_group)
        self.battery_chart = BatteryChart(charts_group)
        self.network_chart = NetworkChart(charts_group)
        charts_layout.addWidget(self.cpu_chart, 0, 0)
        charts_layout.addWidget(self.ram_chart, 0, 1)
        charts_layout.addWidget(self.disk_chart, 1, 0)
        charts_layout.addWidget(self.battery_chart, 1, 1)
        charts_layout.addWidget(self.network_chart, 2, 0, 1, 2)
        charts_group.setLayout(charts_layout)
        self.main_layout.addWidget(charts_group)

        # MONITORIZARE AVANSATA
        advanced_group = QGroupBox("Advanced Monitoring")
        advanced_layout = QVBoxLayout()
        self.advanced_box = QTextEdit()
        self.advanced_box.setReadOnly(True)
        self.advanced_box.setMaximumHeight(190)
        advanced_layout.addWidget(self.advanced_box)
        advanced_group.setLayout(advanced_layout)
        self.main_layout.addWidget(advanced_group)
        # ISSUES CARD

        self.issues_box = QTextEdit()
        self.issues_box.setReadOnly(True)

        issues_group = QGroupBox("Detected Issues")

        issues_layout = QVBoxLayout()

        issues_layout.addWidget(self.issues_box)

        issues_group.setLayout(issues_layout)

        self.main_layout.addWidget(issues_group)

        # RECOMMENDATIONS CARD

        self.recommendations_box = QTextEdit()
        self.recommendations_box.setReadOnly(True)

        recommendations_group = QGroupBox("Recommendations")
        recommendations_layout = QVBoxLayout()
        recommendations_layout.addWidget(self.recommendations_box)
        recommendations_group.setLayout(recommendations_layout)

        self.main_layout.addWidget(recommendations_group)

        # PROCESS CARD

        self.process_box = QTextEdit()
        self.process_box.setReadOnly(True)
        self.process_box.setPlainText("Loading process data...")

        process_group = QGroupBox("Top Processes")

        process_layout = QVBoxLayout()

        process_layout.addWidget(self.process_box)

        process_group.setLayout(process_layout)

        self.main_layout.addWidget(process_group)

        # QUICK ACTIONS CARD

        actions_group = QGroupBox("Quick Actions")

        actions_layout = QVBoxLayout()

        self.memory_button = QPushButton(
            "Review Memory Use"
        )

        self.temp_button = QPushButton(
            "Clear Temp Files"
        )

        self.dns_button = QPushButton(
            "Flush DNS (approval flow unavailable)"
        )
        self.temp_button.setEnabled(False)
        self.temp_button.setToolTip(
            "Temporary-file cleanup is disabled until it has a reversible, "
            "file-specific approval flow."
        )
        self.dns_button.setEnabled(False)
        self.dns_button.setToolTip(
            "DNS changes are disabled until they use the Windows action approval flow."
        )

        actions_layout.addWidget(
            self.memory_button
        )

        actions_layout.addWidget(
            self.temp_button
        )

        actions_layout.addWidget(
            self.dns_button
        )

        actions_group.setLayout(
            actions_layout
        )

        self.main_layout.addWidget(
            actions_group
        )

        # ACTION RESULT CARD

        self.last_action_label = QLabel(
            "Last Action: None"
        )

        self.last_action_label.setStyleSheet("""
            font-size:16px;
            font-weight:bold;
            padding:6px;
        """)

        self.main_layout.addWidget(
            self.last_action_label
        )

        self.action_result_group = QGroupBox("Action Result")
        action_result_layout = QVBoxLayout()
        self.action_result_box = QTextEdit()
        self.action_result_box.setReadOnly(True)
        self.action_result_box.setPlainText(
            "Status: Not run\n"
            "No optimization action has been executed."
        )
        action_result_layout.addWidget(self.action_result_box)
        self.action_result_group.setLayout(action_result_layout)
        self.main_layout.addWidget(self.action_result_group)

        # SIGNALS

        self.memory_button.clicked.connect(
            lambda: self.run_action(
                "OPTIMIZE_MEMORY"
            )
        )

        self.temp_button.clicked.connect(
            lambda: self.run_action(
                "CLEAR_TEMP"
            )
        )

        self.dns_button.clicked.connect(
            lambda: self.run_action(
                "FLUSH_DNS"
            )
        )

    def run_action(self, action):

        try:
            result = self.ai.execute_action(action)
            if isinstance(result, dict):
                success = result.get("success")
                status = "Success" if success is True else "Failed"
                message = str(result.get("message", "")).strip()
                full_result_data = result
            else:
                status = "Failed"
                message = "Optimization action returned an invalid result."
                full_result_data = {
                    "success": False,
                    "message": message,
                    "raw_result": str(result),
                }

            try:
                full_result = json.dumps(
                    full_result_data,
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                )
            except (TypeError, ValueError):
                full_result = str(full_result_data)

            self.action_result_box.setPlainText(
                f"Status: {status}\n"
                f"Action: {action}\n"
                f"Message: {message or 'No message'}\n"
                f"Full Result:\n{full_result}"
            )
            self.last_action_label.setText(
                f"Last Action: {message or status}"
            )

        except Exception as error:
            full_result = {
                "success": False,
                "message": str(error),
            }
            self.last_action_label.setText(
                f"Error: {error}"
            )
            self.action_result_box.setPlainText(
                f"Status: Failed\n"
                f"Action: {action}\n"
                f"Message: {error}\n"
                f"Full Result:\n"
                f"{json.dumps(full_result, ensure_ascii=False, indent=2, default=str)}"
            )

    def start_dashboard_worker(self):
        self.monitoring_service.refresh()

    @Slot(dict)
    def on_dashboard_data(self, data):
        snapshot = data["snapshot"]
        issues = data["issues"]
        recommendations = data["recommendations"]
        health = data["health"]
        status = data["status"]

        self.cpu_chart.update_snapshot(snapshot)
        self.ram_chart.update_snapshot(snapshot)
        self.disk_chart.update_snapshot(snapshot)
        self.battery_chart.update_snapshot(snapshot)
        self.network_chart.update_snapshot(snapshot)

        # System Health
        health_value = clamp_percentage(health)
        self.health_label.setText(f"Health Score: {int(health_value)}%")
        self.status_label.setText(f"System Status: {status}")
        self.status_label.setStyleSheet(
            f"color: {get_status_color(status)};"
        )

        # CPU
        cpu = clamp_percentage(snapshot.cpu)
        self.cpu_label.setText(f"CPU: {format_percentage(cpu)}")
        self.cpu_bar.setValue(int(cpu))

        # RAM
        ram = clamp_percentage(snapshot.ram)
        self.ram_label.setText(f"RAM: {format_percentage(ram)}")
        self.ram_bar.setValue(int(ram))

        # Disk
        disk = clamp_percentage(snapshot.disk)
        self.disk_label.setText(f"Disk: {format_percentage(disk)}")
        self.disk_bar.setValue(int(disk))

        # Battery
        battery_data = snapshot.battery or {}
        battery = clamp_percentage(battery_data.get("percent", 0))
        battery_text = (
            format_percentage(battery)
            if battery_data.get("available", True)
            else "N/A"
        )
        self.battery_label.setText(f"Battery: {battery_text}")
        self.battery_bar.setValue(int(battery))
        self.battery_time_label.setText(
            "Battery time remaining: "
            f"{format_battery_time(battery_data.get('seconds_left'))}"
        )

        core_values = getattr(snapshot, "cpu_cores", [])
        frequency = getattr(snapshot, "cpu_frequency_mhz", None)
        available = getattr(snapshot, "ram_available_bytes", 0)
        partitions = getattr(snapshot, "disk_partitions", [])
        advanced_lines = [
            "CPU per core: " + (", ".join(format_percentage(x) for x in core_values) if core_values else "N/A"),
            "CPU frequency: " + (f"{frequency:.0f} MHz" if frequency is not None else "N/A"),
            "Available RAM: " + format_bytes(available),
            "Partitions:",
        ]
        for partition in partitions:
            advanced_lines.append(
                f"{partition['mountpoint']}: {format_percentage(partition['percent'])} used, "
                f"{format_bytes(partition['free_bytes'])} free"
            )
        network = snapshot.network or {}
        download_speed = network.get(
            "download_speed",
            network.get("download_bytes_per_sec", 0),
        )
        upload_speed = network.get(
            "upload_speed",
            network.get("upload_bytes_per_sec", 0),
        )
        advanced_lines.append("Download: " + format_bytes(download_speed) + "/s")
        advanced_lines.append("Upload: " + format_bytes(upload_speed) + "/s")
        self.advanced_box.setPlainText("\n".join(advanced_lines))
        # Detected Issues
        issue_lines = []

        if not issues:
            issue_lines.append("No issues detected.")
        else:
            for issue in issues:
                issue_lines.append(f"⚠ {issue.title}")
                issue_lines.append(issue.description)
                issue_lines.append("")

        self.issues_box.setPlainText("\n".join(issue_lines))

        # Recommendations
        rec_lines = []

        for recommendation in recommendations:
            rec_lines.append(recommendation["title"])

            for solution in recommendation["solutions"]:
                rec_lines.append(f"• {solution}")

            rec_lines.append("")

        self.recommendations_box.setPlainText("\n".join(rec_lines))

        self.data_updated.emit()
        if not self._success_message_printed:
            print_dashboard_updated()
            self._success_message_printed = True

    @Slot(list)
    def on_processes_updated(self, processes):
        process_lines = []

        for process in processes:
            process_lines.append(
                f"{safe_text(process.get('name'))} | "
                f"CPU: {format_percentage(process.get('cpu'))} | "
                f"RAM: {format_bytes(float(process['ram']) * 1024 * 1024)}"
            )

        self.process_box.setPlainText("\n".join(process_lines))


    @Slot(str)
    def on_dashboard_error(self, error):
        logger = getattr(self.ai, "logger", None)
        if logger is not None:
            logger.error(f"Dashboard update failed: {error}")
        else:
            print_dashboard_error(error)
        self.issues_box.setPlainText(f"Error: {error}")


    def update_dashboard(self):
        self.monitoring_service.refresh()
