from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QLabel,
    QTabWidget
)
import time
from core.logger import Logger
from console_output import print_performance

from core.ai_engine import AIEngine

# Pagini UI
from ui.dashboard import DashboardPage
from ui.assistant_page import AssistantPage
from ui.settings_page import SettingsPage
from ui.history_Page import HistoryPage
from ui.monitoring_service import MonitoringService


class LaptopAI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.logger = Logger()
        self.logger.info("Application window initialized")
        self._close_pending = False

        self.setWindowTitle("Laptop AI")
        self.resize(1200, 800)

        t = time.perf_counter()
        self.ai = AIEngine()
        print_performance("AIEngine", time.perf_counter() - t)
        self.monitoring_service = MonitoringService(self.ai, self)

        t = time.perf_counter()
        self.init_ui()
        print_performance("init_ui", time.perf_counter() - t)

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        title = QLabel("Laptop AI")
        title.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            padding: 10px;
        """)

        layout.addWidget(title)

        self.tabs = QTabWidget()

        # Pagini
        t = time.perf_counter()
        self.dashboard_page = DashboardPage(
            self.ai,
            self.monitoring_service,
        )
        print_performance("Dashboard", time.perf_counter() - t)

        t = time.perf_counter()
        self.assistant_page = AssistantPage(
            self.ai,
            self.monitoring_service,
        )
        print_performance("Assistant", time.perf_counter() - t)

        t = time.perf_counter()
        self.history_page = HistoryPage(self.ai)
        self.history_page.set_refresh_interval(
            self.ai.get_refresh_interval()
        )
        print_performance("History", time.perf_counter() - t)

        t = time.perf_counter()
        self.settings_page = SettingsPage(self.ai)
        print_performance("Settings", time.perf_counter() - t)

        # Adaugam paginile in interfata
        self.tabs.addTab(self.dashboard_page, "Dashboard")
        self.tabs.addTab(self.assistant_page, "Assistant")
        self.tabs.addTab(self.history_page, "History")
        self.tabs.addTab(self.settings_page, "Settings")

        # Afisam tab-urile in fereastra
        layout.addWidget(self.tabs)

    def closeEvent(self, event):
        if not self.monitoring_service.stop():
            event.ignore()
            if not self._close_pending:
                self._close_pending = True
                self.monitoring_service.shutdown_complete.connect(
                    self.close
                )
            return

        if hasattr(self.ai, "close"):
            self.ai.close()
        self.logger.info("Application window closed")
        super().closeEvent(event)