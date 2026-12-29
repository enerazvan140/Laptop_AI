from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

import app_ui
from core.models.snapshot import Snapshot


def test_main_window_builds_all_tabs_with_shared_ai(monkeypatch):
    app = QApplication.instance() or QApplication([])
    ai = SimpleNamespace(
        get_snapshot=lambda: Snapshot(),
        get_issues=lambda: [],
        get_recommendations=lambda: [],
        get_health_score=lambda: 100,
        get_system_status=lambda: "Excellent",
        get_processes=lambda: [],
        get_refresh_interval=lambda: 3000,
        get_capabilities=lambda: [],
        check_all_capabilities=lambda: [],
        history=SimpleNamespace(get_all=lambda: []),
        optimizer=SimpleNamespace(
            execute=lambda action: {"success": True, "message": action}
        ),
    )
    monkeypatch.setattr(app_ui, "AIEngine", lambda: ai)

    window = app_ui.LaptopAI()
    for page in (
        window.dashboard_page,
        window.assistant_page,
        window.history_page,
    ):
        page.timer.stop()

    assert window.tabs.count() == 4
    assert [
        window.tabs.tabText(index) for index in range(window.tabs.count())
    ] == ["Dashboard", "Assistant", "History", "Settings"]
    assert window.dashboard_page.ai is ai
    assert (
        window.dashboard_page.monitoring_service
        is window.assistant_page.monitoring_service
        is window.monitoring_service
    )
    assert window.monitoring_service.timer.interval() == 3000
    assert window.history_page.timer.interval() == 3000
    assert hasattr(
        window.settings_page,
        "capability_verify_button",
    )
    assert (
        window.settings_page.capability_verify_button.text()
        == "Verifică disponibilitatea"
    )
    window.close()
