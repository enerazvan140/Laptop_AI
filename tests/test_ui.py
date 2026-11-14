import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from core.models.issue import Issue
from core.models.snapshot import Snapshot
from ui.assistant_page import AssistantPage
from ui.dashboard import DashboardPage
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


def test_dashboard_refreshes_metrics_recommendations_and_processes(qt_app):
    page = DashboardPage(make_ai())
    page.timer.stop()

    assert page.health_label.text() == "Health Score: 80%"
    assert page.cpu_label.text() == "CPU: 12.5%"
    assert page.battery_bar.value() == 80
    assert "CPU high" in page.issues_box.toPlainText()
    assert "Close unused apps." in page.recommendations_box.toPlainText()
    assert "worker" in page.process_box.toPlainText()

    page.run_action("OPTIMIZE_MEMORY")
    assert page.last_action_label.text() == "Last Action: Ran OPTIMIZE_MEMORY"
    page.close()


def test_assistant_page_formats_report_and_creates_issue_card(qt_app):
    page = AssistantPage(make_ai())
    page.timer.stop()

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
