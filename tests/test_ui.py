import os
import threading
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from core.models.issue import Issue
from core.models.snapshot import Snapshot
from ui.assistant_page import AssistantPage
from ui.charts.network_chart import NetworkChart
from ui.dashboard import DashboardPage
from ui.monitoring_service import MonitoringWorker
from ui.history_Page import HistoryPage
from ui.settings_page import SettingsPage


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


def make_ai():
    return SimpleNamespace(
        get_snapshot=lambda: Snapshot(
            cpu=12.5,
            ram=30,
            disk=40,
            battery={"percent": 80},
        ),
        get_issues=lambda: [Issue("HIGH_CPU", "CPU high", "Busy", "high")],
        get_recommendations=lambda: [
            {"title": "Reduce load", "description": "Close apps.", "solutions": ["Close unused apps."]}
        ],
        get_health_score=lambda: 80,
        get_system_status=lambda: "Good",
        get_processes=lambda: [
            {"name": "worker", "cpu": 5, "ram": 10}
        ],
        execute_action=lambda action: {"success": True, "message": f"Ran {action}"},
        history=SimpleNamespace(get_all=lambda: []),
        optimizer=SimpleNamespace(
            execute=lambda action: {"success": True, "message": f"Ran {action}"}
        ),
    )


def wait_for_signal(signal):
    loop = QEventLoop()
    signal.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    signal.disconnect(loop.quit)


def wait_until(predicate):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    timer.start(10)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    timer.stop()


def test_dashboard_refreshes_metrics_recommendations_and_processes(qt_app):
    page = DashboardPage(make_ai())
    page.timer.stop()
    wait_for_signal(page.data_updated)
    wait_until(lambda: "worker" in page.process_box.toPlainText())

    assert page.health_label.text() == "Health Score: 80%"
    assert page.cpu_label.text() == "CPU: 12.5%"
    assert page.battery_bar.value() == 80
    assert page.cpu_chart._values["CPU usage"] == [12.5]
    assert page.ram_chart._values["RAM usage"] == [30]
    assert page.disk_chart._values["Disk usage"] == [40]
    assert page.battery_chart._values["Battery level"] == [80]
    assert page.network_chart._values == {"Download": [0], "Upload": [0]}
    assert "CPU high" in page.issues_box.toPlainText()
    assert "Close unused apps." in page.recommendations_box.toPlainText()
    assert "worker" in page.process_box.toPlainText()

    page.run_action("OPTIMIZE_MEMORY")
    assert page.last_action_label.text() == "Last Action: Ran OPTIMIZE_MEMORY"
    page.close()
    assert not page.monitoring_service.is_running


