from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QMessageBox,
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
        if (
            hasattr(self.ai, "has_auto_fix_actions")
            and not self.ai.has_auto_fix_actions()
        ):
            self.auto_fix_checkbox.setEnabled(False)
            self.auto_fix_checkbox.setText(
                "Enable Auto Fix (no safe actions configured)"
            )
            self.auto_fix_checkbox.setToolTip(
                "Automatic fixes are disabled until safe actions are implemented."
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
        self.auto_fix_checkbox.blockSignals(True)
        if hasattr(self.ai, "get_auto_fix"):
            self.auto_fix_checkbox.setChecked(
                self.ai.get_auto_fix()
            )
        else:
            self.auto_fix_checkbox.setChecked(False)
        self.auto_fix_checkbox.blockSignals(False)

        self.recommendation_checkbox.blockSignals(True)
        if hasattr(self.ai, "recommendations_enabled"):
            self.recommendation_checkbox.setChecked(
                self.ai.recommendations_enabled()
            )
        else:
            self.recommendation_checkbox.setChecked(True)
        self.recommendation_checkbox.blockSignals(False)

        if hasattr(self.ai, "get_refresh_interval"):
            interval = str(
                self.ai.get_refresh_interval()
            )

            self.refresh_combo.blockSignals(True)
            index = self.refresh_combo.findText(
                interval
            )

            if index < 0:
                self.refresh_combo.addItem(interval)
                index = self.refresh_combo.findText(interval)

            self.refresh_combo.setCurrentIndex(index)
            self.refresh_combo.blockSignals(False)

    # ----------------------------------
    # EVENTS
    # ----------------------------------

    def on_auto_fix_changed(self):
        previous = self.ai.get_auto_fix()
        try:
            self.ai.set_auto_fix(self.auto_fix_checkbox.isChecked())
        except (OSError, ValueError) as error:
            self.auto_fix_checkbox.blockSignals(True)
            self.auto_fix_checkbox.setChecked(previous)
            self.auto_fix_checkbox.blockSignals(False)
            QMessageBox.warning(
                self,
                "Settings could not be saved",
                f"Auto Fix setting was not changed: {error}",
            )

    def on_recommendations_changed(self):
        previous = self.ai.recommendations_enabled()
        try:
            self.ai.enable_recommendations(
                self.recommendation_checkbox.isChecked()
            )
        except (OSError, ValueError) as error:
            self.recommendation_checkbox.blockSignals(True)
            self.recommendation_checkbox.setChecked(previous)
            self.recommendation_checkbox.blockSignals(False)
            QMessageBox.warning(
                self,
                "Settings could not be saved",
                f"Recommendation setting was not changed: {error}",
            )

    def on_refresh_changed(self, value):
        interval = int(value)
        previous = (
            self.ai.get_refresh_interval()
            if hasattr(self.ai, "get_refresh_interval")
            else interval
        )
        try:
            if hasattr(self.ai, "set_refresh_interval"):
                self.ai.set_refresh_interval(interval)
        except (OSError, ValueError) as error:
            previous_text = str(previous)
            previous_index = self.refresh_combo.findText(previous_text)
            if previous_index < 0:
                self.refresh_combo.addItem(previous_text)
                previous_index = self.refresh_combo.findText(previous_text)
            self.refresh_combo.blockSignals(True)
            self.refresh_combo.setCurrentIndex(previous_index)
            self.refresh_combo.blockSignals(False)
            QMessageBox.warning(
                self,
                "Settings could not be saved",
                f"Refresh interval was not changed: {error}",
            )
            return

        window = self.window()
        monitoring_service = getattr(window, "monitoring_service", None)
        if monitoring_service is not None:
            monitoring_service.set_refresh_interval(interval)
        history_page = getattr(window, "history_page", None)
        if history_page is not None:
            history_page.set_refresh_interval(interval)
