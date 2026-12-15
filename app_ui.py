from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QLabel,
    QTabWidget
)
import time

from core.ai_engine import AIEngine

# Pagini UI
from ui.dashboard import DashboardPage
from ui.assistant_page import AssistantPage
from ui.settings_page import SettingsPage
from ui.history_Page import HistoryPage


class LaptopAI(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Laptop AI")
        self.resize(1200, 800)

        t = time.perf_counter()
        self.ai = AIEngine()
        print(f"[PERF] AIEngine: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        self.init_ui()
        print(f"[PERF] init_ui: {time.perf_counter() - t:.2f}s")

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
        self.dashboard_page = DashboardPage(self.ai)
        print(f"[PERF] Dashboard: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        self.assistant_page = AssistantPage(self.ai)
        print(f"[PERF] Assistant: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        self.history_page = HistoryPage(self.ai)
        print(f"[PERF] History: {time.perf_counter() - t:.2f}s")

        t = time.perf_counter()
        self.settings_page = SettingsPage(self.ai)
        print(f"[PERF] Settings: {time.perf_counter() - t:.2f}s")

        # Adaugam paginile in interfata
        self.tabs.addTab(self.dashboard_page, "Dashboard")
        self.tabs.addTab(self.assistant_page, "Assistant")
        self.tabs.addTab(self.history_page, "History")
        self.tabs.addTab(self.settings_page, "Settings")

        # Afisam tab-urile in fereastra
        layout.addWidget(self.tabs)

        layout.addWidget(self.tabs)