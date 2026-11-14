from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QCheckBox,
    QComboBox,
    QGroupBox
)

from ui.scrollable_page import create_scrollable_page


class SettingsPage(QWidget):

    def __init__(self, ai):
        super().__init__()

        self.ai = ai

        self.setup_ui()
        self.load_settings()

    def setup_ui(self):

        self.scroll_area, self.content_widget, layout = (
            create_scrollable_page(self)
        )

        title = QLabel("Settings")

        title.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            padding: 10px;
        """)

        layout.addWidget(title)

        # ----------------------------------
        # AI SETTINGS
        # ----------------------------------

        ai_group = QGroupBox("AI Settings")

        ai_layout = QVBoxLayout()

        self.auto_fix_checkbox = QCheckBox(
            "Enable Auto Fix"
        )

        self.auto_fix_checkbox.stateChanged.connect(
            self.on_auto_fix_changed
        )

        ai_layout.addWidget(
            self.auto_fix_checkbox
        )

        self.recommendation_checkbox = QCheckBox(
            "Enable AI Recommendations"
        )

        self.recommendation_checkbox.stateChanged.connect(
            self.on_recommendations_changed
        )

        ai_layout.addWidget(
            self.recommendation_checkbox
        )

        ai_group.setLayout(ai_layout)

        layout.addWidget(ai_group)

        # ----------------------------------
        # REFRESH SETTINGS
        # ----------------------------------

        refresh_group = QGroupBox(
            "Refresh Settings"
        )

        refresh_layout = QVBoxLayout()

        refresh_layout.addWidget(
            QLabel("Refresh Interval")
        )

        self.refresh_combo = QComboBox()

        self.refresh_combo.addItems([
            "1000",
            "2000",
            "5000"
        ])

        self.refresh_combo.currentTextChanged.connect(
            self.on_refresh_changed
        )

        refresh_layout.addWidget(
            self.refresh_combo
        )

        refresh_group.setLayout(
            refresh_layout
        )

        layout.addWidget(
            refresh_group
        )

        layout.addStretch()

    def load_settings(self):

        if hasattr(self.ai, "get_auto_fix"):
            self.auto_fix_checkbox.setChecked(
                self.ai.get_auto_fix()
            )
        else:
            self.auto_fix_checkbox.setChecked(False)

        if hasattr(self.ai, "recommendations_enabled"):
            self.recommendation_checkbox.setChecked(
                self.ai.recommendations_enabled()
            )
        else:
            self.recommendation_checkbox.setChecked(True)

        if hasattr(self.ai, "get_refresh_interval"):
            interval = str(
                self.ai.get_refresh_interval()
            )

            index = self.refresh_combo.findText(
                interval
            )

            if index >= 0:
                self.refresh_combo.setCurrentIndex(
                    index
                )

    # ----------------------------------
    # EVENTS
    # ----------------------------------

    def on_auto_fix_changed(self):

        self.ai.set_auto_fix(
            self.auto_fix_checkbox.isChecked()
        )

    def on_recommendations_changed(self):

        self.ai.enable_recommendations(
            self.recommendation_checkbox.isChecked()
        )

    def on_refresh_changed(self, value):

        self.ai.set_refresh_interval(
            int(value)
        )