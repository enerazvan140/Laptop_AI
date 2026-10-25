from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QProgressBar,
    QTextEdit
)

from PySide6.QtCore import QTimer


class DashboardPage(QWidget):

    def __init__(self, ai):
        super().__init__()

        self.ai = ai

        self.setup_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_dashboard)
        self.timer.start(2000)

        self.update_dashboard()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        self.title = QLabel("Laptop AI Dashboard")
        self.title.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            padding: 10px;
        """)

        layout.addWidget(self.title)

        # HEALTH SCORE

        self.health_label = QLabel("System Health: 100%")
        layout.addWidget(self.health_label)

        # CPU

        self.cpu_label = QLabel("CPU")
        self.cpu_bar = QProgressBar()

        layout.addWidget(self.cpu_label)
        layout.addWidget(self.cpu_bar)

        # RAM

        self.ram_label = QLabel("RAM")
        self.ram_bar = QProgressBar()

        layout.addWidget(self.ram_label)
        layout.addWidget(self.ram_bar)

        # DISK

        self.disk_label = QLabel("Disk")
        self.disk_bar = QProgressBar()

        layout.addWidget(self.disk_label)
        layout.addWidget(self.disk_bar)

        # BATTERY

        self.battery_label = QLabel("Battery")
        self.battery_bar = QProgressBar()

        layout.addWidget(self.battery_label)
        layout.addWidget(self.battery_bar)

        # ISSUES

        self.issues_box = QTextEdit()
        self.issues_box.setReadOnly(True)

        layout.addWidget(self.issues_box)

    def calculate_health(self, issues):
        score = 100

        for issue in issues:

            if issue.severity == "critical":
                score -= 25

            elif issue.severity == "high":
                score -= 15

            elif issue.severity == "medium":
                score -= 10

            elif issue.severity == "low":
                score -= 5

        return max(0, score)

    def update_dashboard(self):

        snapshot = self.ai.get_snapshot()
        issues = self.ai.get_issues()

        health = self.calculate_health(issues)

        self.health_label.setText(
            f"System Health: {health}%"
        )

        self.cpu_bar.setValue(int(snapshot.cpu))
        self.cpu_label.setText(
            f"CPU: {snapshot.cpu:.1f}%"
        )

        self.ram_bar.setValue(int(snapshot.ram))
        self.ram_label.setText(
            f"RAM: {snapshot.ram:.1f}%"
        )

        self.disk_bar.setValue(int(snapshot.disk))
        self.disk_label.setText(
            f"Disk: {snapshot.disk:.1f}%"
        )

        battery = snapshot.battery.get(
            "percent",
            0
        )

        self.battery_bar.setValue(
            int(battery)
        )

        self.battery_label.setText(
            f"Battery: {battery}%"
        )

        text = []

        if not issues:
            text.append(
                "✅ No issues detected."
            )

        else:
            text.append(
                "Detected issues:\n"
            )

            for issue in issues:
                text.append(
                    f"⚠ {issue.title}"
                )

                text.append(
                    f"Severity: {issue.severity}"
                )

                text.append(
                    issue.description
                )

                text.append("")

        self.issues_box.setPlainText(
            "\n".join(text)
        )
