"""First-run guide overlay: pulsing outline plus a small text bubble.

The guide itself lives in :mod:`minesim.core.tutorial`; this module only
puts a friendly bubble next to the highlighted widget and offers Skip
step / Dismiss guide buttons. It never blocks the rest of the UI.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from minesim.ui.theme import ACCENT, BACKGROUND, BUTTON_BORDER, TEXT, TEXT_DIM

__all__ = ["TutorialOverlay"]


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class _PulseOutline(QWidget):
    """A transparent widget painting a pulsing rounded outline."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("tutorial_highlight")
        self._phase = 0

    def pulse(self) -> None:
        """Advance the pulse animation by one frame."""
        self._phase = (self._phase + 1) % 40
        self.update()

    def paintEvent(self, event: Any) -> None:  # noqa: N802, ARG002
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        wave = abs(20 - self._phase) / 20.0
        color = QColor(ACCENT)
        color.setAlpha(140 + int(100 * wave))
        pen = QPen(color, 3 + int(2 * wave))
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -3, -3), 8, 8)


class TutorialOverlay(QFrame):
    """The guide bubble; owns the pulsing highlight widget."""

    dismissed = Signal()

    def __init__(
        self,
        game: Any = None,
        parent: QWidget | None = None,
        resolver: Callable[[str], QWidget | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.game = game
        self.resolver = resolver
        self._step_id: str = ""
        self.setObjectName("tutorial_overlay")
        self.setStyleSheet(
            "QFrame#tutorial_overlay {"
            f" background-color: {BACKGROUND};"
            f" border: 2px solid {ACCENT};"
            " border-radius: 8px;"
            " }"
            " QLabel { border: none; background: transparent; }"
            " QPushButton {"
            f" background-color: {BACKGROUND}; color: {TEXT};"
            f" border: 1px solid {BUTTON_BORDER}; border-radius: 4px; padding: 3px 9px;"
            " }"
            f" QPushButton:hover {{ border-color: {ACCENT}; }}"
        )
        self.setFixedWidth(330)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(6)
        self.step_label = QLabel("", self)
        self.step_label.setObjectName("tutorial_text")
        self.step_label.setWordWrap(True)
        self.step_label.setStyleSheet(f"color: {TEXT}; font-size: 12px;")
        layout.addWidget(self.step_label)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.step_number_label = QLabel("", self)
        self.step_number_label.setStyleSheet(f"color: {TEXT_DIM};")
        row.addWidget(self.step_number_label, 1)
        self.skip_button = QPushButton("Skip step", self)
        self.skip_button.setObjectName("tutorial_skip")
        self.skip_button.clicked.connect(self.skip)
        row.addWidget(self.skip_button)
        self.dismiss_button = QPushButton("Dismiss", self)
        self.dismiss_button.setObjectName("tutorial_dismiss")
        self.dismiss_button.setToolTip("Hide the guide for this game")
        self.dismiss_button.clicked.connect(self.dismiss)
        row.addWidget(self.dismiss_button)
        layout.addLayout(row)
        self._highlight = _PulseOutline(parent if parent is not None else self)
        self._highlight.hide()
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(45)
        self._pulse_timer.timeout.connect(self._on_pulse)
        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(150)
        self._sync_timer.timeout.connect(self.sync)
        self._sync_timer.start()
        self.hide()

    # -- service access ------------------------------------------------------

    def set_game(self, game: Any) -> None:
        """Attach a (new) game and sync."""
        self.game = game
        self.sync()

    @property
    def service(self) -> Any:
        """The tutorial service, when a game is attached."""
        return _get(self.game, "tutorial") or _get(self.game, "tutorial_service")

    @property
    def step_id(self) -> str:
        """The id of the step currently shown (empty when hidden)."""
        return self._step_id

    # -- flow ----------------------------------------------------------------

    def start_if_new(self, is_new_game: bool = True) -> None:
        """Start the guide for a brand-new game and show step one."""
        service = self.service
        if service is None:
            return
        try:
            started = service.maybe_start(bool(is_new_game))
        except Exception:
            started = False
        if started:
            self.sync()

    def sync(self) -> None:
        """Show/hide the bubble to match the tutorial service state."""
        service = self.service
        if service is None:
            self.hide_step()
            return
        step = _get(service, "current_step")
        if step is None or not bool(_get(service, "active", False)):
            self.hide_step()
            return
        self.show_step(step)

    def show_step(self, step: Any) -> None:
        """Display ``step`` and highlight its target widget."""
        self._step_id = str(_get(step, "id", "") or "")
        text = str(_get(step, "text", "") or "")
        self.step_label.setText(text)
        index = 0
        service = self.service
        try:
            index = int(_get(service, "step_index", 0)) + 1
            total = len(list(_get(service, "steps", []) or []))
        except Exception:
            total = 0
        self.step_number_label.setText(f"Step {index}/{total}" if total else "")
        self._position(step)
        self.show()
        self.raise_()
        self._highlight.show()
        self._highlight.raise_()
        self._pulse_timer.start()
        self._update_highlight()

    def hide_step(self) -> None:
        """Hide both the bubble and the outline."""
        self._step_id = ""
        self._pulse_timer.stop()
        self._highlight.hide()
        self.hide()

    def skip(self) -> None:
        """Skip the current step."""
        service = self.service
        if service is None:
            return
        try:
            service.skip_step()
        except Exception:
            pass
        self.sync()

    def dismiss(self) -> None:
        """Dismiss the whole guide for this game."""
        service = self.service
        if service is not None:
            try:
                service.dismiss()
            except Exception:
                pass
        self.hide_step()
        self.dismissed.emit()

    # -- positioning ---------------------------------------------------------

    def target_widget(self, step: Any) -> QWidget | None:
        """Resolve the step's highlighted widget by object name."""
        name = str(_get(step, "highlight", "") or "")
        if not name:
            return None
        if self.resolver is not None:
            try:
                widget = self.resolver(name)
            except Exception:
                widget = None
            if widget is not None:
                return widget
        window = self.window()
        if window is not None:
            try:
                found = window.findChild(QWidget, name)
            except Exception:
                found = None
            if found is not None:
                return found
        return None

    def _window_rect(self, target: QWidget) -> QRect | None:
        window = self.window()
        if window is None or target is None:
            return None
        try:
            top_left = target.mapTo(window, QPoint(0, 0))
            return QRect(top_left, target.size())
        except Exception:
            return None

    def _position(self, step: Any) -> None:
        window = self.window()
        if window is None:
            return
        self.adjustSize()
        target = self.target_widget(step)
        rect = self._window_rect(target) if target is not None else None
        width = self.width()
        height = self.height()
        if rect is None or rect.width() <= 0:
            x = max(12, (window.width() - width) // 2)
            y = max(60, window.height() // 2 - height // 2)
        else:
            if rect.center().x() < window.width() // 2:
                x = rect.right() + 14
            else:
                x = rect.left() - width - 14
            x = min(max(8, x), max(8, window.width() - width - 8))
            y = rect.center().y() - height // 2
            y = min(max(48, y), max(48, window.height() - height - 8))
        self.move(x, y)
        self._update_highlight()

    def _update_highlight(self) -> None:
        service = self.service
        step = _get(service, "current_step")
        if step is None or not self.isVisible():
            self._highlight.hide()
            return
        target = self.target_widget(step)
        rect = self._window_rect(target) if target is not None else None
        if rect is None or rect.width() <= 0 or rect.height() <= 0:
            self._highlight.hide()
            return
        margin = 4
        self._highlight.setGeometry(rect.adjusted(-margin, -margin, margin, margin))
        self._highlight.show()
        self._highlight.raise_()

    def _on_pulse(self) -> None:
        self._update_highlight()
        self._highlight.pulse()

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
            event.accept()
            return
        super().keyPressEvent(event)