def test_action_result_is_complete_statusful_and_preserved_across_refresh(qt_app, monkeypatch):
    ai = make_ai()
    calls = []

    def execute_action(action):
        calls.append(action)
        if action == "FLUSH_DNS":
            return {
                "success": False,
                "message": "DNS flush was denied",
                "details": {"exit_code": 5, "output": ["denied"]},
            }
        return {
            "success": True,
            "message": f"Ran {action}",
            "details": {"action": action},
        }

    ai.execute_action = execute_action
    monkeypatch.setattr(
        "ui.dashboard.QMessageBox.question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )

    page = DashboardPage(ai)
    page.timer.stop()

    page.run_action("OPTIMIZE_MEMORY")
    assert "Status: Success" in page.action_result_box.toPlainText()
    assert '"details"' in page.action_result_box.toPlainText()

    memory_result = page.action_result_box.toPlainText()
    page.on_dashboard_data({
        "snapshot": Snapshot(),
        "issues": [],
        "recommendations": [],
        "health": 100,
        "status": "Excellent",
    })
    assert page.action_result_box.toPlainText() == memory_result

    page.run_action("CLEAR_TEMP")
    assert "Status: Success" in page.action_result_box.toPlainText()

    page.run_action("FLUSH_DNS")
    dns_result = page.action_result_box.toPlainText()
    assert "Status: Failed" in dns_result
    assert "DNS flush was denied" in dns_result
    assert '"exit_code": 5' in dns_result
    assert calls == ["OPTIMIZE_MEMORY", "CLEAR_TEMP", "FLUSH_DNS"]

    page.close()


def test_network_chart_uses_monitor_speed_values(qt_app, capsys):
    chart = NetworkChart()
    chart.update_snapshot({
        "network": {
            "available": True,
            "download_speed": 2048,
            "upload_speed": 512,
        }
    })

    assert chart._values == {"Download": [2], "Upload": [0.5]}
    assert capsys.readouterr().out == "Download: 2.0 | Upload: 0.5\n"
    chart.close()


def test_network_chart_prints_zero_when_unavailable(qt_app, capsys):
    chart = NetworkChart()
    chart.update_snapshot({"network": {"available": False}})

    assert capsys.readouterr().out == "Download: 0.0 | Upload: 0.0\n"
    assert chart._values == {"Download": [], "Upload": []}
    chart.close()


def test_dashboard_success_message_is_printed_only_once(qt_app, capsys):
    page = DashboardPage(make_ai())
    page.timer.stop()
    updates = []
    page.data_updated.connect(lambda: updates.append(True))
    wait_for_signal(page.data_updated)

    message = "[Dashboard] Interfata actualizata cu succes"
    assert capsys.readouterr().out.count(message) == 1

    report = page.monitoring_service.latest_report
    page.on_dashboard_data(report)
    page.on_dashboard_data(report)

    assert capsys.readouterr().out == (
        "Download: 0.0 | Upload: 0.0\n"
        "Download: 0.0 | Upload: 0.0\n"
    )
    assert len(updates) == 3
    page.close()


def test_dashboard_worker_runs_enabled_auto_fix_before_refresh(qt_app):
    calls = []

    class FakeAI:
        def get_auto_fix(self):
            return True

        def reset_fixed_issues(self, issues):
            calls.append("reset")

        def auto_fix(self, issues):
            calls.append("auto_fix")
            return []

        def get_system_report(self):
            calls.append("report")
            return {
                "snapshot": Snapshot(),
                "issues": [],
                "recommendations": [],
                "health": 100,
                "status": "Excellent",
            }

        def get_processes(self):
            calls.append("processes")
            return []

    worker = MonitoringWorker(FakeAI())
    worker.run()

    assert calls == ["report", "reset", "auto_fix", "processes"]


def test_dashboard_worker_emits_report_before_collecting_processes(qt_app):
    calls = []

    class FakeAI:
        def get_system_report(self):
            return {
                "snapshot": Snapshot(),
                "issues": [],
                "recommendations": [],
                "health": 100,
                "status": "Excellent",
            }

        def get_processes(self):
            calls.append("processes")
            return []

    worker = MonitoringWorker(FakeAI())
    worker.report_ready.connect(lambda report: calls.append("report"))
    worker.run()

    assert calls == ["report", "processes"]


def test_assistant_page_formats_report_and_creates_issue_card(qt_app):
    page = AssistantPage(make_ai())
    page.timer.stop()
    wait_for_signal(page.analysis_updated)

    assert "CPU: 12.5%" in page.report_box.toPlainText()
    assert "Detected issues: 1" in page.report_box.toPlainText()
    assert page.issues_layout.count() == 1

    report = page.build_report(Snapshot(), [], [])
    assert "Detected issues: 0" in report
    page.close()


def test_assistant_requires_explicit_approval_for_power_plan_change(
    qt_app, monkeypatch
):
    ai = make_ai()
    calls = []
    started = threading.Event()
    release = threading.Event()
    action_thread_ids = []
    plan = {"guid": "11111111-1111-1111-1111-111111111111", "name": "Balanced"}
    proposal = {
        "action_id": "proposal-1",
        "problem": "User requested a power plan change.",
        "evidence": {"active_power_plan": plan},
        "probable_cause": "User request",
        "reason": "The user requested a power plan change.",
        "current_value": plan,
        "desired_value": {
            "guid": "22222222-2222-2222-2222-222222222222",
            "name": "Power saver",
        },
        "permissions": {"administrator_required": False},
        "method": "fixed powercfg call",
        "verification_method": "read active scheme twice",
        "restoration_method": "reactivate saved value",
        "expected_benefits": "Power policy changes.",
        "risks": "Battery and performance behavior may change.",
        "baseline": {"available": False},
    }
    ai.get_power_plans = lambda: [plan, proposal["desired_value"]]
    ai.get_active_power_plan = lambda: plan
    ai.get_latest_reversible_power_plan_action = lambda: None
    ai.propose_power_plan_change = lambda guid: (
        calls.append(("propose", guid)) or proposal
    )
    def execute_windows_action(action_id, approved):
        calls.append(("execute", action_id, approved))
        if approved:
            action_thread_ids.append(threading.get_ident())
            started.set()
            release.wait(timeout=2)
        return {
            "status": "refused" if not approved else "verified",
            "message": "Recorded",
        }

    ai.execute_windows_action = execute_windows_action
    answers = iter([
        QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    ])
    monkeypatch.setattr(
        "ui.assistant_page.QMessageBox.question",
        lambda *args, **kwargs: next(answers),
    )

    page = AssistantPage(ai)
    page.timer.stop()
    page.power_plan_combo.setCurrentIndex(1)
    page.propose_selected_power_plan()
    wait_for_signal(page.windows_action_finished)
    page.power_plan_combo.setCurrentIndex(1)
    main_thread_id = threading.get_ident()
    page.propose_selected_power_plan()
    assert started.wait(timeout=1)
    assert action_thread_ids[0] != main_thread_id
    release.set()
    wait_for_signal(page.windows_action_finished)

    assert calls == [
        ("propose", proposal["desired_value"]["guid"]),
        ("execute", "proposal-1", False),
        ("propose", proposal["desired_value"]["guid"]),
        ("execute", "proposal-1", True),
    ]
    assert "Action status: verified" in page.power_plan_status.text()
    page.close()


def test_assistant_displays_bounded_investigation_summary(qt_app):
    ai = make_ai()
    page = AssistantPage(ai)
    page.timer.stop()

    page.show_investigations([
        {
            "issue_code": "HIGH_CPU",
            "confidence": "medium",
            "status": "completed",
            "explanation": "Multiple CPU samples were above the existing threshold.",
            "probable_cause": {"cause": "Sustained processor workload"},
            "possible_causes": [{"cause": "A process may contribute"}],
            "missing_data": ["A longer CPU history is useful."],
        }
    ])

    assert "HIGH_CPU: completed" in page.investigation_status.text()
    assert "confidence: medium" in page.investigation_status.text()
    assert "Sustained processor workload" in page.investigation_details.toPlainText()
    assert "Missing data" in page.investigation_details.toPlainText()
    page.close()


def test_history_page_shows_empty_and_populated_history(qt_app):
    ai = make_ai()
    history_page = HistoryPage(ai)
    history_page.timer.stop()
    assert history_page.history_box.toPlainText() == "No history available."

    ai.history.get_all = lambda: [
        {"timestamp": "now", "action": "ACTION", "details": "cleanup"}
    ]
    history_page.load_history()
    assert "Action: ACTION" in history_page.history_box.toPlainText()
    assert "Details: cleanup" in history_page.history_box.toPlainText()
    history_page.close()


def test_settings_page_keeps_ai_reference(qt_app):
    ai = make_ai()
    page = SettingsPage(ai)

    assert page.ai is ai
    page.close()


def test_settings_page_displays_saved_custom_refresh_interval(qt_app):
    class SettingsAI:
        def __init__(self):
            self.interval = 3000

        def get_auto_fix(self):
            return False

        def has_auto_fix_actions(self):
            return True

        def recommendations_enabled(self):
            return True

        def get_refresh_interval(self):
            return self.interval

        def set_refresh_interval(self, interval):
            self.interval = interval

        def set_auto_fix(self, enabled):
            pass

        def enable_recommendations(self, enabled):
            pass

    ai = SettingsAI()
    page = SettingsPage(ai)

    assert page.refresh_combo.currentText() == "3000"
    assert ai.get_refresh_interval() == 3000
    page.close()


def test_settings_capabilities_load_metadata_without_readonly_checks(qt_app):
    ai = make_ai()
    calls = []
    ai.get_capabilities = lambda: (
        calls.append("metadata")
        or [
            {
                "capability_id": "power_plan.change",
                "name": "Change active power plan",
                "implemented": True,
                "status": "unknown",
                "reason": "Metadata only.",
                "permissions": {"administrator_required": False},
                "limitations": ["The alternative plan is not checked yet."],
                "verification_supported": True,
                "rollback_supported": True,
                "evidence": [],
            }
        ]
    )
    ai.check_all_capabilities = lambda: calls.append("check")

    page = SettingsPage(ai)

    assert "1 capacități înregistrate" in page.capability_status.text()
    labels = [label.text() for label in page.findChildren(QLabel)]
    assert any("Change active power plan" in text for text in labels)
    assert any("Necunoscută" in text for text in labels)
    assert any("Metadata only." in text for text in labels)
    assert any("Aici poți vedea" in text for text in labels)
    assert calls == ["metadata"]
    page.close()


def test_settings_capabilities_display_available_unavailable_unknown_and_invalid(
    qt_app,
):
    ai = make_ai()
    ai.get_capabilities = lambda: [
        {
            "capability_id": "one",
            "name": "Available",
            "implemented": True,
            "status": "available",
            "reason": "Alternative found.",
            "permissions": {"scope": "power"},
            "limitations": ["Execution is not guaranteed."],
            "verification_supported": True,
            "rollback_supported": False,
            "evidence": [],
        },
        {
            "capability_id": "two",
            "name": "Unavailable",
            "implemented": True,
            "status": "unavailable",
            "reason": "Platform condition.",
            "permissions": {},
            "limitations": ["Non-Windows platform."],
            "verification_supported": True,
            "rollback_supported": False,
            "evidence": [],
        },
        {
            "capability_id": "three",
            "name": "Unknown",
            "implemented": True,
            "status": "unknown",
            "reason": "No check.",
            "permissions": {},
            "limitations": [],
            "verification_supported": True,
            "rollback_supported": False,
            "evidence": [],
        },
        {
            "capability_id": "four",
            "name": "Invalid",
            "implemented": True,
            "status": "invalid",
            "reason": "Invalid status.",
            "permissions": {},
            "limitations": [],
            "verification_supported": False,
            "rollback_supported": False,
            "evidence": [],
        },
    ]

    page = SettingsPage(ai)
    texts = [label.text() for label in page.findChildren(QLabel)]

    assert "Stare: Disponibilă" in texts
    assert "Stare: Indisponibilă" in texts
    assert "Stare: Necunoscută" in texts
    assert "Stare: Necunoscută" in texts
    assert "Alternative found." in "\n".join(texts)
    assert "Execution is not guaranteed." in "\n".join(texts)
    page.close()


def test_settings_manual_capability_check_is_threaded_and_read_only(
    qt_app,
):
    ai = make_ai()
    calls = []
    mutator_calls = []
    started = threading.Event()
    release = threading.Event()
    ai.get_capabilities = lambda: [{
        "capability_id": "power_plan.change",
        "name": "Change power plan",
        "implemented": True,
        "status": "unknown",
        "reason": "Not checked.",
        "permissions": {},
        "limitations": [],
        "verification_supported": True,
        "rollback_supported": False,
        "evidence": [],
    }]

    def check_all():
        calls.append("check_all")
        started.set()
        release.wait(timeout=2)
        return [{
            "capability_id": "power_plan.change",
            "name": "Change power plan",
            "implemented": True,
            "status": "available",
            "reason": "Alternative plan found.",
            "permissions": {"administrator_required": False},
            "limitations": ["Execution is not guaranteed."],
            "verification_supported": True,
            "rollback_supported": False,
            "evidence": [],
        }]

    ai.check_all_capabilities = check_all
    ai.execute_windows_action = lambda *args: mutator_calls.append(
        "execute_windows_action"
    )
    ai.propose_power_plan_change = lambda *args: mutator_calls.append(
        "propose_power_plan_change"
    )
    ai.propose_power_plan_restore = lambda *args: mutator_calls.append(
        "propose_power_plan_restore"
    )

    page = SettingsPage(ai)
    page.check_capabilities()

    assert started.wait(timeout=1)
    assert calls == ["check_all"]
    assert not page.capability_verify_button.isEnabled()
    release.set()
    wait_until(lambda: page._capability_thread is None)

    texts = [label.text() for label in page.findChildren(QLabel)]
    assert "Stare: Disponibilă" in texts
    assert page.capability_verify_button.isEnabled()
    assert mutator_calls == []
    page.close()


def test_settings_manual_check_prevents_duplicates_and_handles_error(
    qt_app,
):
    ai = make_ai()
    started = threading.Event()
    release = threading.Event()

    ai.get_capabilities = lambda: []

    def check_all():
        started.set()
        release.wait(timeout=2)
        raise OSError("Capability check failed")

    ai.check_all_capabilities = check_all
    page = SettingsPage(ai)

    page.check_capabilities()
    assert started.wait(timeout=1)
    assert not page.capability_verify_button.isEnabled()

    page.check_capabilities()
    release.set()
    wait_until(lambda: page._capability_thread is None)

    assert "Eroare la verificarea capacităților" in (
        page.capability_status.text()
    )
    assert page.capability_verify_button.isEnabled()
    page.close()


def test_settings_close_during_capability_check_waits_without_forcing_thread(
    qt_app,
):
    ai = make_ai()
    release = threading.Event()
    started = threading.Event()
    ai.get_capabilities = lambda: []

    def check_all():
        started.set()
        release.wait(timeout=2)
        return []

    ai.check_all_capabilities = check_all
    page = SettingsPage(ai)
    page.check_capabilities()
    assert started.wait(timeout=1)

    page.close()
    release.set()
    wait_until(lambda: page._capability_thread is None)

    assert page._capability_thread is None
    assert page._capability_worker is None


def test_every_page_has_scrollable_content(qt_app):
    ai = make_ai()
    pages = [
        DashboardPage(ai),
        AssistantPage(ai),
        HistoryPage(ai),
        SettingsPage(ai),
    ]

    for page in pages:
        if hasattr(page, "timer"):
            page.timer.stop()

        assert page.scroll_area.widgetResizable()
        assert page.scroll_area.widget() is page.content_widget
        assert page.content_widget.layout() is not None
        page.close()
