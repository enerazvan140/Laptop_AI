from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QMessageBox,
    QFrame
)

from PySide6.QtCore import Signal, Slot

from ui.scrollable_page import create_scrollable_page
from ui.monitoring_service import MonitoringService
from utils.helpers import format_battery_time, format_percentage, safe_text


class AssistantPage(QWidget):
    analysis_updated = Signal()

    def __init__(self, ai, monitoring_service=None):
        super().__init__()

        self.ai = ai
        self._owns_monitoring_service = monitoring_service is None
        self.monitoring_service = (
            monitoring_service or MonitoringService(ai, self)
        )
        self._close_pending = False

        self.setup_ui()
        self.timer = self.monitoring_service.timer
        self.monitoring_service.report_updated.connect(
            self.on_refresh_data
        )
        self.monitoring_service.error.connect(
            self.on_refresh_error
        )

    def set_refresh_interval(self, interval):
        self.monitoring_service.set_refresh_interval(interval)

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
            main_layout,
        ) = create_scrollable_page(self)

        title = QLabel("🤖 Laptop AI Assistant")
        title.setStyleSheet("""
            font-size:24px;
            font-weight:bold;
            padding:10px;
        """)

        main_layout.addWidget(title)

        self.refresh_button = QPushButton("Refresh Analysis")
        self.refresh_button.clicked.connect(
            self.refresh_analysis
        )

        main_layout.addWidget(self.refresh_button)

        self.report_box = QTextEdit()
        self.report_box.setReadOnly(True)

        main_layout.addWidget(self.report_box)

        self.container = QWidget()
        self.issues_layout = QVBoxLayout(self.container)

        main_layout.addWidget(self.container)

    def refresh_analysis(self):
        self.monitoring_service.refresh()

    def start_refresh_worker(self):
        self.monitoring_service.refresh()

    @Slot(dict)
    def on_refresh_data(self, report):
        self.show_analysis(
            report["snapshot"],
            report["issues"],
            report["recommendations"],
        )

    @Slot(str)
    def on_refresh_error(self, error):
        logger = getattr(self.ai, "logger", None)
        if logger is not None:
            logger.error(f"Assistant refresh failed: {error}")
        self.report_box.setPlainText(f"Assistant error:\n\n{error}")

    def show_analysis(self, snapshot, issues, recommendations):
        self.clear_issue_widgets()
        self.report_box.setPlainText(
            self.build_report(snapshot, issues, recommendations)
        )
        self.build_issue_cards(issues, recommendations)
        self.analysis_updated.emit()

    def build_report(
        self,
        snapshot,
        issues,
        recommendations
    ):
        report = []

        report.append("=== SYSTEM OVERVIEW ===\n")

        report.append(f"CPU: {format_percentage(snapshot.cpu)}")
        report.append(f"RAM: {format_percentage(snapshot.ram)}")
        report.append(f"DISK: {format_percentage(snapshot.disk)}")

        battery_data = snapshot.battery or {}
        battery_percent = battery_data.get("percent")
        battery_text = (
            format_percentage(battery_percent)
            if battery_data.get("available", battery_percent is not None)
            and battery_percent is not None
            else "N/A"
        )
        report.append(f"BATTERY: {battery_text}")
        report.append(
            "BATTERY TIME: "
            f"{format_battery_time(battery_data.get('seconds_left'))}"
        )

        report.append("")

        report.append(
            f"Detected issues: {len(issues)}"
        )

        report.append("")

        for issue in issues:
            report.append(
                f"⚠ {safe_text(issue.title)}"
            )

        return "\n".join(report)

    def build_issue_cards(
        self,
        issues,
        recommendations
    ):
        if not issues:
            label = QLabel(
                "✅ No issues detected."
            )

            label.setStyleSheet("""
                font-size:16px;
                color:#00aa00;
                padding:10px;
            """)

            self.issues_layout.addWidget(label)
            return

        recommendations_by_code = {
            recommendation["code"]: recommendation
            for recommendation in recommendations
            if "code" in recommendation
        }

        for issue in issues:
            recommendation = recommendations_by_code.get(issue.code)
            if recommendation is None:
                recommendation = {
                    "title": issue.title,
                    "description": issue.description,
                    "solutions": [],
                }
            frame = QFrame()

            frame.setStyleSheet("""
                QFrame {
                    border:1px solid #444;
                    border-radius:8px;
                    padding:8px;
                }
            """)

            layout = QVBoxLayout(frame)

            title = QLabel(
                f"⚠ {recommendation['title']}"
            )

            title.setStyleSheet("""
                font-size:18px;
                font-weight:bold;
            """)

            layout.addWidget(title)

            description = QLabel(
                recommendation["description"]
            )

            description.setWordWrap(True)

            layout.addWidget(description)

            solutions = recommendation.get(
                "solutions",
                []
            )

            if solutions:
                solutions_title = QLabel(
                    "Recommendations:"
                )

                layout.addWidget(
                    solutions_title
                )

                for solution in solutions:
                    layout.addWidget(
                        QLabel(
                            f"• {solution}"
                        )
                    )

            has_action = bool(recommendation.get("action"))
            fix_button = QPushButton(
                "🔧 Fix Problem"
                if has_action
                else "No automatic fix available"
            )
            fix_button.setEnabled(has_action)

            if has_action:
                fix_button.clicked.connect(
                    lambda checked=False,
                    code=issue.code:
                    self.fix_issue(code)
                )

            layout.addWidget(fix_button)

            self.issues_layout.addWidget(
                frame
            )

    def fix_issue(self, issue_code):
        result = self.ai.fix_issue(
            issue_code
        )

        if result.get("success"):
            QMessageBox.information(
                self,
                "Laptop AI",
                result.get(
                    "message",
                    "Problem fixed."
                )
            )

        else:
            QMessageBox.warning(
                self,
                "Laptop AI",
                result.get(
                    "message",
                    "Fix failed."
                )
            )

        self.refresh_analysis()

    def clear_issue_widgets(self):
        while self.issues_layout.count():
            item = self.issues_layout.takeAt(0)

            if item is None:
                continue

            widget = item.widget()

            if widget:
                widget.deleteLater()