import json

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QMessageBox,
    QFrame,
    QComboBox,
    QGroupBox,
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

        power_group = QGroupBox("Windows power plan")
        power_layout = QVBoxLayout(power_group)
        power_layout.addWidget(QLabel(
            "A change is applied only after you review and approve its details."
        ))
        self.power_plan_combo = QComboBox()
        power_layout.addWidget(self.power_plan_combo)
        self.power_plan_apply_button = QPushButton("Propose power plan change")
        self.power_plan_apply_button.clicked.connect(
            self.propose_selected_power_plan
        )
        power_layout.addWidget(self.power_plan_apply_button)
        self.power_plan_restore_button = QPushButton(
            "Restore previous verified plan"
        )
        self.power_plan_restore_button.clicked.connect(
            self.propose_power_plan_restore
        )
        power_layout.addWidget(self.power_plan_restore_button)
        self.power_plan_status = QLabel()
        self.power_plan_status.setWordWrap(True)
        power_layout.addWidget(self.power_plan_status)
        self.power_plan_result = QTextEdit()
        self.power_plan_result.setReadOnly(True)
        self.power_plan_result.setMaximumHeight(220)
        power_layout.addWidget(self.power_plan_result)
        main_layout.addWidget(power_group)
        self.refresh_power_plans()

    def refresh_power_plans(self):
        if not hasattr(self.ai, "get_power_plans"):
            self.power_plan_combo.setEnabled(False)
            self.power_plan_apply_button.setEnabled(False)
            self.power_plan_restore_button.setEnabled(False)
            self.power_plan_status.setText(
                "Windows action proposals are unavailable in this session."
            )
            return False

        try:
            plans = self.ai.get_power_plans()
            active = self.ai.get_active_power_plan()
        except (OSError, RuntimeError, ValueError) as error:
            self.power_plan_combo.setEnabled(False)
            self.power_plan_apply_button.setEnabled(False)
            self.power_plan_status.setText(
                f"Could not read Windows power plans: {error}"
            )
            self.power_plan_restore_button.setEnabled(False)
            return False

        self.power_plan_combo.blockSignals(True)
        self.power_plan_combo.clear()
        for plan in plans:
            self.power_plan_combo.addItem(
                f"{plan['name']} ({plan['guid']})",
                plan["guid"],
            )
        current_index = self.power_plan_combo.findData(active["guid"])
        if current_index >= 0:
            self.power_plan_combo.setCurrentIndex(current_index)
        self.power_plan_combo.blockSignals(False)
        self.power_plan_combo.setEnabled(bool(plans))
        self.power_plan_apply_button.setEnabled(bool(plans))
        self.power_plan_status.setText(
            f"Current active plan: {active['name']} ({active['guid']})"
        )
        self._refresh_restore_button()
        return True

    def _refresh_restore_button(self):
        if not hasattr(self.ai, "get_latest_reversible_power_plan_action"):
            self.power_plan_restore_button.setEnabled(False)
            return
        try:
            action = self.ai.get_latest_reversible_power_plan_action()
        except (OSError, RuntimeError, ValueError) as error:
            self.power_plan_restore_button.setEnabled(False)
            self.power_plan_status.setText(
                f"Could not check whether restoration is available: {error}"
            )
            return
        self.power_plan_restore_button.setEnabled(action is not None)

    def propose_selected_power_plan(self):
        target_guid = self.power_plan_combo.currentData()
        if target_guid is None:
            return
        try:
            proposal = self.ai.propose_power_plan_change(target_guid)
        except (OSError, RuntimeError, ValueError) as error:
            self.power_plan_result.setPlainText(
                f"Could not create action proposal: {error}"
            )
            return
        self._confirm_windows_action(proposal)

    def propose_power_plan_restore(self):
        try:
            action = self.ai.get_latest_reversible_power_plan_action()
            if action is None:
                self.power_plan_result.setPlainText(
                    "No verified power plan change is currently available to restore."
                )
                return
            proposal = self.ai.propose_power_plan_restore(action["action_id"])
        except (OSError, RuntimeError, ValueError) as error:
            self.power_plan_result.setPlainText(
                f"Could not create restoration proposal: {error}"
            )
            return
        self._confirm_windows_action(proposal)

    def _confirm_windows_action(self, proposal):
        current = proposal["current_value"]
        desired = proposal["desired_value"]
        permissions = proposal["permissions"]
        administrator = (
            "Administrator privileges required"
            if permissions.get("administrator_required")
            else "Standard-user operation; Windows policy may still deny it"
        )
        evidence = json.dumps(
            proposal.get("evidence", {}),
            ensure_ascii=False,
            indent=2,
        )
        baseline = json.dumps(
            proposal.get("baseline", {}),
            ensure_ascii=False,
            indent=2,
        )
        prompt = (
            f"Problem: {proposal['problem']}\n"
            f"Evidence:\n{evidence}\n\n"
            f"Reason for this action: {proposal['reason']}\n"
            f"Probable cause: {proposal['probable_cause']}\n\n"
            f"Current value: {current['name']} ({current['guid']})\n"
            f"Proposed value: {desired['name']} ({desired['guid']})\n\n"
            f"Expected benefit: {proposal['expected_benefits']}\n"
            f"Risks and side effects: {proposal['risks']}\n"
            f"Permissions: {administrator}\n"
            f"Execution: {proposal['method']}\n"
            f"Verification: {proposal['verification_method']}\n"
            f"Restoration: {proposal['restoration_method']}\n"
            f"Baseline sample: {baseline}\n\n"
            "Do you explicitly approve this exact change?"
        )
        answer = QMessageBox.question(
            self,
            "Review Windows action",
            prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        approved = answer == QMessageBox.StandardButton.Yes
        try:
            result = self.ai.execute_windows_action(
                proposal["action_id"],
                approved,
            )
            self.power_plan_result.setPlainText(
                json.dumps(result, ensure_ascii=False, indent=2, default=str)
            )
            refreshed = self.refresh_power_plans()
            status = (
                f"Action status: {result['status']} — {result['message']}"
            )
            if not refreshed:
                status += f"\n{self.power_plan_status.text()}"
            self.power_plan_status.setText(status)
        except (OSError, RuntimeError, ValueError) as error:
            self.power_plan_result.setPlainText(
                f"Action could not be completed: {error}"
            )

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