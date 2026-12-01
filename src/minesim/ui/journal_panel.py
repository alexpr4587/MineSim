"""Journal panel (key J): discoveries, cozy flavor and lifetime records.

Entries are read from content/codex.json. Undiscovered entries are drawn
as dim silhouettes with ``???``. Discovered entries show only data the
player may know (their own counts, observed success rate and first-found
tick) plus the codex flavor text; hidden content numbers are never shown.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from minesim.core.events import CodexDiscovered
from minesim.core.journal import CATEGORIES, income_series
from minesim.ui.floating_panel import FloatingPanel
from minesim.ui.sparkline import Sparkline
from minesim.ui.theme import ACCENT, BACKGROUND, BUTTON_BORDER, DISABLED_TEXT, TEXT, TEXT_DIM

__all__ = ["JournalPanel"]

_CATEGORY_TITLES = {
    "ores": "Ores",
    "products": "Products",
    "biomes": "Biomes",
    "layers": "Layers",
    "skins": "Skins",
    "events": "Events",
}

_CATEGORY_ORDER = (
    "ores",
    "products",
    "biomes",
    "layers",
    "skins",
    "events",
    "records",
)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class _EntryCard(QFrame):
    """One journal entry: silhouette, discovered details and NEW badge."""

    clicked = Signal(str, str)

    def __init__(
        self,
        category: str,
        entry_id: str,
        discovered: bool,
        name: str,
        stats: str,
        flavor: str,
        is_new: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.category = str(category)
        self.entry_id = str(entry_id)
        self.discovered = bool(discovered)
        self.setObjectName("journal_entry" if discovered else "journal_entry_undiscovered")
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if discovered else Qt.CursorShape.ArrowCursor
        )
        border = ACCENT if is_new else BUTTON_BORDER
        self.setStyleSheet(
            "QFrame {"
            f" background-color: {BACKGROUND};"
            f" border: 1px solid {border};"
            " border-radius: 6px;"
            " }"
            " QLabel { border: none; background: transparent; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 7, 10, 7)
        layout.setSpacing(3)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.name_label = QLabel("???" if not discovered else name, self)
        self.name_label.setStyleSheet(
            f"color: {DISABLED_TEXT if not discovered else TEXT}; font-weight: bold;"
        )
        top.addWidget(self.name_label, 1)
        self.new_badge = QLabel("NEW", self)
        self.new_badge.setStyleSheet(
            f"color: {BACKGROUND}; background-color: {ACCENT};"
            " border-radius: 3px; padding: 1px 5px; font-weight: bold; font-size: 9px;"
        )
        self.new_badge.setVisible(bool(is_new))
        top.addWidget(self.new_badge)
        layout.addLayout(top)
        self.stats_label = QLabel("" if not discovered else stats, self)
        self.stats_label.setWordWrap(True)
        self.stats_label.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        layout.addWidget(self.stats_label)
        self.flavor_label = QLabel("" if not discovered else flavor, self)
        self.flavor_label.setWordWrap(True)
        self.flavor_label.setStyleSheet(
            f"color: {DISABLED_TEXT}; font-style: italic; font-size: 10px;"
        )
        layout.addWidget(self.flavor_label)
        if not discovered:
            hint = QLabel("Keep exploring to discover this entry.", self)
            hint.setStyleSheet(f"color: {DISABLED_TEXT}; font-size: 10px;")
            layout.addWidget(hint)

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.discovered:
            self.clicked.emit(self.category, self.entry_id)
            event.accept()
            return
        super().mousePressEvent(event)


class JournalPanel(FloatingPanel):
    """Floating journal with one tab per discovery category and Records."""

    entry_viewed = Signal(str, str)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        title = kwargs.pop("title", None) or "Journal"
        parent = kwargs.pop("parent", None)
        game = kwargs.pop("game", None)
        for arg in args:
            if arg is None:
                continue
            if isinstance(arg, QWidget) and parent is None:
                parent = arg
            elif hasattr(arg, "engine") and hasattr(arg, "miner"):
                if game is None:
                    game = arg
        if kwargs:
            raise TypeError(f"unexpected arguments: {sorted(kwargs)}")
        self.game = game
        super().__init__(title, parent=parent)
        if not self._restored_geometry:
            self.resize(760, 600)
            self.move(120, 70)
        self.cards: dict[tuple[str, str], _EntryCard] = {}
        self.category_layouts: dict[str, QVBoxLayout] = {}
        self.category_positions: dict[str, int] = {}
        self.tabs = QTabWidget(self.content_widget)
        self.tabs.setObjectName("journal_tabs")
        self.content_layout.addWidget(self.tabs)
        self._records_view: QWidget | None = None
        self._records_layout: QVBoxLayout | None = None
        self._build_tabs()
        self.refresh()
        self._subscribe()

    # -- building ------------------------------------------------------------

    def _build_tabs(self) -> None:
        was_building = bool(getattr(self, "_building", False))
        self._building = True
        try:
            self.tabs.clear()
            self.cards = {}
            self.category_layouts = {}
            self.category_positions = {}
            for category in _CATEGORY_ORDER:
                if category == "records":
                    continue
                view, layout = self._scroll_page()
                self.category_layouts[category] = layout
                self.tabs.addTab(view, _CATEGORY_TITLES.get(category, category.title()))
            records, layout = self._scroll_page()
            self._records_view = records
            self._records_layout = layout
            self.tabs.addTab(records, "Records")
        finally:
            self._building = was_building
        if not getattr(self, "_tab_wired", False):
            self.tabs.currentChanged.connect(self._on_tab_changed)
            self._tab_wired = True

    @property
    def _blocked(self) -> bool:
        return bool(getattr(self, "_building", False))

    def _scroll_page(self) -> tuple[QWidget, QVBoxLayout]:
        scroll = QScrollArea(self.content_widget)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)
        layout.addStretch(1)
        scroll.setWidget(body)
        return scroll, layout

    def _content(self) -> Any:
        return _get(self.game, "content")

    def _journal(self) -> Any:
        return _get(self.game, "journal") or _get(self.game, "journal_service")

    def _entries(self, category: str) -> list[Any]:
        content = self._content()
        raw = _get(content, "codex")
        if isinstance(raw, dict):
            entries = [
                entry for entry in raw.values() if str(_get(entry, "category", "")) == category
            ]
            return entries
        return []

    def _name(self, category: str, entry_id: str) -> str:
        content = self._content()
        try:
            if category == "ores":
                return str(_get(content.get_ore(entry_id), "name", entry_id))
            if category == "products":
                return str(_get(content.get_product(entry_id), "name", entry_id))
            if category == "biomes":
                return str(_get(content.get_biome(entry_id), "name", entry_id))
            if category == "layers":
                return str(_get(content.get_layer_by_id(entry_id), "name", entry_id))
            if category == "skins":
                return str(_get(content.get_skin(entry_id), "name", entry_id))
            if category == "events":
                return str(_get(content.get_event(entry_id), "name", entry_id.title()))
        except Exception:
            pass
        return entry_id.replace("_", " ").title()

    def _flavor(self, category: str, entry_id: str) -> str:
        content = self._content()
        getter = _get(content, "codex_flavor")
        if callable(getter):
            try:
                return str(getter(category, entry_id) or "")
            except Exception:
                pass
        entry = None
        getter = _get(content, "get_codex_entry")
        if callable(getter):
            try:
                entry = getter(category, entry_id)
            except Exception:
                entry = None
        return str(_get(entry, "flavor", "") or "")

    def _stats(self, category: str, entry_id: str) -> str:
        journal = self._journal()
        state = _get(journal, "state")
        if state is None:
            return ""
        first = state.first_found_tick(category, entry_id)
        first_text = f"First found at tick {first}" if first is not None else ""
        if category == "ores":
            units = state.units_for(category, entry_id)
            attempts = int(_get(state.attempts, f"ores:{entry_id}", 0) or 0)
            successes = int(_get(state.successes, f"ores:{entry_id}", 0) or 0)
            if attempts:
                rate = int(round(100.0 * successes / attempts))
                observed = f"Observed success {rate}% ({successes}/{attempts})"
            else:
                observed = "No mining attempts yet"
            return f"Mined {units} \u00b7 {observed} \u00b7 {first_text}".strip(" \u00b7")
        if category == "products":
            units = state.units_for(category, entry_id)
            return f"Made {units} \u00b7 {first_text}".strip(" \u00b7")
        visits = state.visits_for(category, entry_id)
        if category == "skins":
            return f"Unlocked \u00b7 {first_text}".strip(" \u00b7")
        verb = "Seen" if category == "events" else "Visited"
        return f"{verb} {visits} time{'s' if visits != 1 else ''} \u00b7 {first_text}".strip(
            " \u00b7"
        )

    # -- refresh -------------------------------------------------------------

    def refresh(self) -> None:
        """Rebuild every category tab and the Records tab."""
        self._building = True
        try:
            journal = self._journal()
            self.cards = {}
            for category in CATEGORIES:
                layout = self.category_layouts.get(category)
                if layout is None:
                    continue
                self._clear_layout(layout)
                for entry in self._entries(category):
                    entry_id = str(_get(entry, "id", ""))
                    if not entry_id:
                        continue
                    discovered = bool(
                        journal is not None and journal.is_discovered(category, entry_id)
                    )
                    is_new = bool(journal is not None and journal.is_new(category, entry_id))
                    card = _EntryCard(
                        category,
                        entry_id,
                        discovered,
                        self._name(category, entry_id),
                        self._stats(category, entry_id) if discovered else "",
                        self._flavor(category, entry_id) if discovered else "",
                        is_new,
                        parent=layout.parentWidget(),
                    )
                    card.clicked.connect(self.mark_viewed)
                    layout.insertWidget(layout.count() - 1, card)
                    self.cards[(category, entry_id)] = card
            self._refresh_records()
        finally:
            self._building = False

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count() > 1:
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _refresh_records(self) -> None:
        layout = self._records_layout
        if layout is None:
            return
        self._clear_layout(layout)
        records = _get(self._journal(), "records")
        if records is None:
            label = QLabel("No records yet. Start mining!", self._records_view)
            label.setStyleSheet(f"color: {TEXT_DIM};")
            layout.insertWidget(0, label)
            return
        totals = [
            f"Money earned: {int(getattr(records, 'money_earned', 0))}",
            f"Ticks played: {int(getattr(records, 'ticks_played', 0))}",
            f"Scripts run: {int(getattr(records, 'scripts_run', 0))}",
        ]
        ores = dict(getattr(records, "ores_mined", {}) or {})
        if ores:
            mined = ", ".join(
                f"{self._name('ores', ore_id)} {int(count)}"
                for ore_id, count in sorted(ores.items())
            )
        else:
            mined = "none yet"
        self.totals_label = QLabel(
            f"<b>Lifetime totals</b><br/>Ores mined: {mined}<br/>" + "<br/>".join(totals),
            self._records_view,
        )
        self.totals_label.setWordWrap(True)
        self.totals_label.setStyleSheet(f"color: {TEXT};")
        layout.insertWidget(0, self.totals_label)

        self.bests_label = QLabel(
            "<b>Personal bests</b><br/>" + "<br/>".join(self._best_lines(records)),
            self._records_view,
        )
        self.bests_label.setWordWrap(True)
        self.bests_label.setStyleSheet(f"color: {TEXT};")
        layout.insertWidget(1, self.bests_label)

        caption = QLabel("Income per minute, last hour", self._records_view)
        caption.setStyleSheet(f"color: {TEXT_DIM};")
        layout.insertWidget(2, caption)
        self.sparkline = Sparkline(self._records_view, height=None)
        self.sparkline.setMinimumHeight(90)
        series = self._income_series(records)
        self.sparkline.set_series(series)
        layout.insertWidget(3, self.sparkline, 1)

    def _best_lines(self, records: Any) -> list[str]:
        lines: list[str] = []
        biggest = getattr(records, "biggest_sale", None)
        lines.append(
            f"Biggest sale: {int(_get(biggest, 'value', 0))} at tick "
            f"{int(_get(biggest, 'tick', 0))}"
        )
        streak = getattr(records, "best_streak", None)
        lines.append(
            f"Best mining streak: {int(_get(streak, 'value', 0))} at tick "
            f"{int(_get(streak, 'tick', 0))}"
        )
        deepest = getattr(records, "deepest_layer", None)
        layer_index = int(_get(deepest, "value", 0))
        layer_name = self._layer_name(layer_index)
        lines.append(f"Deepest layer: {layer_name} at tick {int(_get(deepest, 'tick', 0))}")
        miners = getattr(records, "most_miners", None)
        lines.append(
            f"Most miners at once: {int(_get(miners, 'value', 0))} at tick "
            f"{int(_get(miners, 'tick', 0))}"
        )
        return lines

    def _layer_name(self, index: int) -> str:
        content = self._content()
        getter = _get(content, "get_layer")
        if callable(getter):
            try:
                return str(_get(getter(int(index)), "name", f"Layer {index}"))
            except Exception:
                pass
        return f"Layer {index}"

    def _income_series(self, records: Any) -> list[int]:
        game = self.game
        now_tick = int(_get(game, "tick", 0) or 0)
        if now_tick <= 0:
            now_tick = int(_get(records, "ticks_played", 0) or 0)
        content = self._content()
        config = _get(content, "config")
        tick_hz = max(1, int(_get(config, "tick_hz", 10) or 10))
        getter = getattr(records, "income_per_minute", None)
        if callable(getter):
            try:
                return list(getter(now_tick, tick_hz, 60))
            except Exception:
                pass
        history = getattr(records, "income", [])
        return income_series(history, now_tick, tick_hz, 60)

    # -- viewing -------------------------------------------------------------

    def mark_viewed(self, category: str, entry_id: str) -> None:
        """Clear an entry's NEW badge."""
        journal = self._journal()
        if journal is None:
            return
        try:
            journal.mark_viewed(str(category), str(entry_id))
        except Exception:
            return
        self.entry_viewed.emit(str(category), str(entry_id))
        self.refresh()

    def mark_category_viewed(self, category: str) -> None:
        """Clear all NEW badges in one tab."""
        journal = self._journal()
        if journal is None:
            return
        try:
            journal.mark_category_viewed(str(category))
        except Exception:
            return
        self.refresh()

    def _on_tab_changed(self, index: int) -> None:
        if self._blocked or index < 0:
            return
        title = self.tabs.tabText(index)
        for category, label in _CATEGORY_TITLES.items():
            if label == title:
                self.mark_category_viewed(category)
                return

    def set_game(self, game: Any) -> None:
        """Attach a (new) game and rebuild."""
        self.game = game
        self._build_tabs()
        self.refresh()
        self._subscribe()

    def _subscribe(self) -> None:
        bus = _get(self.game, "events") or _get(self.game, "event_bus")
        if bus is None or not hasattr(bus, "subscribe"):
            return
        try:
            bus.subscribe(CodexDiscovered, lambda _event: self.refresh())
        except Exception:
            return

    def showEvent(self, event: Any) -> None:  # noqa: N802
        self.refresh()
        super().showEvent(event)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide_panel()
            event.accept()
            return
        super().keyPressEvent(event)
