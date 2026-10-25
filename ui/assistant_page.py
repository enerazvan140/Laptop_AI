from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QMessageBox,
    QScrollArea,
    QFrame
)

from PySide6.QtCore import QTimer


class AssistantPage(QWidget):
    def __init__(self, ai):
        super().__init__()

        self.ai = ai

        self.setup_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_analysis)
        self.timer.start(5000)

        self.refresh_analysis()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)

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

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.container = QWidget()
        self.issues_layout = QVBoxLayout(self.container)

        self.scroll_area.setWidget(self.container)

        main_layout.addWidget(self.scroll_area)

    def refresh_analysis(self):
        try:
            self.clear_issue_widgets()

            snapshot = self.ai.get_snapshot()
            issues = self.ai.get_issues()
            recommendations = self.ai.get_recommendations()

            self.report_box.setPlainText(
                self.build_report(
                    snapshot,
                    issues,
                    recommendations
                )
            )

            self.build_issue_cards(
                issues,
                recommendations
            )

        except Exception as error:
            self.report_box.setPlainText(
                f"Assistant error:\n\n{error}"
            )

    def build_report(
        self,
        snapshot,
        issues,
        recommendations
    ):
        report = []

        report.append("=== SYSTEM OVERVIEW ===\n")

        report.append(f"CPU: {snapshot.cpu:.1f}%")
        report.append(f"RAM: {snapshot.ram:.1f}%")
        report.append(f"DISK: {snapshot.disk:.1f}%")

        battery_percent = snapshot.battery.get(
            "percent",
            "N/A"
        )

        report.append(
            f"BATTERY: {battery_percent}%"
        )

        report.append("")

        report.append(
            f"Detected issues: {len(issues)}"
        )

        report.append("")

        for issue in issues:
            report.append(
                f"⚠ {issue.title}"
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

        for issue, recommendation in zip(
            issues,
            recommendations
        ):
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

            fix_button = QPushButton(
                "🔧 Fix Problem"
            )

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