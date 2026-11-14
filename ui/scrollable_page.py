from PySide6.QtWidgets import QLayout, QScrollArea, QVBoxLayout, QWidget


def create_scrollable_page(
    page: QWidget,
) -> tuple[QScrollArea, QWidget, QVBoxLayout]:
    scroll_area = QScrollArea(page)
    scroll_area.setWidgetResizable(True)

    content_widget = QWidget()
    content_layout = QVBoxLayout(content_widget)
    content_layout.setSizeConstraint(
        QLayout.SizeConstraint.SetMinimumSize
    )
    scroll_area.setWidget(content_widget)

    page_layout = QVBoxLayout(page)
    page_layout.setContentsMargins(0, 0, 0, 0)
    page_layout.addWidget(scroll_area)

    return scroll_area, content_widget, content_layout
