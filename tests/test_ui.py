import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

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
