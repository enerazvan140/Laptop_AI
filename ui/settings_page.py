from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QMessageBox,
    QFrame,
    QTextEdit,
    QPushButton,
)
from PySide6.QtCore import QObject, QThread, Signal, Slot

from ui.scrollable_page import create_scrollable_page


class _CapabilityCheckWorker(QObject):
    completed = Signal(list)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, ai):
        super().__init__()
        self.ai = ai

    @Slot()
    def run(self):
        try:
            results = self.ai.check_all_capabilities()
        except (
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
        ) as error:
            self.failed.emit(str(error))
            self.finished.emit()
            return
        if not isinstance(results, list):
            self.failed.emit("Capability verification returned invalid results.")
            self.finished.emit()
            return
        self.completed.emit(results)
        self.finished.emit()


class SettingsPage(QWidget):

    def __init__(self, ai):
        super().__init__()

        self.ai = ai
        self._capability_thread = None
        self._capability_worker = None
        self._close_pending = False

        self.setup_ui()
        self.load_settings()
        self.load_capabilities()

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

        # ----------------------------------
        # CAPABILITY SETTINGS
        # ----------------------------------

        capability_group = QGroupBox(
            "Capacități și limitări"
        )
        capability_layout = QVBoxLayout()
        capability_layout.addWidget(QLabel(
            "Aici poți vedea ce funcționalități sunt implementate în "
            "Laptop_Ai și dacă sunt disponibile pe calculatorul tău."
        ))

        self.capability_status = QLabel(
            "Loading registered capabilities..."
        )
        self.capability_status.setWordWrap(True)
        capability_layout.addWidget(self.capability_status)

        self.capability_list_layout = QVBoxLayout()
        capability_layout.addLayout(self.capability_list_layout)

        self.capability_verify_button = QPushButton(
            "Verifică disponibilitatea"
        )
        self.capability_verify_button.clicked.connect(
            self.check_capabilities
        )
        capability_layout.addWidget(
            self.capability_verify_button
        )

        capability_group.setLayout(capability_layout)
        layout.addWidget(capability_group)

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

    def load_capabilities(self):
        getter = getattr(self.ai, "get_capabilities", None)
        if not callable(getter):
            self.capability_status.setText(
                "Informațiile despre capacități nu sunt disponibile."
            )
            self.capability_verify_button.setEnabled(False)
            return
        try:
            capabilities = getter()
        except (
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
        ) as error:
            self.capability_status.setText(
                f"Nu s-au putut încărca capacitățile: {error}"
            )
            self.capability_verify_button.setEnabled(False)
            return
        self._render_capabilities(capabilities)

    def _render_capabilities(self, capabilities):
        while self.capability_list_layout.count():
            item = self.capability_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not isinstance(capabilities, list) or not capabilities:
            self.capability_status.setText(
                "Nu există capacități înregistrate."
            )
            return

        valid_items = []
        invalid_items = []
        for capability in capabilities:
            if not isinstance(capability, dict):
                invalid_items.append(capability)
                continue
            valid_items.append(capability)
            self._render_capability_card(capability)

        if invalid_items:
            self.capability_status.setText(
                "Unele informații despre capacități sunt invalide."
            )
        else:
            self.capability_status.setText(
                f"{len(valid_items)} capacități înregistrate."
            )

    def _render_capability_card(self, capability):
        frame = QFrame()
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)

        name = str(capability.get("name") or "Capacitate necunoscută")
        capability_id = str(
            capability.get("capability_id") or "Necunoscut"
        )
        title = QLabel(f"{name} ({capability_id})")
        title.setStyleSheet("font-weight: bold")
        layout.addWidget(title)

        status = capability.get("status")
        status_text, status_color = self._format_status(status)
        status_label = QLabel(f"Stare: {status_text}")
        status_label.setStyleSheet(
            f"color: {status_color}; font-weight: bold"
        )
        layout.addWidget(status_label)

        reason = capability.get("reason")
        layout.addWidget(QLabel(
            f"Motiv: {reason if isinstance(reason, str) and reason else 'Necunoscut'}"
        ))

        implemented = capability.get("implemented")
        layout.addWidget(QLabel(
            "Implementată: "
            + ("Da" if implemented is True else "Nu" if implemented is False else "Necunoscut")
        ))

        verification = capability.get("verification_supported")
        layout.addWidget(QLabel(
            "Verificare disponibilă: "
            + ("Da" if verification is True else "Nu")
        ))

        rollback = capability.get("rollback_supported")
        layout.addWidget(QLabel(
            "Restaurare disponibilă: "
            + ("Da" if rollback is True else "Nu")
        ))

        permissions = capability.get("permissions")
        if isinstance(permissions, dict) and permissions:
            permission_text = ", ".join(
                f"{key}: {value}"
                for key, value in permissions.items()
            )
        else:
            permission_text = "Nu sunt indicate permisiuni suplimentare."
        layout.addWidget(QLabel(f"Permisiuni: {permission_text}"))

        limitations = capability.get("limitations")
        if isinstance(limitations, list):
            limitation_text = (
                "; ".join(str(item) for item in limitations)
                if limitations
                else "Nu sunt indicate limitări suplimentare."
            )
        else:
            limitation_text = "Limitări indisponibile."
        layout.addWidget(QLabel(f"Limitări: {limitation_text}"))

        self.capability_list_layout.addWidget(frame)

    @staticmethod
    def _format_status(status):
        if status == "available":
            return "Disponibilă", "#00aa00"
        if status == "unavailable":
            return "Indisponibilă", "#cc0000"
        return "Necunoscută", "#777777"

    def check_capabilities(self):
        if self._capability_thread is not None:
            if self._capability_thread.isRunning():
                return

        if not callable(getattr(self.ai, "check_all_capabilities", None)):
            self.capability_status.setText(
                "Verificarea capacităților nu este disponibilă."
            )
            return

        self.capability_verify_button.setEnabled(False)
        self.capability_status.setText(
            "Se verifică disponibilitatea capacităților..."
        )

        self._capability_thread = QThread(self)
        self._capability_worker = _CapabilityCheckWorker(self.ai)
        self._capability_worker.moveToThread(self._capability_thread)
        self._capability_thread.started.connect(self._capability_worker.run)
        self._capability_worker.completed.connect(
            self._on_capability_check_completed
        )
        self._capability_worker.failed.connect(
            self._on_capability_check_failed
        )
        self._capability_worker.finished.connect(
            self._capability_thread.quit
        )
        self._capability_worker.finished.connect(
            self._capability_worker.deleteLater
        )
        self._capability_thread.finished.connect(
            self._on_capability_thread_finished
        )
        self._capability_thread.finished.connect(
            self._capability_thread.deleteLater
        )
        self._capability_thread.start()

    @Slot(list)
    def _on_capability_check_completed(self, results):
        if self._close_pending:
            return
        self._render_capabilities(results)
        self.capability_status.setText(
            "Verificarea disponibilității a fost finalizată."
        )

    @Slot(str)
    def _on_capability_check_failed(self, message):
        if self._close_pending:
            return
        self.capability_status.setText(
            f"Eroare la verificarea capacităților: {message}"
        )

    @Slot()
    def _on_capability_thread_finished(self):
        self._capability_thread = None
        self._capability_worker = None
        self.capability_verify_button.setEnabled(True)
        if self._close_pending:
            self._close_pending = False
            super().close()

    def closeEvent(self, event):
        thread = self._capability_thread
        if thread is not None and thread.isRunning():
            event.ignore()
            if not self._close_pending:
                self._close_pending = True
                thread.requestInterruption()
            return
        super().closeEvent(event)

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
