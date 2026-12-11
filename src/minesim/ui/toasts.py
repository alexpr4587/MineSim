"""Non-blocking toast notifications for achievement unlocks.

A :class:`ToastManager` subscribes to :class:`~minesim.core.events.AchievementUnlocked`
and shows a short-lived toast in the top-right corner of the main window.
Several toasts are queued and shown one after another (each for 4 s).
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QLabel, QWidget

from minesim.core.events import (
    AchievementUnlocked,
    CodexDiscovered,
    LayerChanged,
    MinerOverheated,
    MinerRecovered,
    MinerRescued,
    WorldEventStarted,
)
from minesim.ui.theme import BACKGROUND, BUTTON_BORDER, TEXT


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class Toast(QLabel):
    """A single toast: title + message, closes itself after ``duration_ms``."""

    def __init__(
        self,
        title: str,
        message: str,
        parent: QWidget | None = None,
        duration_ms: int = 4000,
    ) -> None:
        super().__init__(parent)
        text = f"<b>{title}</b><br/>{message}" if message else f"<b>{title}</b>"
        self.setText(text)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setStyleSheet(
            f"QLabel {{ background-color: {BACKGROUND}; color: {TEXT}; "
            f"border: 1px solid {BUTTON_BORDER}; border-radius: 6px; "
            f"padding: 8px 12px; font-size: 11px; }}"
        )
        self.setMinimumWidth(260)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.close)
        self._timer.start(int(duration_ms))
        self.adjustSize()

    def show_at_top_right(self, window: QWidget) -> None:
        """Position the toast near the top-right of ``window`` and show it."""
        margin = 12
        tw = self.width()
        ww = window.width()
        x = max(0, ww - tw - margin)
        y = max(0, 8)
        self.move(x, y)
        self.show()
        self.raise_()


class ToastManager(QObject):
    """Show achievement-unlock toasts, one at a time, in a queue."""

    def __init__(self, window: QWidget, game: Any, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.window = window
        self.game = game
        self._queue: list[tuple[str, str]] = []
        self._current: Toast | None = None
        self._active = True
        self._chain_timer = QTimer(self)
        self._chain_timer.setSingleShot(True)
        self._chain_timer.timeout.connect(self._on_chain)
        self._subscribe()

    # -- subscription ---------------------------------------------------------

    def _bus(self) -> Any:
        return _get(self.game, "events") or _get(self.game, "event_bus")

    def set_game(self, game: Any) -> None:
        """Attach a (new) game and re-subscribe to its event bus."""
        self.game = game
        self._subscribe()

    def _subscribe(self) -> None:
        bus = self._bus()
        if bus is None or not hasattr(bus, "subscribe"):
            return
        try:
            bus.subscribe(AchievementUnlocked, self._on_achievement_unlocked)
            bus.subscribe(CodexDiscovered, self._on_codex_discovered)
            bus.subscribe(WorldEventStarted, self._on_world_event_started)
            bus.subscribe(LayerChanged, self._on_layer_changed)
            bus.subscribe(MinerRescued, self._on_miner_rescued)
            bus.subscribe(MinerOverheated, self._on_miner_overheated)
            bus.subscribe(MinerRecovered, self._on_miner_recovered)
        except Exception:
            return

    def _on_achievement_unlocked(self, event: Any) -> None:
        achievement_id = _get(event, "id", "")
        if not achievement_id:
            return
        content = _get(self.game, "content")
        achievement = None
        if content is not None:
            getter = getattr(content, "get_achievement", None)
            if callable(getter):
                try:
                    achievement = getter(str(achievement_id))
                except Exception:
                    achievement = None
        title = str(_get(achievement, "title", achievement_id))
        message = self._reward_message(achievement)
        self._queue.append((title, message))
        self._show_next()

    def _on_codex_discovered(self, event: Any) -> None:
        category = str(_get(event, "category", "") or "")
        entry_id = str(_get(event, "id", "") or "")
        if not category or not entry_id:
            return
        content = _get(self.game, "content")
        entry = None
        getter = _get(content, "get_codex_entry")
        if callable(getter):
            try:
                entry = getter(category, entry_id)
            except Exception:
                entry = None
        flavor = str(_get(entry, "flavor", "") or "")
        label = entry_id.replace("_", " ").title()
        title = f"Journal: {label}"
        self._queue.append((title, flavor or f"New {category} entry."))
        self._show_next()

    def _on_layer_changed(self, event: Any) -> None:
        miner_id = int(_get(event, "miner_id", 0) or 0)
        from_layer = int(_get(event, "from_layer", 0) or 0)
        to_layer = int(_get(event, "to_layer", 0) or 0)
        direction = "down" if to_layer > from_layer else "up"
        name = self._layer_name(to_layer)
        self._queue.append((f"Miner {miner_id} went {direction} to {name}", ""))
        self._show_next()

    def _on_miner_rescued(self, event: Any) -> None:
        miner_id = int(_get(event, "miner_id", 0) or 0)
        lost = _get(event, "lost_items") or {}
        lost_count = sum(int(count) for count in lost.values())
        if lost_count:
            plural = "s" if lost_count != 1 else ""
            message = f"Towed to the station; lost {lost_count} item{plural}."
        else:
            message = "Towed back to the station."
        self._queue.append((f"Miner {miner_id} rescued", message))
        self._show_next()

    def _on_miner_overheated(self, event: Any) -> None:
        miner_id = int(_get(event, "miner_id", 0) or 0)
        self._queue.append(
            (
                f"Miner {miner_id} overheated",
                "Shut down until it cools. Move it to a station or the base.",
            )
        )
        self._show_next()

    def _on_miner_recovered(self, event: Any) -> None:
        miner_id = int(_get(event, "miner_id", 0) or 0)
        self._queue.append((f"Miner {miner_id} recovered", "The miner is ready to work again."))
        self._show_next()

    def _layer_name(self, layer: int) -> str:
        content = _get(self.game, "content")
        getter = _get(content, "get_layer")
        if callable(getter):
            try:
                return str(_get(getter(int(layer)), "name", f"Layer {layer}"))
            except Exception:
                pass
        layers = _get(content, "layers", None)
        if isinstance(layers, dict):
            return str(_get(layers.get(int(layer)), "name", f"Layer {layer}"))
        return f"Layer {layer}"

    def _on_world_event_started(self, event: Any) -> None:
        kind = str(_get(event, "kind", "") or "")
        if not kind:
            return
        event_id = _get(event, "id")
        detail = None
        engine = _get(self.game, "engine")
        world_events = _get(engine, "world_events")
        tick = _get(self.game, "tick")
        if tick is None:
            tick = _get(engine, "tick", 0)
        if world_events is not None and hasattr(world_events, "active_at"):
            try:
                for candidate in world_events.active_at(int(tick)):
                    if int(_get(candidate, "id", -1)) == int(event_id):
                        detail = candidate
                        break
            except Exception:
                detail = None
        titles = {
            "rich_vein": "Rich vein",
            "slow_zone": "Slow zone",
            "market_news": "Market news",
        }
        title = titles.get(kind, "World event")
        if kind == "market_news":
            item = str(_get(detail, "item", "") or "an item")
            shortage = float(_get(detail, "factor", 1.0) or 1.0) > 1.0
            message = f"A {'shortage' if shortage else 'glut'} is moving {item} prices."
        elif detail is not None and _get(detail, "x") is not None:
            message = f"Opened at ({int(_get(detail, 'x'))}, {int(_get(detail, 'y'))})."
        else:
            message = "A new world event is active."
        self._queue.append((title, message))
        self._show_next()

    def show_message(self, title: str, message: str = "") -> None:
        """Queue a plain toast (used for the first-run audio hint)."""
        self._queue.append((str(title), str(message)))
        self._show_next()

    # -- queue ----------------------------------------------------------------

    def _show_next(self) -> None:
        if not self._active:
            return
        if self._current is not None:
            return
        if not self._queue:
            return
        try:
            window = self.window
        except RuntimeError:
            self._active = False
            return
        title, message = self._queue.pop(0)
        toast = Toast(title, message, window)
        self._current = toast
        self._chain_timer.start(4000)
        toast.show_at_top_right(window)

    def _on_chain(self) -> None:
        self._current = None
        self._show_next()

    # -- rewards --------------------------------------------------------------

    @staticmethod
    def _reward_message(achievement: Any) -> str:
        rewards = _get(achievement, "rewards") or []
        if not rewards:
            return "Achievement unlocked."
        lines: list[str] = []
        for reward in rewards:
            reward_type = _get(reward, "type")
            reward_id = _get(reward, "id")
            amount = _get(reward, "amount")
            if reward_type == "unlock_function" and reward_id:
                lines.append(f"Unlocks: {reward_id}()")
            elif reward_type == "unlock_ore" and reward_id:
                lines.append(f"Unlocks ore: {reward_id}")
            elif reward_type == "unlock_upgrade" and reward_id:
                lines.append(f"Unlocks upgrade: {reward_id}")
            elif reward_type == "unlock_module" and reward_id:
                lines.append(f"Unlocks module: {reward_id}")
            elif reward_type == "money" and amount is not None:
                lines.append(f"+{amount} money")
        return "; ".join(lines) if lines else "Achievement unlocked."


__all__ = ["Toast", "ToastManager"]
