"""HUD top bar: money, inventory, tick, position, layer and speed buttons."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QWidget

from minesim.core.journal import income_series, rolling_income
from minesim.ui.fx.pulses import HudPulse
from minesim.ui.sparkline import Sparkline
from minesim.ui.theme import (
    ACCENT,
    ERROR,
    FONT_FAMILY,
    HUD_BACKGROUND,
    HUD_SELECTED_BACKGROUND,
    HUD_SELECTED_TEXT,
    TEXT,
    TEXT_DIM,
    temperature_color,
)

__all__ = ["HUD", "SPEEDS", "SPEED_BUTTONS"]

SPEEDS: tuple[int, ...] = (0, 1, 2, 5, 20)
SPEED_BUTTONS: tuple[tuple[str, int], ...] = (
    ("Pause", 0),
    ("1x", 1),
    ("2x", 2),
    ("5x", 5),
    ("20x", 20),
)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class HUD(QWidget):
    """Top bar reading game state through Game getters and EventBus events."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        game = kwargs.pop("game", None)
        game_loop = kwargs.pop("game_loop", None) or kwargs.pop("loop", None)
        world_view = kwargs.pop("world_view", None)
        parent = kwargs.pop("parent", None)
        for arg in args:
            if arg is None:
                continue
            if hasattr(arg, "set_speed") and hasattr(arg, "toggle_pause"):
                if game_loop is None:
                    game_loop = arg
            elif game is None:
                game = arg
        super().__init__(parent)
        self.game = game
        self.game_loop = game_loop
        self.world_view = world_view
        self.speed: int = 1
        self.paused: bool = False
        self.audio: Any = None
        self.audio_bridge: Any = None
        self.options_callback: Any = None
        self.effects: Any = None
        self.money_pulse = HudPulse()
        self.inventory_pulse = HudPulse()
        self.warehouse_pulse = HudPulse()
        self._inventory_shake = 0.0
        self._money_synced = False
        self._low_energy_active = False
        self._low_energy_on = False
        self._low_energy_timer = QTimer(self)
        self._low_energy_timer.setInterval(450)
        self._low_energy_timer.timeout.connect(self._toggle_low_energy)
        self.setObjectName("hud")
        self.setStyleSheet(
            "QWidget#hud {"
            f" background-color: {HUD_BACKGROUND};"
            " }"
            " QPushButton:checked {"
            f" background-color: {HUD_SELECTED_BACKGROUND};"
            f" color: {HUD_SELECTED_TEXT};"
            f" border: 2px solid {TEXT};"
            " font-weight: bold;"
            " }"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        self.money_label = QLabel("Money: 0", self)
        self.inventory_label = QLabel("Inventory: 0/10", self)
        self.energy_label = QLabel("Energy: 0/0", self)
        self.energy_label.setObjectName("hud_energy_label")
        self.energy_bar = QProgressBar(self)
        self.energy_bar.setObjectName("hud_energy_bar")
        self.energy_bar.setTextVisible(False)
        self.energy_bar.setFixedWidth(80)
        self.energy_bar.setFixedHeight(10)
        self.temperature_label = QLabel("Temp: 0/100", self)
        self.temperature_label.setObjectName("hud_temperature_label")
        self.temperature_bar = QProgressBar(self)
        self.temperature_bar.setObjectName("hud_temperature_bar")
        self.temperature_bar.setTextVisible(False)
        self.temperature_bar.setFixedWidth(80)
        self.temperature_bar.setFixedHeight(10)
        self.temperature_bar.setRange(0, 100)
        self.airflow_label = QLabel("Air 4 / load 0", self)
        self.airflow_label.setObjectName("hud_airflow_label")
        self.warehouse_label = QLabel("Warehouse: 0/100", self)
        self.dock_label = QLabel("Dock: free", self)
        self.dock_label.setObjectName("hud_dock_label")
        self.miners_label = QLabel("Miners: 1/0", self)
        self.miners_label.setToolTip("Miners alive / free slots")
        self.tick_label = QLabel("Tick: 0", self)
        self.position_label = QLabel("Pos: (0, 0)", self)
        self.layer_label = QLabel("Layer: Surface (0)", self)
        self.layer_label.setObjectName("hud_layer")
        self.events_label = QLabel("", self)
        self.events_label.setStyleSheet(f"color: {TEXT_DIM};")
        self.income_label = QLabel("Income $0/min", self)
        self.income_label.setObjectName("hud_income_label")
        self.income_label.setToolTip("Income per minute over the last game minute")
        self.income_sparkline = Sparkline(self, height=18)
        self.income_sparkline.setFixedWidth(72)
        self.income_sparkline.setToolTip("Income per minute, last ten minutes")
        for label in (
            self.money_label,
            self.inventory_label,
            self.energy_label,
            self.temperature_label,
            self.airflow_label,
            self.warehouse_label,
            self.dock_label,
            self.miners_label,
            self.income_label,
            self.tick_label,
            self.position_label,
            self.layer_label,
            self.events_label,
        ):
            label.setFont(QFont(FONT_FAMILY))
            layout.addWidget(label)
            if label is self.energy_label:
                layout.addWidget(self.energy_bar)
            elif label is self.temperature_label:
                layout.addWidget(self.temperature_bar)
            elif label is self.income_label:
                layout.addWidget(self.income_sparkline)
        layout.addStretch(1)
        self.speed_buttons: dict[int, QPushButton] = {}
        self.buttons: list[QPushButton] = []
        for text, speed in SPEED_BUTTONS:
            button = QPushButton(text, self)
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, s=speed: self.set_speed(s))
            layout.addWidget(button)
            self.speed_buttons[speed] = button
            self.buttons.append(button)
        self.speaker_button = QPushButton("♪", self)
        self.speaker_button.setObjectName("hud_speaker_button")
        self.speaker_button.setCheckable(True)
        self.speaker_button.setToolTip("Mute or unmute audio (click). Right-click for Options (O).")
        self.speaker_button.clicked.connect(self._on_speaker_clicked)
        self.speaker_button.installEventFilter(self)
        layout.addWidget(self.speaker_button)
        self._subscribe_events()
        self._sync_buttons()
        if self.world_view is not None:
            self._watch_world_view()
        self.refresh()

    # -- game loop wiring --------------------------------------------------------

    def set_game_loop(self, game_loop: Any) -> None:
        """Attach the game loop that speed buttons control."""
        self.game_loop = game_loop

    def set_audio(
        self,
        audio: Any,
        options_callback: Any = None,
        bridge: Any = None,
    ) -> None:
        """Attach the audio manager, Options callback and audio bridge."""
        self.audio = audio
        self.options_callback = options_callback
        self.audio_bridge = bridge
        self.sync_speaker()

    def set_audio_bridge(self, bridge: Any) -> None:
        """Attach the bridge that reacts to pause/resume."""
        self.audio_bridge = bridge

    def set_effects(self, effects: Any) -> None:
        """Attach the effect system that drives HUD pulses and the money roll."""
        self.effects = effects
        self._money_synced = False
        if effects is not None:
            attach = getattr(effects, "attach_hud", None)
            if callable(attach):
                attach(self)
        self.refresh()

    def pulse_money(self) -> None:
        """Pulse the money label after a sale."""
        self.money_pulse.trigger(1.0)

    def pulse_inventory(self) -> None:
        """Pulse the inventory label."""
        self.inventory_pulse.trigger(1.0)

    def pulse_warehouse(self) -> None:
        """Pulse the warehouse label after an unload."""
        self.warehouse_pulse.trigger(1.0)

    def shake_inventory(self) -> None:
        """Shake the inventory label when mining fails because it is full."""
        self._inventory_shake = 1.0
        self.inventory_pulse.trigger(0.8)

    def set_low_energy(self, active: bool) -> None:
        """Start or stop the low-battery blink."""
        active = bool(active)
        if active == self._low_energy_active:
            return
        self._low_energy_active = active
        self._low_energy_on = active
        if active:
            self._low_energy_timer.start()
        else:
            self._low_energy_timer.stop()
            self.energy_label.setStyleSheet("")
            self.energy_bar.setToolTip("")
        self._apply_low_energy_style()

    @property
    def low_energy_active(self) -> bool:
        """Whether the low-battery blink is running."""
        return self._low_energy_active

    def _toggle_low_energy(self) -> None:
        self._low_energy_on = not self._low_energy_on
        self._apply_low_energy_style()

    def _apply_low_energy_style(self) -> None:
        if not self._low_energy_active:
            return
        color = ERROR if self._low_energy_on else TEXT_DIM
        self.energy_label.setStyleSheet(f"color: {color}; font-weight: bold;")
        self.energy_bar.setToolTip("Battery low: return to a base or station.")

    def apply_fx(self, dt: float) -> None:
        """Advance HUD pulses and refresh the rolling money display."""
        dt = max(0.0, float(dt))
        effects = self.effects
        counter = getattr(effects, "money_counter", None)
        if counter is not None:
            self.money_label.setText(f"Money: {counter.text()}")
        self.money_pulse.advance(dt)
        self.inventory_pulse.advance(dt)
        self.warehouse_pulse.advance(dt)
        self._style_pulse(self.money_label, self.money_pulse)
        self._style_pulse(self.inventory_label, self.inventory_pulse)
        self._style_pulse(self.warehouse_label, self.warehouse_pulse)
        self._advance_inventory_shake(dt)

    def _style_pulse(self, label: QLabel, pulse: HudPulse) -> None:
        if pulse.active:
            label.setStyleSheet(f"color: {ACCENT}; font-weight: bold;")
        elif label is not self.inventory_label or self._inventory_shake <= 0.0:
            label.setStyleSheet("")

    def _advance_inventory_shake(self, dt: float) -> None:
        if self._inventory_shake <= 0.0:
            self.inventory_label.setIndent(0)
            return
        self._inventory_shake = max(0.0, self._inventory_shake - dt * 4.0)
        amplitude = int(round(self._inventory_shake * 5.0))
        phase = int(self._inventory_shake * 40.0) % 2
        self.inventory_label.setIndent(amplitude if phase else 0)
        if self._inventory_shake > 0.0:
            self.inventory_label.setStyleSheet(f"color: {ERROR}; font-weight: bold;")
        else:
            self.inventory_label.setIndent(0)
            self.inventory_label.setStyleSheet("")

    def _on_speaker_clicked(self, _checked: bool = False) -> None:
        self.toggle_mute()

    def toggle_mute(self) -> bool:
        """Toggle mute and return the new muted state."""
        audio = self.audio
        if audio is None:
            self.speaker_button.setChecked(False)
            return False
        settings = getattr(audio, "settings", None)
        muted = not bool(getattr(settings, "muted", False))
        if muted:
            audio.play("toggle_off", volume=0.7)
        audio.set_muted(muted)
        if not muted:
            audio.play("toggle_on", volume=0.7)
        saver = getattr(settings, "save", None)
        if callable(saver):
            try:
                saver()
            except Exception:
                pass
        self.sync_speaker()
        return muted

    def sync_speaker(self) -> None:
        """Reflect the current mute state on the speaker button."""
        audio = self.audio
        muted = bool(getattr(getattr(audio, "settings", None), "muted", False))
        self.speaker_button.blockSignals(True)
        try:
            self.speaker_button.setChecked(muted)
            self.speaker_button.setToolTip(
                ("Unmute audio" if muted else "Mute audio")
                + " (click). Right-click for Options (O)."
            )
        finally:
            self.speaker_button.blockSignals(False)

    def open_options(self) -> None:
        """Open the options panel through the attached callback."""
        callback = self.options_callback
        if callable(callback):
            try:
                callback()
            except Exception:
                pass

    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802 - Qt override
        """Open Options on a right-click on the speaker button."""
        if obj is self.speaker_button:
            try:
                if (
                    event.type() == QEvent.Type.MouseButtonPress
                    and event.button() == Qt.MouseButton.RightButton
                ):
                    self.open_options()
                    return True
            except Exception:
                pass
        return super().eventFilter(obj, event)

    def attach(self, game_loop: Any) -> None:
        """Alias for :meth:`set_game_loop`."""
        self.set_game_loop(game_loop)

    def set_world_view(self, world_view: Any) -> None:
        """Attach the world view whose viewed layer the HUD reports."""
        self.world_view = world_view
        self._watch_world_view()
        self.refresh()

    def _watch_world_view(self) -> None:
        view = self.world_view
        signal = getattr(view, "viewed_layer_changed", None)
        if signal is None:
            return
        try:
            signal.connect(lambda _layer: self.refresh())
        except Exception:
            pass

    def set_game(self, game: Any) -> None:
        """Attach a new game and re-subscribe to its events."""
        self.game = game
        self._money_synced = False
        self._subscribe_events()
        self.refresh()

    # -- speed control -------------------------------------------------------------

    def set_speed(self, speed: int) -> None:
        """Set the game speed (0 pauses)."""
        self.speed = int(speed)
        self.paused = self.speed == 0
        if self.game_loop is not None:
            setter = _get(self.game_loop, "set_speed")
            if callable(setter):
                setter(self.speed)
        bridge = self.audio_bridge
        if bridge is not None:
            setter = _get(bridge, "set_paused")
            if callable(setter):
                try:
                    setter(self.paused)
                except Exception:
                    pass
        self._sync_buttons()

    def set_paused(self, paused: bool) -> None:
        """Pause or resume the game."""
        if paused:
            self.set_speed(0)
        elif self.speed == 0:
            self.set_speed(1)
        else:
            self.paused = False
            self._sync_buttons()

    def toggle_pause(self) -> None:
        """Toggle pause."""
        if self.paused or self.speed == 0:
            self.set_speed(1)
        else:
            self.set_speed(0)

    def pause(self) -> None:
        """Pause the game."""
        self.set_speed(0)

    def resume(self) -> None:
        """Resume the game at 1x."""
        if self.speed == 0:
            self.set_speed(1)

    def _sync_buttons(self) -> None:
        for speed, button in self.speed_buttons.items():
            button.setChecked(speed == self.speed)

    # -- display ---------------------------------------------------------------------

    def _subscribe_events(self) -> None:
        if self.game is None:
            return
        bus = _get(self.game, "events") or _get(self.game, "event_bus")
        if bus is None or not hasattr(bus, "subscribe"):
            return
        try:
            from minesim.core.events import (
                Charged,
                ContractDelivered,
                DockQueued,
                DockServed,
                EnergySpent,
                MineAttempted,
                MinerOverheated,
                MinerRecovered,
                MinerRemoved,
                MinerSpawned,
                Moved,
                OreMined,
                RefineFinished,
                Sold,
                StockSold,
                TickAdvanced,
                Unloaded,
                WorldEventEnded,
                WorldEventStarted,
            )

            bus.subscribe(TickAdvanced, lambda _event: self.refresh())
            bus.subscribe(MinerSpawned, lambda _event: self.refresh())
            bus.subscribe(MinerRemoved, lambda _event: self.refresh())
            bus.subscribe(WorldEventStarted, lambda _event: self.refresh())
            bus.subscribe(WorldEventEnded, lambda _event: self.refresh())
            bus.subscribe(Moved, lambda _event: self.refresh())
            bus.subscribe(OreMined, lambda _event: self.refresh())
            bus.subscribe(MineAttempted, lambda _event: self.refresh())
            bus.subscribe(Sold, lambda _event: self.refresh())
            bus.subscribe(StockSold, lambda _event: self.refresh())
            bus.subscribe(Unloaded, lambda _event: self.refresh())
            bus.subscribe(DockQueued, lambda _event: self.refresh())
            bus.subscribe(DockServed, lambda _event: self.refresh())
            bus.subscribe(RefineFinished, lambda _event: self.refresh())
            bus.subscribe(ContractDelivered, lambda _event: self.refresh())
            bus.subscribe(EnergySpent, lambda _event: self.refresh())
            bus.subscribe(Charged, lambda _event: self.refresh())
            bus.subscribe(MinerOverheated, lambda _event: self.refresh())
            bus.subscribe(MinerRecovered, lambda _event: self.refresh())
        except Exception:
            pass

    def refresh(self) -> None:
        """Re-read money, inventory, tick and position from the game."""
        game = self.game
        if game is None:
            return
        seed = _get(game, "seed")
        if seed is not None:
            self.setToolTip(f"World seed: {seed}")
        miner = _get(game, "miner")
        money = _get(miner, "money", 0) or 0
        used = _get(miner, "inventory_size")
        if used is None:
            inventory = _get(miner, "inventory") or {}
            used = sum(inventory.values()) if isinstance(inventory, dict) else 0
        capacity = _get(miner, "capacity", 0) or 0
        tick = _get(game, "tick")
        if tick is None:
            engine = _get(game, "engine")
            tick = _get(engine, "tick", 0) or 0
        position = _get(miner, "position")
        if position is None:
            position = (_get(miner, "x", 0) or 0, _get(miner, "y", 0) or 0)
        engine = _get(game, "engine")
        miners = _get(game, "miners")
        if not isinstance(miners, dict):
            miners = _get(engine, "miners")
        miner_count = len(miners) if isinstance(miners, dict) else 1
        max_miners = int(_get(engine, "max_miners", 1) or 1)
        free_slots = max(0, max_miners - miner_count)
        warehouse = _get(engine, "warehouse") or _get(game, "warehouse")
        warehouse_used = _get(warehouse, "used", None)
        if warehouse_used is None:
            warehouse_used = _get(warehouse, "total", None)
        if warehouse_used is None:
            warehouse_used = 0
        warehouse_capacity = _get(warehouse, "capacity", 0) or 0
        energy = int(_get(miner, "energy", 0) or 0)
        battery_capacity = int(_get(miner, "battery_capacity", 0) or 0)
        counter = getattr(self.effects, "money_counter", None)
        if counter is None:
            self.money_label.setText(f"Money: {int(money)}")
        elif not self._money_synced:
            counter.reset(int(money))
            self._money_synced = True
            self.money_label.setText(f"Money: {counter.text()}")
        else:
            counter.set_target(int(money))
        self.inventory_label.setText(f"Inventory: {int(used)}/{int(capacity)}")
        self.energy_label.setText(f"Energy: {energy}/{battery_capacity}")
        self.energy_bar.setRange(0, max(1, battery_capacity))
        self.energy_bar.setValue(max(0, min(energy, max(1, battery_capacity))))
        bar_color = ERROR if battery_capacity and energy * 4 < battery_capacity else ACCENT
        self.energy_bar.setStyleSheet(
            "QProgressBar { border: 1px solid "
            f"{TEXT_DIM}; border-radius: 3px; background: transparent; }}"
            f" QProgressBar::chunk {{ background-color: {bar_color}; border-radius: 2px; }}"
        )
        climate = self._climate_state(engine, miner)
        temperature = float(_get(miner, "temperature", 0.0) or 0.0)
        overheated = int(_get(miner, "cooldown_remaining", 0) or 0) > 0
        config = _get(_get(game, "content"), "config")
        heat_limit = int(_get(config, "overheat_at", 100) or 100)
        self.temperature_bar.setRange(0, max(1, heat_limit))
        self.temperature_bar.setValue(max(0, min(int(temperature), max(1, heat_limit))))
        self.temperature_label.setText(f"Temp: {int(round(temperature))}/{heat_limit}")
        temp_color = ERROR if overheated else temperature_color(temperature)
        self.temperature_label.setStyleSheet(
            f"color: {temp_color};" + (" font-weight: bold;" if overheated else "")
        )
        self.temperature_bar.setStyleSheet(
            "QProgressBar { border: 1px solid "
            f"{TEXT_DIM}; border-radius: 3px; background: transparent; }}"
            f" QProgressBar::chunk {{ background-color: {temp_color}; border-radius: 2px; }}"
        )
        airflow = int(climate.get("airflow", 0) or 0)
        load = int(climate.get("miners_in_hot_layers", 0) or 0)
        overload = float(climate.get("overload", 0.0) or 0.0)
        self.airflow_label.setText(f"Air {airflow} / load {load}")
        self.airflow_label.setStyleSheet(
            f"color: {ERROR}; font-weight: bold;" if overload > 0 else f"color: {TEXT_DIM};"
        )
        self.airflow_label.setToolTip("Miners in hot layers / airflow. Overload raises heat gain.")
        self.warehouse_label.setText(f"Warehouse: {int(warehouse_used)}/{int(warehouse_capacity)}")
        self.dock_label.setText(self._dock_text(engine, int(tick)))
        self.miners_label.setText(f"Miners: {int(miner_count)}/{free_slots}")
        self.tick_label.setText(f"Tick: {int(tick)}")
        self.position_label.setText(f"Pos: ({int(position[0])}, {int(position[1])})")
        self.layer_label.setText(self._layer_text(miner))
        self.events_label.setText(self._event_ticker(int(tick)))
        self._refresh_income(int(tick))
        if self.game_loop is not None:
            speed = _get(self.game_loop, "speed")
            if speed is not None and int(speed) != self.speed:
                self.speed = int(speed)
                self.paused = self.speed == 0
                self._sync_buttons()
        self.sync_speaker()

    def _tick_hz(self) -> int:
        content = _get(self.game, "content")
        config = _get(content, "config")
        return max(1, int(_get(config, "tick_hz", 10) or 10))

    def _income_history(self) -> list[Any]:
        records = _get(self.game, "records")
        if records is None:
            records = _get(_get(self.game, "journal"), "records")
        history = _get(records, "income", [])
        return list(history) if isinstance(history, (list, tuple)) else []

    def _refresh_income(self, tick: int) -> None:
        tick_hz = self._tick_hz()
        history = self._income_history()
        per_minute = rolling_income(history, tick, tick_hz, minutes=1)
        self.income_label.setText(f"Income ${int(per_minute)}/min")
        series = income_series(history, tick, tick_hz, minutes=10)
        self.income_sparkline.set_series(series)

    def _dock_text(self, engine: Any, tick: int) -> str:
        getter = _get(engine, "dock_status")
        if callable(getter):
            try:
                status = getter()
            except Exception:
                status = None
        else:
            dock = _get(engine, "dock")
            try:
                status = dock.status(tick) if dock is not None else None
            except Exception:
                status = None
        if not isinstance(status, dict):
            return "Dock: free"
        free = bool(status.get("free", True))
        queued = int(status.get("queue_length", status.get("queue", 0)) or 0)
        if free:
            return "Dock: free"
        if queued > 0:
            return f"Dock: busy ({queued} queued)"
        return "Dock: busy"

    def _climate_state(self, engine: Any, miner: Any) -> dict[str, Any]:
        getter = _get(engine, "climate_state")
        if callable(getter):
            try:
                state = getter(miner)
                if isinstance(state, dict):
                    return state
            except Exception:
                pass
        return {
            "layer": int(_get(miner, "layer", 0) or 0),
            "heat": 0,
            "airflow": 0,
            "miners_in_hot_layers": 0,
            "overload": 0.0,
        }

    def _layer_text(self, miner: Any) -> str:
        layer = _get(self.world_view, "viewed_layer")
        if layer is None:
            layer = _get(miner, "layer", 0) or 0
        layer = int(layer)
        name = None
        content = _get(self.game, "content")
        getter = _get(content, "get_layer")
        if callable(getter):
            try:
                name = _get(getter(layer), "name")
            except Exception:
                name = None
        if name is None:
            layers = _get(content, "layers", None)
            if isinstance(layers, dict):
                name = _get(layers.get(layer), "name")
        return f"Layer: {name or f'Layer {layer}'} ({layer})"

    def _event_ticker(self, tick: int) -> str:
        """Return a compact ticker of every active world event."""
        engine = _get(self.game, "engine")
        events = _get(engine, "world_events")
        if events is None or not hasattr(events, "active_at"):
            return "Events: none"
        content = _get(self.game, "content")
        config = _get(content, "config")
        tick_hz = max(1, int(_get(config, "tick_hz", 10) or 10))
        parts: list[str] = []
        for event in events.active_at(tick):
            kind = str(_get(event, "kind", ""))
            seconds = int(round(max(0, int(_get(event, "ends", tick) or tick) - tick) / tick_hz))
            if kind == "rich_vein":
                parts.append(f"◆ rich vein {seconds}s")
            elif kind == "slow_zone":
                parts.append(f"▤ slow zone {seconds}s")
            elif kind == "market_news":
                item = str(_get(event, "item", "") or "item")
                shortage = float(_get(event, "factor", 1.0) or 1.0) > 1.0
                arrow = "▲" if shortage else "▼"
                direction = "shortage" if shortage else "glut"
                parts.append(f"{arrow} {item} {direction} {seconds}s")
        return "Events: " + (" | ".join(parts) if parts else "none")

    def update_display(self) -> None:
        """Alias for :meth:`refresh`."""
        self.refresh()

    def update_hud(self) -> None:
        """Alias for :meth:`refresh`."""
        self.refresh()
