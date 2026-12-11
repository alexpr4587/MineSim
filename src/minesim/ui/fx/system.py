"""Event-driven visual effects: particles, floating text, shake and pulses."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen

from minesim.core.events import (
    AchievementUnlocked,
    Charged,
    EnergySpent,
    LayerChanged,
    MineAttempted,
    MinerOverheated,
    MinerStranded,
    OreMined,
    Sold,
    Unloaded,
    UpgradeBought,
)
from minesim.core.rng import mix64
from minesim.ui.fx.floating_text import FloatingTextLayer
from minesim.ui.fx.particles import MAX_PARTICLES, ParticlePool
from minesim.ui.fx.pulses import MoneyCounter, PulseLayer, ScreenGlow, ZoomPulse
from minesim.ui.fx.rng import FxRandom
from minesim.ui.fx.settings import EffectSettings
from minesim.ui.fx.shake import Shake
from minesim.ui.theme import (
    ACCENT,
    ERROR,
    FONT_FAMILY,
    MINER_BODY,
    MINER_DETAIL,
    SLOW_ZONE_BORDER,
    TEMPERATURE_COOL,
    TEXT_DIM,
)

__all__ = ["BASE_BUDGET_PER_SECOND", "EffectSystem", "RARE_ORES", "SPEED_BUDGET_FACTOR"]

BASE_BUDGET_PER_SECOND = 160
SPEED_BUDGET_FACTOR: dict[int, float] = {0: 1.0, 1: 1.0, 2: 0.8, 5: 0.45, 20: 0.12}
RARE_ORES: frozenset[str] = frozenset({"gold", "ruby"})
_DIRECTIONS: tuple[tuple[float, float], ...] = (
    (1.0, 0.0),
    (0.7, 0.7),
    (0.0, 1.0),
    (-0.7, 0.7),
    (-1.0, 0.0),
    (-0.7, -0.7),
    (0.0, -1.0),
    (0.7, -0.7),
)
_CONFETTI_COLORS = (ACCENT, MINER_BODY, ERROR, TEMPERATURE_COOL, SLOW_ZONE_BORDER)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class EffectSystem:
    """Spawn and draw soft effects from typed EventBus events."""

    def __init__(
        self,
        game: Any = None,
        world_view: Any = None,
        hud: Any = None,
        settings: EffectSettings | None = None,
        speed_provider: Callable[[], int] | None = None,
    ) -> None:
        self.game = game
        self.world_view = world_view
        self.hud = hud
        self.settings = (settings or EffectSettings.load()).clamped()
        self.speed = 1
        self._speed_provider = speed_provider
        self.particles = ParticlePool(MAX_PARTICLES)
        self.floating = FloatingTextLayer()
        self.rings = PulseLayer()
        self.zoom = ZoomPulse()
        self.glow = ScreenGlow()
        self.money_counter = MoneyCounter()
        self.shake = Shake(seed=int(_get(game, "seed", 0) or 0))
        self.effect_log: list[str] = []
        self._tick_hz = self._read_tick_hz()
        self._budget_bucket = -1
        self._budget_used = 0
        self._accepted = 0
        self._seq = 0
        self._combo = 0
        self._last_mine_tick: int | None = None
        self._achievement_count = 0
        self._seen_layers: set[int] = {0}
        self._low_energy = False
        self._unsubscribes: list[Callable[[], None]] = []
        self._apply_settings_flags()
        self._subscribe()

    # -- wiring ----------------------------------------------------------------

    def _read_tick_hz(self) -> int:
        config = _get(_get(self.game, "content"), "config")
        return max(1, int(_get(config, "tick_hz", 10) or 10))

    def attach_hud(self, hud: Any) -> None:
        """Attach the HUD that shows pulses, money and the battery."""
        self.hud = hud

    def attach_options(self, options: Any) -> None:
        """Attach the options panel (kept for symmetry with other bridges)."""
        setter = _get(options, "set_effects")
        if callable(setter):
            setter(self)

    def set_speed_provider(self, provider: Callable[[], int] | None) -> None:
        """Attach a callable returning the current game speed."""
        self._speed_provider = provider

    def set_speed(self, speed: int) -> None:
        """Set the speed used by the effect budget."""
        self.speed = max(0, int(speed))

    def _bus(self) -> Any:
        return _get(self.game, "events") or _get(self.game, "event_bus")

    def _subscribe(self) -> None:
        bus = self._bus()
        if bus is None or not hasattr(bus, "subscribe"):
            return
        handlers = (
            (MineAttempted, self._on_mine_attempted),
            (OreMined, self._on_ore_mined),
            (Sold, self._on_sold),
            (Unloaded, self._on_unloaded),
            (UpgradeBought, self._on_upgrade_bought),
            (AchievementUnlocked, self._on_achievement_unlocked),
            (LayerChanged, self._on_layer_changed),
            (EnergySpent, self._on_energy_spent),
            (Charged, self._on_charged),
            (MinerStranded, self._on_miner_stranded),
            (MinerOverheated, self._on_miner_overheated),
        )
        try:
            for event_type, handler in handlers:
                unsubscribe = bus.subscribe(event_type, handler)
                if callable(unsubscribe):
                    self._unsubscribes.append(unsubscribe)
        except Exception:
            pass

    def _unsubscribe(self) -> None:
        for unsubscribe in self._unsubscribes:
            try:
                unsubscribe()
            except Exception:
                pass
        self._unsubscribes.clear()

    def set_game(self, game: Any) -> None:
        """Re-bind to ``game`` and reset the effect state."""
        self._unsubscribe()
        self.game = game
        self._tick_hz = self._read_tick_hz()
        self.shake = Shake(seed=int(_get(game, "seed", 0) or 0))
        self._budget_bucket = -1
        self._budget_used = 0
        self._accepted = 0
        self._seq = 0
        self._combo = 0
        self._last_mine_tick = None
        self._achievement_count = 0
        self._seen_layers = {0}
        self._low_energy = False
        self.particles.clear()
        self.floating.clear()
        self.rings.clear()
        self.money_counter.reset(0)
        self._apply_settings_flags()
        self._subscribe()

    def close(self) -> None:
        """Stop listening to events."""
        self._unsubscribe()

    # -- settings --------------------------------------------------------------

    def _apply_settings_flags(self) -> None:
        reduce_motion = bool(self.settings.reduce_motion)
        self.shake.enabled = bool(self.settings.camera_shake) and not reduce_motion
        if not self.shake.enabled:
            self.shake.reset()
        self.zoom.enabled = not reduce_motion
        if not self.zoom.enabled:
            self.zoom.reset()
        self.glow.enabled = not reduce_motion
        if not self.glow.enabled:
            self.glow.reset()
        if reduce_motion:
            self.rings.clear()
        if not self.settings.particles:
            self.particles.clear()
        if not self.settings.floating_numbers:
            self.floating.clear()

    def apply_settings(self, settings: EffectSettings) -> None:
        """Apply new visual-effect switches immediately."""
        self.settings = settings.clamped()
        self._apply_settings_flags()

    # -- budget ----------------------------------------------------------------

    @property
    def budget_per_second(self) -> int:
        """Return the allowed effects for the current game second."""
        speed = int(self.speed)
        factor = SPEED_BUDGET_FACTOR.get(speed)
        if factor is None:
            factor = max(0.08, 1.0 / max(1, speed))
        density = max(0.5, float(self.settings.density_scale))
        return max(1, int(BASE_BUDGET_PER_SECOND * factor * density))

    @property
    def budget_used(self) -> int:
        """Return how many effects were allowed in the current second."""
        return self._budget_used

    @property
    def effects_this_second(self) -> int:
        """Alias for :attr:`budget_used`."""
        return self._budget_used

    @property
    def accepted_effects(self) -> int:
        """Return the total number of accepted effects since construction."""
        return self._accepted

    @property
    def combo(self) -> int:
        """Return the current mining combo."""
        return self._combo

    def _allow(self, tick: int, *, important: bool = False) -> bool:
        if self.speed >= 20 and not important:
            return False
        bucket = int(tick) // max(1, self._tick_hz)
        if bucket != self._budget_bucket:
            self._budget_bucket = bucket
            self._budget_used = 0
        if self._budget_used >= self.budget_per_second:
            return False
        self._budget_used += 1
        self._accepted += 1
        return True

    def _log(self, kind: str) -> None:
        self.effect_log.append(str(kind))
        if len(self.effect_log) > 256:
            del self.effect_log[:-256]

    # -- helpers ---------------------------------------------------------------

    def _tick(self) -> int:
        tick = _get(self.game, "tick")
        if tick is not None:
            return int(tick)
        return int(_get(_get(self.game, "engine"), "tick", 0) or 0)

    def _new_rng(self, salt: int = 0) -> FxRandom:
        self._seq += 1
        return FxRandom(mix64(self._tick(), self._seq, int(salt)))

    def _miner_by_id(self, miner_id: int) -> Any:
        engine = _get(self.game, "engine")
        miners = _get(engine, "miners")
        if not isinstance(miners, dict):
            miners = _get(self.game, "miners")
        if isinstance(miners, dict):
            miner = miners.get(int(miner_id))
            if miner is not None:
                return miner
        if int(miner_id) == 0:
            return _get(self.game, "miner")
        return None

    def _miner_position(self, miner_id: int) -> tuple[int, float, float] | None:
        miner = self._miner_by_id(miner_id)
        if miner is None:
            return None
        return (
            int(_get(miner, "layer", 0) or 0),
            float(_get(miner, "x", 0) or 0) + 0.5,
            float(_get(miner, "y", 0) or 0) + 0.5,
        )

    def _viewed_layer(self) -> int:
        layer = _get(self.world_view, "viewed_layer")
        if layer is not None:
            return int(layer)
        return int(_get(_get(self.game, "miner"), "layer", 0) or 0)

    def _camera_center(self) -> tuple[float, float]:
        view = self.world_view
        x = _get(view, "camera_x")
        y = _get(view, "camera_y")
        if x is not None and y is not None:
            return (float(x), float(y))
        position = self._miner_position(0)
        if position is not None:
            return (position[1], position[2])
        return (0.5, 0.5)

    def _near_camera(self, layer: int, x: float, y: float) -> bool:
        if int(layer) != self._viewed_layer():
            return False
        camera_x, camera_y = self._camera_center()
        radius = 24.0
        return abs(float(x) - camera_x) <= radius and abs(float(y) - camera_y) <= radius

    def _pixels_per_tile(self) -> float:
        tile_px = _get(self.world_view, "tile_px", 24)
        try:
            return max(1.0, float(tile_px))
        except (TypeError, ValueError):
            return 24.0

    def _screen_point(self, x: float, y: float) -> tuple[float, float]:
        converter = _get(self.world_view, "world_to_screen")
        if callable(converter):
            try:
                return converter(float(x), float(y))
            except Exception:
                pass
        return (float(x) * 32.0, float(y) * 32.0)

    def _view_size(self) -> tuple[float, float]:
        width = _get(self.world_view, "width")
        height = _get(self.world_view, "height")
        try:
            width_value = float(width() if callable(width) else width)
            height_value = float(height() if callable(height) else height)
            return (width_value, height_value)
        except Exception:
            return (640.0, 480.0)

    def _hud_target(self, label_name: str) -> tuple[float, float]:
        view = self.world_view
        if view is not None and self.hud is not None:
            label = getattr(self.hud, label_name, None)
            if label is not None:
                try:
                    center = label.rect().center()
                    global_point = label.mapToGlobal(center)
                    local = view.mapFromGlobal(global_point)
                    return (float(local.x()), float(local.y()))
                except Exception:
                    pass
        width, _ = self._view_size()
        return (max(40.0, width * 0.18), 14.0)

    def _ore(self, ore_id: str) -> Any:
        content = _get(self.game, "content")
        getter = _get(content, "get_ore")
        if callable(getter):
            try:
                return getter(str(ore_id))
            except Exception:
                return None
        return None

    def _ore_color(self, ore_id: str) -> str:
        ore = self._ore(ore_id)
        color = _get(ore, "color")
        return str(color) if color else TEXT_DIM

    def _ore_name(self, ore_id: str) -> str:
        ore = self._ore(ore_id)
        name = _get(ore, "name") or ore_id or "ore"
        return str(name).lower()

    # -- spawn helpers ---------------------------------------------------------

    def _spawn_dust(self, rng: FxRandom, x: float, y: float, color: str, base_count: int) -> None:
        count = max(1, int(round(base_count * self.settings.density_scale)))
        for _ in range(count):
            dx, dy = _DIRECTIONS[rng.int(0, len(_DIRECTIONS) - 1)]
            speed = rng.range(0.5, 1.6)
            self.particles.spawn(
                "dust",
                x + rng.range(-0.16, 0.16),
                y + rng.range(-0.16, 0.16),
                vx=dx * speed,
                vy=dy * speed - 0.5,
                life=rng.range(0.35, 0.7),
                size=rng.range(1.4, 3.2),
                color=color,
                gravity=0.9,
                drag=1.4,
            )

    def _spawn_sparkles(
        self, rng: FxRandom, x: float, y: float, color: str, base_count: int
    ) -> None:
        count = max(2, int(round(base_count * self.settings.density_scale)))
        for index in range(count):
            dx, dy = _DIRECTIONS[index % len(_DIRECTIONS)]
            speed = rng.range(1.0, 2.4)
            sparkle_color = "#fff3c4" if index % 2 == 0 else color
            self.particles.spawn(
                "sparkle",
                x,
                y,
                vx=dx * speed,
                vy=dy * speed,
                life=rng.range(0.45, 0.9),
                size=rng.range(1.2, 2.6),
                color=sparkle_color,
                gravity=-0.3,
                drag=2.2,
            )

    def _spawn_smoke(self, rng: FxRandom, x: float, y: float, base_count: int) -> None:
        count = max(2, int(round(base_count * self.settings.density_scale)))
        for _ in range(count):
            self.particles.spawn(
                "smoke",
                x + rng.range(-0.2, 0.2),
                y + rng.range(-0.2, 0.2),
                vx=rng.range(-0.3, 0.3),
                vy=rng.range(-0.9, -0.4),
                life=rng.range(0.8, 1.5),
                size=rng.range(3.0, 5.5),
                color="#7a7a8c",
                drag=1.0,
            )

    def _spawn_coin_burst(
        self,
        rng: FxRandom,
        x: float,
        y: float,
        base_count: int,
        target: tuple[float, float],
    ) -> None:
        start_x, start_y = self._screen_point(x, y)
        count = max(3, int(round(base_count * self.settings.density_scale)))
        for _ in range(count):
            self.particles.spawn(
                "coin",
                start_x + rng.range(-6.0, 6.0),
                start_y + rng.range(-6.0, 6.0),
                life=rng.range(0.45, 0.75),
                size=rng.range(2.4, 4.0),
                color="#ffd166",
                space="screen",
                target_x=target[0] + rng.range(-14.0, 14.0),
                target_y=target[1] + rng.range(-8.0, 8.0),
            )

    def _spawn_item_icons(
        self,
        rng: FxRandom,
        x: float,
        y: float,
        items: dict[str, int],
        target: tuple[float, float],
    ) -> None:
        start_x, start_y = self._screen_point(x, y)
        colors = [self._ore_color(item) for item in items] or [TEXT_DIM]
        count = max(2, int(round(max(2, len(items) * 2) * self.settings.density_scale)))
        for index in range(count):
            self.particles.spawn(
                "item",
                start_x + rng.range(-5.0, 5.0),
                start_y + rng.range(-5.0, 5.0),
                life=rng.range(0.5, 0.85),
                size=rng.range(3.0, 5.0),
                color=colors[index % len(colors)],
                space="screen",
                target_x=target[0] + rng.range(-16.0, 16.0),
                target_y=target[1] + rng.range(-6.0, 6.0),
            )

    def _spawn_confetti(self, rng: FxRandom, base_count: int) -> None:
        width, _ = self._view_size()
        count = max(6, int(round(base_count * self.settings.density_scale)))
        for index in range(count):
            self.particles.spawn(
                "confetti",
                rng.range(0.0, width),
                rng.range(18.0, 60.0),
                vx=rng.range(-22.0, 22.0),
                vy=rng.range(20.0, 80.0),
                life=rng.range(1.4, 2.4),
                size=rng.range(3.0, 6.0),
                color=_CONFETTI_COLORS[index % len(_CONFETTI_COLORS)],
                gravity=140.0,
                drag=0.2,
                space="screen",
            )

    def _toast_anchor(self) -> tuple[float, float]:
        width, _ = self._view_size()
        return (max(60.0, width - 110.0), 64.0)

    # -- event handlers --------------------------------------------------------

    def handle_event(self, event: Any) -> None:
        """Handle one event (also used by tests and the screenshot tool)."""
        if isinstance(event, MineAttempted):
            self._on_mine_attempted(event)
        elif isinstance(event, OreMined):
            self._on_ore_mined(event)
        elif isinstance(event, Sold):
            self._on_sold(event)
        elif isinstance(event, Unloaded):
            self._on_unloaded(event)
        elif isinstance(event, UpgradeBought):
            self._on_upgrade_bought(event)
        elif isinstance(event, AchievementUnlocked):
            self._on_achievement_unlocked(event)
        elif isinstance(event, LayerChanged):
            self._on_layer_changed(event)
        elif isinstance(event, EnergySpent):
            self._on_energy_spent(event)
        elif isinstance(event, Charged):
            self._on_charged(event)
        elif isinstance(event, MinerStranded):
            self._on_miner_stranded(event)
        elif isinstance(event, MinerOverheated):
            self._on_miner_overheated(event)

    def on_event(self, event: Any) -> None:
        """Alias for :meth:`handle_event`."""
        self.handle_event(event)

    def _update_combo(self, tick: int, success: bool, reason: Any) -> None:
        if success:
            config = _get(_get(self.game, "content"), "config")
            window = max(0, int(_get(config, "combo_window_ticks", 30) or 0))
            if self._last_mine_tick is not None and tick - self._last_mine_tick <= window:
                self._combo += 1
            else:
                self._combo = 1
            self._last_mine_tick = tick
        elif str(reason or "") == "miss":
            self._combo = 0
            self._last_mine_tick = None

    def _on_mine_attempted(self, event: Any) -> None:
        tick = self._tick()
        success = bool(_get(event, "success", False))
        reason = _get(event, "reason")
        self._update_combo(tick, success, reason)
        if success:
            if self.shake.enabled:
                self.shake.add(0.05)
            return
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if reason == "miss":
            if position is None or not self._near_camera(*position):
                return
            if not self._allow(tick):
                return
            if self.settings.particles:
                self._spawn_dust(
                    self._new_rng(101),
                    position[1],
                    position[2],
                    "#9a9ab0",
                    3,
                )
                self._log("miss_puff")
        elif reason == "inventory_full":
            shake = _get(self.hud, "shake_inventory")
            if callable(shake):
                shake()
            self._log("inventory_shake")
        elif reason == "low_energy":
            self._set_low_energy(True)

    def _on_ore_mined(self, event: Any) -> None:
        tick = self._tick()
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if position is None or not self._near_camera(*position):
            return
        ore_id = str(_get(event, "ore_id", "") or "")
        rare = ore_id in RARE_ORES
        if not self._allow(tick, important=rare):
            return
        rng = self._new_rng(200)
        color = self._ore_color(ore_id)
        amount = max(1, int(_get(event, "amount", 1) or 1))
        layer, x, y = position
        if self.settings.particles:
            self._spawn_dust(rng, x, y, color, 8)
            if rare:
                self._spawn_sparkles(rng, x, y, color, 12)
            self._log("dust")
        if self.settings.floating_numbers:
            size = 15 if rare else 11
            life = 1.4 if rare else 1.0
            self.floating.spawn(
                f"+{amount} {self._ore_name(ore_id)}",
                x,
                y - 0.3,
                color=color,
                size=size,
                life=life,
            )
            if self._combo >= 2:
                self.floating.spawn(
                    f"x{self._combo} combo",
                    x + 0.45,
                    y - 0.9,
                    color=ACCENT,
                    size=10,
                    life=1.0,
                )
            self._log("floating_text")
        if rare:
            if not self.settings.reduce_motion:
                self.zoom.trigger(0.03)
            self._log("rare_sparkle")

    def _on_sold(self, event: Any) -> None:
        tick = self._tick()
        try:
            target = int(_get(_get(self.game, "miner"), "money", 0) or 0)
        except (TypeError, ValueError):
            target = 0
        self.money_counter.set_target(target)
        pulse = _get(self.hud, "pulse_money")
        if callable(pulse):
            pulse()
        self._log("money_roll")
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if position is None or not self._near_camera(*position):
            return
        if not self._allow(tick, important=True):
            return
        if self.settings.particles:
            amount = max(1, int(_get(event, "money", 1) or 1))
            self._spawn_coin_burst(
                self._new_rng(300),
                position[1],
                position[2],
                min(18, 6 + amount // 40),
                self._hud_target("money_label"),
            )
            self._log("coin_burst")

    def _on_unloaded(self, event: Any) -> None:
        tick = self._tick()
        pulse = _get(self.hud, "pulse_warehouse")
        if callable(pulse):
            pulse()
        self._log("warehouse_pulse")
        position = self._miner_position(0)
        if position is None or not self._near_camera(*position):
            return
        if not self._allow(tick):
            return
        items = dict(_get(event, "items") or {})
        if self.settings.particles:
            self._spawn_item_icons(
                self._new_rng(310),
                position[1],
                position[2],
                items,
                self._hud_target("warehouse_label"),
            )
            self._log("item_fly")

    def _on_upgrade_bought(self, event: Any) -> None:
        tick = self._tick()
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if position is None or not self._near_camera(*position):
            return
        if not self._allow(tick, important=True):
            return
        level = int(_get(event, "level", 1) or 1)
        if not self.settings.reduce_motion:
            self.rings.spawn(
                position[1],
                position[2],
                color=ACCENT,
                radius=1.1,
                life=0.55,
                width=2.5,
                kind="level",
            )
            self._log("level_pulse")
        if self.settings.floating_numbers:
            self.floating.spawn(
                f"Level {level}",
                position[1],
                position[2] - 0.4,
                color=ACCENT,
                size=12,
                life=1.2,
            )
            self._log("level_text")

    def _on_achievement_unlocked(self, event: Any) -> None:
        tick = self._tick()
        self._achievement_count += 1
        if not self._allow(tick, important=True):
            return
        rng = self._new_rng(400)
        if self.settings.particles:
            anchor_x, anchor_y = self._toast_anchor()
            for index in range(16):
                dx, dy = _DIRECTIONS[index % len(_DIRECTIONS)]
                self.particles.spawn(
                    "sparkle",
                    anchor_x,
                    anchor_y,
                    vx=dx * rng.range(20.0, 60.0),
                    vy=dy * rng.range(20.0, 60.0),
                    life=rng.range(0.4, 0.8),
                    size=rng.range(1.5, 3.0),
                    color="#ffd166",
                    gravity=20.0,
                    drag=1.8,
                    space="screen",
                )
            self._log("achievement_sparkle")
        if not self.settings.reduce_motion:
            self.glow.trigger(1.0)
            self._log("screen_glow")
        if self._achievement_count % 5 == 0 and self.settings.particles:
            self._spawn_confetti(rng, 30)
            self._log("confetti")

    def _on_layer_changed(self, event: Any) -> None:
        to_layer = int(_get(event, "to_layer", 0) or 0)
        if to_layer in self._seen_layers:
            return
        self._seen_layers.add(to_layer)
        tick = self._tick()
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if position is None:
            position = (to_layer, *self._camera_center())
        if not self._allow(tick, important=True):
            return
        if not self.settings.reduce_motion:
            self.rings.spawn(
                position[1],
                position[2],
                color="#7dcfff",
                radius=3.0,
                life=0.8,
                width=0.0,
                filled=True,
                kind="bloom",
            )
            self._log("bloom")

    def _on_energy_spent(self, event: Any) -> None:
        miner = self._miner_by_id(int(_get(event, "miner_id", 0) or 0))
        if miner is None:
            return
        energy = int(_get(miner, "energy", 0) or 0)
        capacity = int(_get(miner, "battery_capacity", 0) or 0)
        if capacity > 0 and energy * 5 <= capacity:
            self._set_low_energy(True)
        else:
            self._set_low_energy(False)

    def _on_charged(self, event: Any) -> None:
        self._set_low_energy(False)

    def _on_miner_stranded(self, event: Any) -> None:
        self._set_low_energy(True)

    def _set_low_energy(self, active: bool) -> None:
        active = bool(active)
        if active == self._low_energy:
            return
        self._low_energy = active
        setter = _get(self.hud, "set_low_energy")
        if callable(setter):
            setter(active)
        self._log("battery_blink" if active else "battery_ok")

    def _on_miner_overheated(self, event: Any) -> None:
        tick = self._tick()
        position = self._miner_position(int(_get(event, "miner_id", 0) or 0))
        if position is None or not self._near_camera(*position):
            return
        if not self._allow(tick, important=True):
            return
        if self.settings.particles:
            self._spawn_smoke(self._new_rng(500), position[1], position[2], 6)
            self._log("smoke")

    # -- frame update ----------------------------------------------------------

    def advance(self, dt: float) -> None:
        """Age every effect by ``dt`` seconds."""
        dt = max(0.0, float(dt))
        if self._speed_provider is not None:
            try:
                self.speed = max(0, int(self._speed_provider()))
            except Exception:
                pass
        self.shake.advance(dt)
        self.particles.advance(dt)
        self.floating.advance(dt)
        self.rings.advance(dt)
        self.zoom.advance(dt)
        self.glow.advance(dt)
        self.money_counter.advance(dt)
        apply = _get(self.hud, "apply_fx")
        if callable(apply):
            try:
                apply(dt)
            except Exception:
                pass

    def shake_offset(self) -> tuple[float, float]:
        """Return the camera shake offset in pixels."""
        return self.shake.offset()

    def zoom_factor(self) -> float:
        """Return the current zoom factor (1.0 when calm)."""
        return self.zoom.factor()

    def snapshot(self) -> tuple[object, ...]:
        """Return a deterministic snapshot used by the reproducibility tests."""
        return (
            self.particles.snapshot(),
            self.floating.snapshot(),
            self.rings.snapshot(),
            round(self.zoom.factor(), 6),
            round(self.glow.intensity, 6),
            self.money_counter.value,
            round(self.shake.trauma, 6),
        )

    # -- painting --------------------------------------------------------------

    def paint(self, painter: QPainter) -> None:
        """Draw every effect with QPainter."""
        if painter is None or not painter.isActive():
            return
        painter.save()
        try:
            self._paint_particles(painter)
            self._paint_rings(painter)
            self._paint_texts(painter)
            self._paint_glow(painter)
        finally:
            painter.restore()

    def _paint_particles(self, painter: QPainter) -> None:
        for particle in self.particles.particles:
            alpha = particle.alpha
            if alpha <= 0:
                continue
            if particle.space == "screen":
                sx, sy = particle.x, particle.y
            else:
                sx, sy = self._screen_point(particle.x, particle.y)
            color = QColor(particle.color)
            color.setAlpha(alpha)
            if particle.kind == "sparkle":
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(color, max(1.0, particle.size * 0.6)))
                painter.drawLine(QPointF(sx - particle.size, sy), QPointF(sx + particle.size, sy))
                painter.drawLine(QPointF(sx, sy - particle.size), QPointF(sx, sy + particle.size))
            elif particle.kind == "coin":
                painter.setPen(QPen(QColor(MINER_DETAIL), 1))
                painter.setBrush(color)
                painter.drawEllipse(QPointF(sx, sy), particle.size, particle.size)
            elif particle.kind == "confetti":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawRect(QRectF(sx, sy, particle.size, particle.size * 0.6))
            elif particle.kind == "item":
                painter.setPen(QPen(QColor(MINER_DETAIL), 1))
                painter.setBrush(color)
                painter.drawRect(
                    QRectF(
                        sx - particle.size / 2.0,
                        sy - particle.size / 2.0,
                        particle.size,
                        particle.size,
                    )
                )
            elif particle.kind == "smoke":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(QPointF(sx, sy), particle.size, particle.size)
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(QPointF(sx, sy), particle.size, particle.size)

    def _paint_rings(self, painter: QPainter) -> None:
        tile_px = self._pixels_per_tile()
        for pulse in self.rings.pulses:
            alpha = pulse.alpha
            if alpha <= 0:
                continue
            sx, sy = self._screen_point(pulse.x, pulse.y)
            radius = max(2.0, pulse.radius * tile_px * (0.25 + 0.9 * pulse.progress))
            color = QColor(pulse.color)
            color.setAlpha(alpha)
            if pulse.filled:
                painter.setPen(Qt.PenStyle.NoPen)
                for index, factor in enumerate((1.0, 0.72, 0.46)):
                    glow = QColor(color)
                    glow.setAlpha(int(alpha * (0.16 + 0.1 * index)))
                    painter.setBrush(glow)
                    painter.drawEllipse(QPointF(sx, sy), radius * factor, radius * factor * 0.7)
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(color, max(1.0, pulse.width)))
                painter.drawEllipse(QPointF(sx, sy), radius, radius)

    def _paint_texts(self, painter: QPainter) -> None:
        for text in self.floating.texts:
            alpha = text.alpha
            if alpha <= 0:
                continue
            sx, sy = self._screen_point(text.x, text.y)
            color = QColor(text.color)
            color.setAlpha(alpha)
            font = QFont(FONT_FAMILY)
            font.setBold(True)
            font.setPointSize(text.size)
            painter.setFont(font)
            painter.setPen(QPen(color))
            metrics = painter.fontMetrics()
            width = metrics.horizontalAdvance(text.text)
            painter.drawText(QPointF(sx - width / 2.0, sy), text.text)

    def _paint_glow(self, painter: QPainter) -> None:
        intensity = self.glow.intensity
        if intensity <= 0.0:
            return
        width, height = self._view_size()
        if width <= 0.0 or height <= 0.0:
            return
        depth = max(12.0, min(48.0, min(width, height) * 0.08))
        alpha = int(90 * intensity)
        edge = QColor(ACCENT)
        edge.setAlpha(alpha)
        clear = QColor(ACCENT)
        clear.setAlpha(0)
        gradients = (
            (QLinearGradient(0, 0, 0, depth), QRectF(0, 0, width, depth)),
            (
                QLinearGradient(0, height, 0, height - depth),
                QRectF(0, height - depth, width, depth),
            ),
            (QLinearGradient(0, 0, depth, 0), QRectF(0, 0, depth, height)),
            (
                QLinearGradient(width, 0, width - depth, 0),
                QRectF(width - depth, 0, depth, height),
            ),
        )
        for gradient, rect in gradients:
            gradient.setColorAt(0.0, edge)
            gradient.setColorAt(1.0, clear)
            painter.fillRect(rect, QBrush(gradient))
