import json

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QTextEdit,
    QPushButton
)

from PySide6.QtCore import QTimer

from ui.scrollable_page import create_scrollable_page


class HistoryPage(QWidget):

    def __init__(self, ai):
        super().__init__()

        self.ai = ai

        self.setup_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(
            self.load_history
        )
        self.timer.start(5000)

        self.load_history()

    def set_refresh_interval(self, interval):
        if interval > 0:
            self.timer.start(interval)

    def setup_ui(self):

        self.scroll_area, self.content_widget, layout = (
            create_scrollable_page(self)
        )

        title = QLabel("History")
        title.setStyleSheet("""
            font-size:24px;
            font-weight:bold;
            padding:10px;
        """)

        layout.addWidget(title)

        self.refresh_button = QPushButton(
            "Refresh"
        )

        self.refresh_button.clicked.connect(
            self.load_history
        )

        layout.addWidget(
            self.refresh_button
        )

        self.history_box = QTextEdit()
        self.history_box.setReadOnly(True)

        layout.addWidget(
            self.history_box
        )

    def load_history(self):

        try:

            history = self.ai.history.get_all()

            if not history:

                self.history_box.setPlainText(
                    "No history available."
                )

                return

            lines = []
            if len(history) > 200:
                lines.append(
                    f"Showing the latest 200 of {len(history)} entries."
                )
                lines.append("")

            for item in reversed(history[-200:]):

                lines.append(
                    f"[{item['timestamp']}]"
                )

                lines.append(
                    f"Action: {item['action']}"
                )

                lines.append(
                    "Details: "
                    + (
                        json.dumps(
                            item["details"],
                            ensure_ascii=False,
                            indent=2,
                            default=str,
                        )
                        if isinstance(item["details"], (dict, list))
                        else str(item["details"])
                    )
                )

                lines.append(
                    "-" * 40
                )

            self.history_box.setPlainText(
                "\n".join(lines)
            )

        except Exception as error:

            self.history_box.setPlainText(
                str(error)
            )