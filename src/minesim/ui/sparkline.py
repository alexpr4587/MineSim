"""Small reusable sparkline widget for history graphs.

The widget paints a simple line/area chart from a list of numbers. It is
used by the Records tab now and by the script feedback panel later.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from minesim.ui.theme import ACCENT, BACKGROUND, GRID

__all__ = ["Sparkline"]


class Sparkline(QWidget):
    """A tiny line chart; call :meth:`set_series` to update the data."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        parent = kwargs.pop("parent", None)
        height = kwargs.pop("height", 60)
        if kwargs:
            raise TypeError(f"unexpected arguments: {sorted(kwargs)}")
        super().__init__(parent)
        self._series: list[float] = []
        self._color = QColor(ACCENT)
        if height is not None:
            self.setFixedHeight(max(40, int(height)))
        self.setObjectName("sparkline")

    @property
    def series(self) -> list[float]:
        """The current data series."""
        return list(self._series)

    def set_series(self, series: Any) -> None:
        """Replace the data series with an iterable of numbers."""
        values: list[float] = []
        for value in series or ():
            try:
                values.append(float(value))
            except (TypeError, ValueError):
                values.append(0.0)
        self._series = values
        self.update()

    def set_color(self, color: Any) -> None:
        """Set the line colour (a colour name or QColor)."""
        self._color = QColor(color)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(240, max(40, self.minimumHeight()))

    def paintEvent(self, event: Any) -> None:  # noqa: N802, ARG002
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(BACKGROUND))
        painter.setPen(QPen(QColor(GRID), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        values = self._series
        if len(values) < 2:
            painter.setPen(QPen(QColor(GRID), 1))
            painter.drawLine(4, self.height() // 2, self.width() - 4, self.height() // 2)
            return
        peak = max(max(values), 1.0)
        left, top = 4.0, 4.0
        width = max(1.0, self.width() - 8.0)
        height = max(1.0, self.height() - 8.0)
        step = width / float(len(values) - 1)
        points = [
            QPointF(left + index * step, top + height - (value / peak) * height)
            for index, value in enumerate(values)
        ]
        area = QPolygonF(
            [QPointF(left, top + height), *points, QPointF(left + width, top + height)]
        )
        fill = QColor(self._color)
        fill.setAlpha(60)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(area)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(self._color, 2))
        painter.drawPolyline(QPolygonF(points))
