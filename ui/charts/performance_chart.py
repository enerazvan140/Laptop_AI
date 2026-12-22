import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class PerformanceChart(QWidget):
    def __init__(
        self,
        title,
        series_names=None,
        colors=None,
        y_max=None,
        unit="",
        max_points=60,
        parent=None,
    ):
        super().__init__(parent)
        if max_points < 1:
            raise ValueError("max_points must be greater than zero")

        self.title = title
        self.series_names = list(series_names or [title])
        self.colors = list(colors or ["#3b82f6", "#f97316"])
        self.y_max = y_max
        self.unit = unit
        self.max_points = max_points
        self._values = {name: [] for name in self.series_names}

        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def add_value(self, value, series_name=None):
        name = series_name or self.series_names[0]
        if name not in self._values:
            raise ValueError(f"Unknown chart series: {name}")

        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Chart values must be finite numbers")

        values = self._values[name]
        values.append(number)
        del values[:-self.max_points]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(
            QRectF(10, 4, self.width() - 20, 26),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.title,
        )

        plot = QRectF(
            54,
            36,
            max(1, self.width() - 68),
            max(1, self.height() - 76),
        )
        values = [value for history in self._values.values() for value in history]
        maximum = self.y_max if self.y_max is not None else max(values, default=1)
        maximum = max(float(maximum), 1.0)
        minimum = 0.0

        painter.setFont(self.font())
        grid_pen = QPen(self.palette().color(self.foregroundRole()))
        grid_pen.setColor(QColor(grid_pen.color().red(), grid_pen.color().green(), grid_pen.color().blue(), 45))
        painter.setPen(grid_pen)
        for index in range(5):
            fraction = index / 4
            y = plot.bottom() - fraction * plot.height()
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            label = f"{maximum * fraction:.0f} {self.unit}".strip()
            painter.drawText(
                QRectF(0, y - 9, 48, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

        for series_index, name in enumerate(self.series_names):
            history = self._values[name]
            if not history:
                continue

            color = QColor(self.colors[series_index % len(self.colors)])
            painter.setPen(QPen(color, 2))
            path = QPainterPath()
            for index, value in enumerate(history):
                x_fraction = index / max(1, len(history) - 1)
                y_fraction = (value - minimum) / (maximum - minimum)
                point = QPointF(
                    plot.left() + x_fraction * plot.width(),
                    plot.bottom() - y_fraction * plot.height(),
                )
                if index == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            painter.drawPath(path)
            if len(history) == 1:
                painter.drawEllipse(point, 3, 3)

        legend_y = self.height() - 20
        legend_x = 54
        metrics = painter.fontMetrics()
        for index, name in enumerate(self.series_names):
            color = QColor(self.colors[index % len(self.colors)])
            painter.setPen(QPen(color, 3))
            painter.drawLine(QPointF(legend_x, legend_y), QPointF(legend_x + 14, legend_y))
            painter.setPen(self.palette().color(self.foregroundRole()))
            painter.drawText(
                QPointF(legend_x + 19, legend_y + metrics.ascent() / 2 - 1),
                name,
            )
            legend_x += 28 + metrics.horizontalAdvance(name)
