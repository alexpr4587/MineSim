"""HUD next-goals widget (bottom left, collapsible).

Shows up to three available achievements ordered by progress fraction.
Clicking a row asks the main window to open the achievements panel at
that node; completing a goal makes the widget pulse and refresh.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from minesim.core.events import AchievementUnlocked
from minesim.core.goals import select_goals
from minesim.ui.theme import ACCENT, BACKGROUND, BUTTON_BORDER, TEXT, TEXT_DIM

__all__ = ["GoalsWidget"]

_ROW_STYLE = (
    "QFrame#goal_row {"
    f" background-color: rgba(42, 42, 61, 220);"
    f" border: 1px solid {BUTTON_BORDER};"
    " border-radius: 5px;"
    " }"
    " QFrame#goal_row:hover {"
    f" border: 1px solid {ACCENT};"
    " }"
)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class _GoalRow(QFrame):
    """One clickable goal: title, progress bar, numbers and unlock hint."""

    clicked = Signal(str)

    def __init__(self, goal: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.goal = goal
        self.achievement_id = str(_get(goal, "achievement_id", "") or _get(goal, "id", ""))
        self.setObjectName("goal_row")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(_ROW_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(2)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.title_label = QLabel(str(_get(goal, "title", self.achievement_id)), self)
        self.title_label.setStyleSheet(f"color: {TEXT}; font-weight: bold; border: none;")
        top.addWidget(self.title_label, 1)
        self.numbers_label = QLabel("", self)
        self.numbers_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        top.addWidget(self.numbers_label, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(top)
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setStyleSheet(
            "QProgressBar {"
            f" background-color: {BACKGROUND}; border: 1px solid {BUTTON_BORDER};"
            " border-radius: 3px;"
            " }"
            " QProgressBar::chunk {"
            f" background-color: {ACCENT}; border-radius: 3px;"
            " }"
        )
        layout.addWidget(self.progress_bar)
        self.hint_label = QLabel("", self)
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet(f"color: {TEXT_DIM}; border: none; font-size: 10px;")
        layout.addWidget(self.hint_label)
        self.set_goal(goal)

    def set_goal(self, goal: Any) -> None:
        """Update this row from a :class:`~minesim.core.goals.Goal`."""
        self.goal = goal
        self.achievement_id = str(_get(goal, "achievement_id", "") or _get(goal, "id", ""))
        current = int(_get(goal, "current", 0) or 0)
        target = int(_get(goal, "target", 0) or 0)
        self.title_label.setText(str(_get(goal, "title", self.achievement_id)))
        self.numbers_label.setText(f"{current}/{target}")
        fraction = float(_get(goal, "fraction", 0.0) or 0.0)
        self.progress_bar.setValue(max(0, min(1000, int(round(fraction * 1000.0)))))
        hint = str(_get(goal, "hint", "") or "")
        self.hint_label.setText(hint)
        self.hint_label.setVisible(bool(hint))

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.achievement_id)
            event.accept()
            return
        super().mousePressEvent(event)


class GoalsWidget(QWidget):
    """A collapsible list of the player's next goals."""

    goal_clicked = Signal(str)

    def __init__(
        self,
        game: Any = None,
        parent: QWidget | None = None,
        limit: int = 3,
    ) -> None:
        super().__init__(parent)
        self.game = game
        self.limit = max(1, int(limit))
        self._collapsed = False
        self._rows: list[_GoalRow] = []
        self._pop_timer = QTimer(self)
        self._pop_timer.setSingleShot(True)
        self._pop_timer.timeout.connect(self._end_pop)
        self.setObjectName("goals_widget")
        self.setFixedWidth(310)
        self.setStyleSheet(
            "QWidget#goals_widget {"
            f" background-color: rgba(30, 30, 46, 235);"
            f" border: 1px solid {BUTTON_BORDER};"
            " border-radius: 7px;"
            " }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(7, 5, 7, 7)
        outer.setSpacing(4)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        self.title_label = QLabel("Next goals", self)
        self.title_label.setStyleSheet(f"color: {ACCENT}; font-weight: bold; border: none;")
        header.addWidget(self.title_label, 1)
        self.collapse_button = QPushButton("▾", self)
        self.collapse_button.setObjectName("goals_collapse_button")
        self.collapse_button.setFixedSize(22, 20)
        self.collapse_button.setToolTip("Collapse or expand the goals list")
        self.collapse_button.clicked.connect(self.toggle_collapsed)
        header.addWidget(self.collapse_button)
        outer.addLayout(header)
        self.rows_container = QWidget(self)
        self.rows_container.setObjectName("goals_rows")
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(4)
        outer.addWidget(self.rows_container)
        self.empty_label = QLabel("All goals complete. Enjoy the quiet.", self)
        self.empty_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        self.empty_label.setWordWrap(True)
        outer.addWidget(self.empty_label)
        self._subscribe()
        self.refresh()

    # -- state ---------------------------------------------------------------

    @property
    def goals(self) -> list[Any]:
        """The goals currently shown."""
        return [row.goal for row in self._rows]

    @property
    def rows(self) -> list[_GoalRow]:
        """The row widgets currently shown."""
        return list(self._rows)

    @property
    def collapsed(self) -> bool:
        """True when only the header is visible."""
        return self._collapsed

    def set_game(self, game: Any) -> None:
        """Attach a (new) game and refresh."""
        self.game = game
        self._subscribe()
        self.refresh()

    def toggle_collapsed(self) -> None:
        """Collapse or expand the rows."""
        self.set_collapsed(not self._collapsed)

    def set_collapsed(self, collapsed: bool) -> None:
        """Show only the header when ``collapsed`` is true."""
        self._collapsed = bool(collapsed)
        self.rows_container.setVisible(not self._collapsed)
        self.empty_label.setVisible(not self._collapsed and not self._rows)
        self.collapse_button.setText("▸" if self._collapsed else "▾")
        self._fit_height()

    def collapse(self) -> None:
        """Collapse the widget."""
        self.set_collapsed(True)

    def expand(self) -> None:
        """Expand the widget."""
        self.set_collapsed(False)

    # -- refresh -------------------------------------------------------------

    def _select(self) -> list[Any]:
        if self.game is None:
            return []
        progression = _get(self.game, "progression_service") or _get(self.game, "progression")
        content = _get(self.game, "content")
        try:
            return select_goals(progression, content, limit=self.limit)
        except Exception:
            return []

    def refresh(self) -> None:
        """Rebuild the rows from the current progression state."""
        goals = self._select()
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._rows = []
        for goal in goals:
            row = _GoalRow(goal, self.rows_container)
            row.clicked.connect(self.goal_clicked)
            self.rows_layout.addWidget(row)
            self._rows.append(row)
        self.empty_label.setVisible(not self._collapsed and not self._rows)
        self.rows_container.setVisible(not self._collapsed)
        self.set_collapsed(self._collapsed)
        self._fit_height()
        QTimer.singleShot(0, self._fit_height)

    def _fit_height(self) -> None:
        """Resize to exactly fit the header and the current rows."""
        if self._collapsed:
            height = 34
        else:
            self.rows_layout.activate()
            rows_height = sum(row.sizeHint().height() for row in self._rows)
            rows_height += max(0, len(self._rows) - 1) * self.rows_layout.spacing()
            height = 32 + rows_height + 12
        self.setFixedHeight(max(34, int(height)))

    def pop(self) -> None:
        """Pulse the widget after a goal completes."""
        self.setStyleSheet(
            "QWidget#goals_widget {"
            f" background-color: rgba(30, 30, 46, 235);"
            f" border: 2px solid {ACCENT};"
            " border-radius: 7px;"
            " }"
        )
        self._pop_timer.start(450)

    def _end_pop(self) -> None:
        self.setStyleSheet(
            "QWidget#goals_widget {"
            f" background-color: rgba(30, 30, 46, 235);"
            f" border: 1px solid {BUTTON_BORDER};"
            " border-radius: 7px;"
            " }"
        )

    # -- events --------------------------------------------------------------

    def _subscribe(self) -> None:
        if self.game is None:
            return
        bus = _get(self.game, "events") or _get(self.game, "event_bus")
        if bus is None or not hasattr(bus, "subscribe"):
            return
        try:
            bus.subscribe(AchievementUnlocked, self._on_achievement)
        except Exception:
            return

    def _on_achievement(self, _event: Any) -> None:
        self.pop()
        QTimer.singleShot(0, self.refresh)
