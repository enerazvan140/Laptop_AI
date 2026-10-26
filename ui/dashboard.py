from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QProgressBar,
    QGroupBox,
    QPushButton,
)

from PySide6.QtCore import QTimer


class DashboardPage(QWidget):

    def __init__(self, ai):
        super().__init__()

        self.ai = ai

        self.setup_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(
            self.update_dashboard
        )
        self.timer.start(2000)

        self.update_dashboard()

    def setup_ui(self):

        main_layout = QVBoxLayout(self)

        # HEADER

        self.title = QLabel("Laptop AI Dashboard")
        self.title.setStyleSheet("""
            font-size: 26px;
            font-weight: bold;
            padding: 10px;
        """)

        main_layout.addWidget(self.title)

        # HEALTH

        self.health_label = QLabel()
        self.health_label.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
        """)

        self.status_label = QLabel()

        main_layout.addWidget(
            self.health_label
        )

        main_layout.addWidget(
            self.status_label
        )

        # METRICS

        metrics_group = QGroupBox(
            "System Metrics"
        )

        metrics_layout = QVBoxLayout()

        self.cpu_label = QLabel()
        self.cpu_bar = QProgressBar()

        self.ram_label = QLabel()
        self.ram_bar = QProgressBar()

        self.disk_label = QLabel()
        self.disk_bar = QProgressBar()

        self.battery_label = QLabel()
        self.battery_bar = QProgressBar()

        metrics_layout.addWidget(
            self.cpu_label
        )
        metrics_layout.addWidget(
            self.cpu_bar
        )

        metrics_layout.addWidget(
            self.ram_label
        )
        metrics_layout.addWidget(
            self.ram_bar
        )

        metrics_layout.addWidget(
            self.disk_label
        )
        metrics_layout.addWidget(
            self.disk_bar
        )

        metrics_layout.addWidget(
            self.battery_label
        )
        metrics_layout.addWidget(
            self.battery_bar
        )

        metrics_group.setLayout(
            metrics_layout
        )

        main_layout.addWidget(
            metrics_group
        )

        # ISSUES

        self.issues_box = QTextEdit()
        self.issues_box.setReadOnly(True)

        issues_group = QGroupBox(
            "Detected Issues"
        )

        issues_layout = QVBoxLayout()
        issues_layout.addWidget(
            self.issues_box
        )

        issues_group.setLayout(
            issues_layout
        )

        main_layout.addWidget(
            issues_group
        )

        # RECOMMENDATIONS

        self.recommendations_box = QTextEdit()
        self.recommendations_box.setReadOnly(True)

        recommendations_group = QGroupBox(
            "AI Recommendations"
        )

        recommendations_layout = QVBoxLayout()

        recommendations_layout.addWidget(
            self.recommendations_box
        )

        recommendations_group.setLayout(
            recommendations_layout
        )

        main_layout.addWidget(
            recommendations_group
        )

        # TOP PROCESSES

        self.process_box = QTextEdit()
        self.process_box.setReadOnly(True)

        process_group = QGroupBox(
            "Top Processes"
        )

        process_layout = QVBoxLayout()

        process_layout.addWidget(
            self.process_box
        )

        process_group.setLayout(
            process_layout
        )

        main_layout.addWidget(
            process_group
        )

        # LAST ACTION

        self.last_action_label = QLabel(
            "Last Action: None"
        )

        main_layout.addWidget(
            self.last_action_label
        )

        # QUICK ACTIONS

        quick_group = QGroupBox(
            "Quick Actions"
        )

        quick_layout = QVBoxLayout()

        self.memory_button = QPushButton(
            "Optimize Memory"
        )

        self.temp_button = QPushButton(
            "Clear Temp Files"
        )

        self.dns_button = QPushButton(
            "Flush DNS"
        )

        quick_layout.addWidget(
            self.memory_button
        )

        quick_layout.addWidget(
            self.temp_button
        )

        quick_layout.addWidget(
            self.dns_button
        )

        quick_group.setLayout(
            quick_layout
        )

        main_layout.addWidget(
            quick_group
        )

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

            result = self.ai.optimizer.execute(
                action
            )

            self.last_action_label.setText(
                f"Last Action: {result['message']}"
            )

        except Exception as error:

            self.last_action_label.setText(
                f"Error: {error}"
            )

    def update_dashboard(self):

        try:

            snapshot = self.ai.get_snapshot()

            issues = self.ai.get_issues()

            recommendations = (
                self.ai.get_recommendations()
            )

            health = (
                self.ai.get_health_score()
            )

            status = (
                self.ai.get_system_status()
            )

            self.health_label.setText(
                f"Health Score: {health}%"
            )

            self.status_label.setText(
                f"System Status: {status}"
            )

            # CPU

            self.cpu_label.setText(
                f"CPU: {snapshot.cpu:.1f}%"
            )

            self.cpu_bar.setValue(
                int(snapshot.cpu)
            )

            # RAM

            self.ram_label.setText(
                f"RAM: {snapshot.ram:.1f}%"
            )

            self.ram_bar.setValue(
                int(snapshot.ram)
            )

            # Disk

            self.disk_label.setText(
                f"Disk: {snapshot.disk:.1f}%"
            )

            self.disk_bar.setValue(
                int(snapshot.disk)
            )

            # Battery

            battery = (
                snapshot.battery.get(
                    "percent",
                    0
                )
            )

            self.battery_label.setText(
                f"Battery: {battery}%"
            )

            self.battery_bar.setValue(
                int(battery)
            )

            # Issues

            issue_lines = []

            if not issues:

                issue_lines.append(
                    "✅ No issues detected."
                )

            else:

                for issue in issues:

                    issue_lines.append(
                        f"⚠ {issue.title}"
                    )

                    issue_lines.append(
                        issue.description
                    )

                    issue_lines.append("")

            self.issues_box.setPlainText(
                "\n".join(issue_lines)
            )

            # Recommendations

            rec_lines = []

            for recommendation in recommendations:

                rec_lines.append(
                    recommendation["title"]
                )

                for solution in recommendation[
                    "solutions"
                ]:

                    rec_lines.append(
                        f"• {solution}"
                    )

                rec_lines.append("")

            self.recommendations_box.setPlainText(
                "\n".join(rec_lines)
            )

            # Processes

            try:

                processes = (
                    self.ai.get_processes()
                )[:5]

                process_lines = []

                for process in processes:

                    process_lines.append(
                        f"{process['name']} | "
                        f"CPU: {process['cpu']}% | "
                        f"RAM: {process['ram']} MB"
                    )

                self.process_box.setPlainText(
                    "\n".join(process_lines)
                )

            except Exception:

                self.process_box.setPlainText(
                    "Processes unavailable."
                )

        except Exception as error:

            self.issues_box.setPlainText(
                str(error)
            )