"""The cozy overlay drawn on top of the world view.

It owns the visual-only state (time of day, weather, idle miners) and
paints warm lights, ambient particles, chimney smoke, fireflies, embers,
rain, a soft vignette and the sleepy ``zZz`` bubbles. Gameplay never
depends on any of it.
"""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QRadialGradient,
)

from minesim.core.rng import mix64
from minesim.ui.cozy.events import WeatherChanged
from minesim.ui.cozy.lights import Light, compose_light_layer
from minesim.ui.cozy.settings import CozySettings
from minesim.ui.cozy.timeofday import TimeOfDay, phase_fraction, sample
from minesim.ui.cozy.weather import CLEAR, RAIN, Weather, weather_at
from minesim.ui.theme import (
    COZY_DUST,
    COZY_EMBER,
    COZY_FIREFLY,
    COZY_FIREFLY_GLOW,
    COZY_GRADING,
    COZY_HEADLAMP_RGB,
    COZY_LAMP_BRIGHT_RGB,
    COZY_LAMP_RGB,
    COZY_RAIN,
    COZY_RIPPLE,
    COZY_SLEEPY,
    COZY_SMOKE,
    COZY_VIGNETTE,
    COZY_WINDOW,
)

__all__ = ["CozyOverlay"]

_IDLE_SECONDS = 5.0
_NEUTRAL_TINT = (1.0, 1.0, 1.0)
_COOL_RAIN = (0.82, 0.88, 1.0)


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _mix(seed: int, index: int, salt: int, modulus: int = 10000) -> float:
    return (mix64(int(seed), int(index), int(salt)) % max(1, int(modulus))) / float(
        max(1, int(modulus))
    )


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class CozyOverlay:
    """Visual-only cozy state and painting for one :class:`WorldView`."""

    def __init__(self, world_view: Any, settings: CozySettings | None = None) -> None:
        self.world_view = world_view
        self.settings = (settings or CozySettings.load()).clamped()
        self.tick = 0
        self.time: TimeOfDay = sample(0)
        self.weather: Weather = Weather(CLEAR, 0, 0, 0.0)
        self.time_override: float | None = None
        self.weather_override: str | None = None
        self._last_weather_key: tuple[str, int, int] | None = None
        self._idle_since: dict[int, int] = {}
        self._layer_ambient = 1.0
        self._layer_heat = 0
        self._light_layer: Any = None
        self._light_key: tuple[Any, ...] | None = None

    # -- wiring ---------------------------------------------------------------

    @property
    def game(self) -> Any:
        return _get(self.world_view, "game")

    @property
    def content(self) -> Any:
        return _get(self.world_view, "content")

    @property
    def config(self) -> Any:
        return _get(self.content, "config")

    @property
    def viewed_layer(self) -> int:
        return int(_get(self.world_view, "viewed_layer", 0) or 0)

    @property
    def seed(self) -> int:
        return int(_get(self.game, "seed", 0) or 0)

    @property
    def surface(self) -> bool:
        """Whether the surface layer is being viewed."""
        return self.viewed_layer == 0

    def set_game(self, game: Any) -> None:
        """Reset visual state for a new game."""
        self._last_weather_key = None
        self._idle_since.clear()
        self._light_key = None
        self.update(int(_get(game, "tick", 0) or 0))

    def apply_settings(self, settings: CozySettings) -> None:
        """Apply new cozy switches immediately."""
        self.settings = settings.clamped()
        self._light_key = None

    def set_time_override(self, phase: str | None) -> None:
        """Force a named time of day (used by screenshots) or clear it."""
        if phase is None:
            self.time_override = None
        else:
            self.time_override = phase_fraction(str(phase))

    def set_weather_override(self, kind: str | None) -> None:
        """Force ``rain`` or ``clear`` (used by screenshots) or clear it."""
        self.weather_override = None if kind is None else str(kind).strip().lower()

    # -- update ---------------------------------------------------------------

    def _day_length(self) -> int:
        try:
            return max(1, int(_get(self.config, "day_length_ticks", 24000) or 24000))
        except (TypeError, ValueError):
            return 24000

    def _layer_definition(self) -> Any:
        getter = _get(self.content, "get_layer")
        if callable(getter):
            try:
                return getter(self.viewed_layer)
            except Exception:
                return None
        layers = _get(self.content, "layers")
        if isinstance(layers, dict):
            return layers.get(self.viewed_layer)
        return None

    def _update_layer_ambient(self) -> None:
        layer = self._layer_definition()
        try:
            self._layer_ambient = _clamp(float(_get(layer, "light_ambient", 1.0) or 0.0))
        except (TypeError, ValueError):
            self._layer_ambient = 1.0
        try:
            self._layer_heat = max(0, int(_get(layer, "heat", 0) or 0))
        except (TypeError, ValueError):
            self._layer_heat = 0

    def _compute_time(self, tick: int) -> TimeOfDay:
        if not self.settings.time_of_day:
            return TimeOfDay(tick, 0.0, "day", _NEUTRAL_TINT, 1.0, 0.0)
        if self.time_override is not None:
            length = self._day_length()
            return sample(int(round(self.time_override * length)), length)
        return sample(tick, self._day_length())

    def _compute_weather(self, tick: int) -> Weather:
        if not self.surface or not self.settings.weather:
            return Weather(CLEAR, 0, 0, 0.0)
        if self.weather_override in (RAIN, CLEAR):
            kind = self.weather_override
            intensity = 0.85 if kind == RAIN else 0.0
            return Weather(str(kind), 0, 1 << 60, intensity)
        return weather_at(self.seed, tick, self.config)

    def update(self, tick: int) -> None:
        """Advance the cozy state to ``tick`` and publish weather changes."""
        self.tick = max(0, int(tick))
        self.time = self._compute_time(self.tick)
        self.weather = self._compute_weather(self.tick)
        self._update_layer_ambient()
        self._update_idle()
        key = (self.weather.kind, int(self.weather.starts), int(self.weather.ends))
        if key != self._last_weather_key:
            self._last_weather_key = key
            self._publish_weather()

    def _publish_weather(self) -> None:
        bus = _get(self.world_view, "events")
        if bus is None or not hasattr(bus, "publish"):
            return
        try:
            bus.publish(
                WeatherChanged(
                    self.weather.kind,
                    int(self.weather.starts),
                    int(self.weather.ends),
                )
            )
        except Exception:
            pass
        emitter = _get(self.world_view, "weather_changed")
        if emitter is not None and hasattr(emitter, "emit"):
            try:
                emitter.emit(self.weather.kind)
            except Exception:
                pass

    def _tick_hz(self) -> int:
        try:
            return max(1, int(_get(self.config, "tick_hz", 10) or 10))
        except (TypeError, ValueError):
            return 10

    def _update_idle(self) -> None:
        miners = _get(self.world_view, "_miners")
        if not callable(miners):
            return
        try:
            fleet = list(miners())
        except Exception:
            return
        seen: set[int] = set()
        for miner in fleet:
            miner_id = int(_get(miner, "id", 0) or 0)
            seen.add(miner_id)
            idle = _get(miner, "active") is None and not _get(miner, "queue")
            if idle:
                self._idle_since.setdefault(miner_id, self.tick)
            else:
                self._idle_since.pop(miner_id, None)
        for miner_id in list(self._idle_since):
            if miner_id not in seen:
                self._idle_since.pop(miner_id, None)

    def idle_ticks(self, miner_id: int) -> int:
        """Return how many ticks ``miner_id`` has been idle."""
        since = self._idle_since.get(int(miner_id))
        if since is None:
            return 0
        return max(0, self.tick - int(since))

    def _idle_seconds(self) -> float:
        try:
            value = _get(self.config, "script_idle_timeout_s", _IDLE_SECONDS)
            return max(0.5, float(value))
        except (TypeError, ValueError):
            return _IDLE_SECONDS

    def is_sleepy(self, miner_id: int) -> bool:
        """Whether ``miner_id`` has been idle long enough for a zZz bubble."""
        return self.idle_ticks(miner_id) >= int(self._idle_seconds() * self._tick_hz())

    def sway_pixels(self, miner_id: int) -> float:
        """Return the gentle horizontal sway for an idle miner."""
        if not self.is_sleepy(miner_id):
            return 0.0
        tile_px = float(_get(self.world_view, "tile_px", 24) or 24)
        phase = self.tick * 0.07 + int(miner_id) * 1.7
        return math.sin(phase) * tile_px * 0.07

    # -- geometry helpers -----------------------------------------------------

    def _screen(self, x: float, y: float) -> tuple[float, float]:
        converter = _get(self.world_view, "world_to_screen")
        if callable(converter):
            try:
                return converter(float(x), float(y))
            except Exception:
                pass
        return (float(x) * 24.0, float(y) * 24.0)

    def _tile_px(self) -> float:
        try:
            return max(1.0, float(_get(self.world_view, "tile_px", 24) or 24))
        except (TypeError, ValueError):
            return 24.0

    def _view_size(self) -> tuple[int, int]:
        width = _get(self.world_view, "width")
        height = _get(self.world_view, "height")
        try:
            return (
                int(width() if callable(width) else width),
                int(height() if callable(height) else height),
            )
        except Exception:
            return (640, 480)

    def _miners(self) -> list[Any]:
        getter = _get(self.world_view, "_miners")
        if callable(getter):
            try:
                return list(getter())
            except Exception:
                return []
        miner = _get(self.world_view, "miner")
        return [miner] if miner is not None else []

    def _miner_center(self, miner: Any) -> tuple[float, float]:
        miner_id = int(_get(miner, "id", 0) or 0)
        if miner_id == 0:
            visual = _get(self.world_view, "miner_visual_position")
            if callable(visual):
                try:
                    return visual()
                except Exception:
                    pass
        return (float(_get(miner, "x", 0) or 0) + 0.5, float(_get(miner, "y", 0) or 0) + 0.5)

    def ambient_level(self) -> float:
        """Return the current base light level for the viewed layer."""
        if self.surface:
            return self.time.ambient
        return self._layer_ambient

    # -- lights ---------------------------------------------------------------

    def lights(self) -> list[Light]:
        """Return every warm light source in widget pixels."""
        tile_px = self._tile_px()
        lights: list[Light] = []
        night = self.time.night if self.surface else 1.0 - self._layer_ambient
        base_intensity = 0.45 + 0.55 * _clamp(night)
        if self.surface:
            for offset_x in (-0.34, 0.34):
                sx, sy = self._screen(0.5 + offset_x, 0.62)
                lights.append(Light(sx, sy, tile_px * 2.4, base_intensity, COZY_LAMP_RGB))
        else:
            sx, sy = self._screen(0.5, 0.5)
            flicker = 0.9 + 0.1 * math.sin(self.tick * 0.23)
            lights.append(Light(sx, sy, tile_px * 2.8, base_intensity * flicker, COZY_LAMP_RGB))
            lamp_x, lamp_y = self._screen(0.5, 0.18)
            lights.append(
                Light(
                    lamp_x,
                    lamp_y,
                    tile_px * 1.5,
                    (0.55 + 0.45 * (1.0 - self._layer_ambient)) * flicker,
                    COZY_LAMP_BRIGHT_RGB,
                )
            )
        for miner in self._miners():
            if int(_get(miner, "layer", 0) or 0) != self.viewed_layer:
                continue
            center_x, center_y = self._miner_center(miner)
            sx, sy = self._screen(center_x, center_y)
            intensity = 0.35 + 0.65 * _clamp(1.0 - self.ambient_level())
            lights.append(Light(sx, sy, tile_px * 3.0, intensity, COZY_HEADLAMP_RGB))
        return lights

    def _compose_lights(self) -> Any:
        width, height = self._view_size()
        quality = self.settings.lighting
        lights = self.lights()
        key = (
            width,
            height,
            quality,
            round(self.ambient_level(), 3),
            self.viewed_layer,
            len(lights),
            self.tick // 4,
        )
        if key == self._light_key and self._light_layer is not None:
            return self._light_layer
        layer = compose_light_layer(
            width,
            height,
            ambient=self.ambient_level(),
            lights=lights,
            quality=quality,
            tick=self.tick,
        )
        self._light_layer = layer
        self._light_key = key
        return layer

    # -- painting -------------------------------------------------------------

    def _time_tint(self) -> tuple[float, float, float]:
        tint = self.time.tint
        if self.settings.weather and self.surface and self.weather.is_rain:
            tint = (
                tint[0] * _COOL_RAIN[0],
                tint[1] * _COOL_RAIN[1],
                tint[2] * _COOL_RAIN[2],
            )
        return tint

    def paint_tint(self, painter: QPainter, rect: QRectF) -> None:
        """Multiply the surface terrain with the time-of-day tint."""
        if not self.surface or not self.settings.time_of_day:
            return
        red, green, blue = self._time_tint()
        color = QColor(
            int(round(_clamp(red, 0.0, 1.0) * 255.0)),
            int(round(_clamp(green, 0.0, 1.0) * 255.0)),
            int(round(_clamp(blue, 0.0, 1.0) * 255.0)),
        )
        if color.red() >= 254 and color.green() >= 254 and color.blue() >= 254:
            return
        painter.save()
        try:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            painter.fillRect(rect, color)
        finally:
            painter.restore()

    def paint_lights(self, painter: QPainter, rect: QRectF) -> None:
        """Darken by the ambient level and add the warm light layer."""
        if self.settings.lighting == "off":
            return
        layer = self._compose_lights()
        painter.save()
        try:
            painter.setClipRect(rect)
            layer.draw(painter)
        finally:
            painter.restore()

    def paint_ambient(self, painter: QPainter, rect: QRectF) -> None:
        """Draw dust, fireflies, embers, chimney smoke and rain."""
        painter.save()
        try:
            painter.setClipRect(rect)
            self._paint_dust(painter, rect)
            if self.surface:
                if self.time.night >= 0.35:
                    self._paint_fireflies(painter, rect)
                    self._paint_window_glow(painter)
                self._paint_smoke(painter)
            if self._layer_heat > 0:
                self._paint_embers(painter, rect)
            if self.settings.weather and self.surface and self.weather.is_rain:
                self._paint_rain(painter, rect)
                self._paint_ripples(painter)
        finally:
            painter.restore()

    def paint_foreground(self, painter: QPainter, rect: QRectF) -> None:
        """Draw the vignette, warm grading and sleepy bubbles."""
        if self.settings.cozy_look:
            self._paint_vignette(painter, rect)
            self._paint_grading(painter, rect)
        self._paint_sleepy(painter)

    # -- ambient elements -----------------------------------------------------

    def _paint_dust(self, painter: QPainter, rect: QRectF) -> None:
        width = rect.width()
        height = rect.height()
        if width <= 0 or height <= 0:
            return
        count = 18
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(count):
            base_x = _mix(self.seed, index, 0x1111) * width
            base_y = _mix(self.seed, index, 0x2222) * height
            drift_x = math.sin(self.tick * 0.012 + index * 1.3) * 14.0
            drift_y = math.cos(self.tick * 0.009 + index * 0.9) * 9.0
            x = (base_x + self.tick * 0.05 + drift_x) % width
            y = (base_y - self.tick * 0.02 + drift_y) % height
            alpha = 18 + int(22 * (0.5 + 0.5 * math.sin(self.tick * 0.03 + index)))
            color = QColor(COZY_DUST)
            color.setAlpha(max(0, min(255, alpha)))
            painter.setBrush(color)
            painter.drawEllipse(QPointF(x, y), 1.2, 1.2)

    def _paint_fireflies(self, painter: QPainter, rect: QRectF) -> None:
        tile_px = self._tile_px()
        center_x, center_y = self._screen(0.5, 0.5)
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(9):
            angle = self.tick * 0.018 + index * 0.7
            radius = tile_px * (1.6 + 0.9 * _mix(self.seed, index, 0x3333))
            x = center_x + math.cos(angle) * radius
            y = center_y + math.sin(angle * 1.3) * radius * 0.55
            pulse = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(self.tick * 0.12 + index))
            alpha = int(180 * pulse * self.time.night)
            if alpha <= 0:
                continue
            color = QColor(COZY_FIREFLY)
            color.setAlpha(alpha)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(x, y), 2.0, 2.0)
            glow = QColor(COZY_FIREFLY_GLOW)
            glow.setAlpha(max(0, alpha // 4))
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(x, y), 5.0, 5.0)

    def _paint_window_glow(self, painter: QPainter) -> None:
        tile_px = self._tile_px()
        alpha = int(70 * self.time.night)
        if alpha <= 0:
            return
        painter.setPen(Qt.PenStyle.NoPen)
        for offset_x in (-0.34, 0.34):
            sx, sy = self._screen(0.5 + offset_x, 0.62)
            glow = QRadialGradient(QPointF(sx, sy), tile_px * 1.1)
            start = QColor(COZY_WINDOW)
            start.setAlpha(alpha)
            end = QColor(COZY_WINDOW)
            end.setAlpha(0)
            glow.setColorAt(0.0, start)
            glow.setColorAt(1.0, end)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(sx, sy), tile_px * 1.1, tile_px * 0.8)

    def _paint_smoke(self, painter: QPainter) -> None:
        tile_px = self._tile_px()
        sx, sy = self._screen(0.86, 0.18)
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(7):
            age = ((self.tick * 0.018) + index / 7.0) % 1.0
            x = sx + math.sin(age * 4.0 + index) * tile_px * 0.35
            y = sy - age * tile_px * 3.2
            size = tile_px * (0.16 + age * 0.24)
            alpha = int(70 * (1.0 - age))
            if alpha <= 0:
                continue
            smoke = QColor(COZY_SMOKE)
            smoke.setAlpha(alpha)
            painter.setBrush(smoke)
            painter.drawEllipse(QPointF(x, y), size, size)

    def _paint_embers(self, painter: QPainter, rect: QRectF) -> None:
        width = rect.width()
        height = rect.height()
        if width <= 0 or height <= 0:
            return
        count = 14 + 6 * min(2, self._layer_heat)
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(count):
            base_x = _mix(self.seed, index, 0x4444) * width
            age = ((self.tick * 0.01) + index / count) % 1.0
            x = (base_x + math.sin(age * 6.0 + index) * 12.0) % width
            y = height * 0.92 - age * height * 0.8
            alpha = int(150 * (1.0 - age))
            if alpha <= 0:
                continue
            color = QColor(COZY_EMBER)
            color.setAlpha(alpha)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(x, y), 1.8, 1.8)

    def _paint_rain(self, painter: QPainter, rect: QRectF) -> None:
        width = rect.width()
        height = rect.height()
        if width <= 0 or height <= 0:
            return
        intensity = _clamp(self.weather.intensity)
        count = int(70 + 130 * intensity)
        alpha = int(60 + 90 * intensity)
        rain = QColor(COZY_RAIN)
        rain.setAlpha(alpha)
        painter.setPen(QPen(rain, 1.0))
        for index in range(count):
            base_x = _mix(self.seed, index, 0x5555) * width
            base_y = _mix(self.seed, index, 0x6666) * height
            speed = 140.0 + 120.0 * _mix(self.seed, index, 0x7777)
            x = (base_x + self.tick * 4.0) % width
            y = (base_y + self.tick * speed * 0.016) % height
            length = 7.0 + 8.0 * _mix(self.seed, index, 0x8888)
            painter.drawLine(QPointF(x, y), QPointF(x - 1.4, y + length))

    def _paint_ripples(self, painter: QPainter) -> None:
        tile_px = self._tile_px()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for index in range(5):
            phase = ((self.tick * 0.03) + index / 5.0) % 1.0
            sx, sy = self._screen(-0.9 + index * 0.45, 1.05)
            radius = tile_px * (0.15 + phase * 0.75)
            alpha = int(90 * (1.0 - phase) * self.weather.intensity)
            if alpha <= 0:
                continue
            ripple = QColor(COZY_RIPPLE)
            ripple.setAlpha(alpha)
            painter.setPen(QPen(ripple, 1.0))
            painter.drawEllipse(QPointF(sx, sy), radius, radius * 0.36)

    def _paint_vignette(self, painter: QPainter, rect: QRectF) -> None:
        width = rect.width()
        height = rect.height()
        if width <= 0 or height <= 0:
            return
        center = QPointF(width / 2.0, height / 2.0)
        radius = max(width, height) * 0.72
        gradient = QRadialGradient(center, radius)
        clear = QColor(COZY_VIGNETTE)
        clear.setAlpha(0)
        edge = QColor(COZY_VIGNETTE)
        edge.setAlpha(92)
        gradient.setColorAt(0.0, clear)
        gradient.setColorAt(0.72, clear)
        gradient.setColorAt(1.0, edge)
        painter.save()
        try:
            painter.fillRect(rect, gradient)
        finally:
            painter.restore()

    def _paint_grading(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        try:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            painter.fillRect(rect, QColor(COZY_GRADING))
        finally:
            painter.restore()

    def _paint_sleepy(self, painter: QPainter) -> None:
        for miner in self._miners():
            if int(_get(miner, "layer", 0) or 0) != self.viewed_layer:
                continue
            miner_id = int(_get(miner, "id", 0) or 0)
            if not self.is_sleepy(miner_id):
                continue
            center_x, center_y = self._miner_center(miner)
            sx, sy = self._screen(center_x, center_y)
            self._draw_zzz(painter, sx, sy, miner_id)

    def _draw_zzz(self, painter: QPainter, sx: float, sy: float, miner_id: int) -> None:
        tile_px = self._tile_px()
        painter.save()
        try:
            font = painter.font()
            font.setBold(True)
            font.setPointSize(max(7, int(tile_px * 0.32)))
            painter.setFont(font)
            for index in range(3):
                phase = ((self.tick * 0.02) + index / 3.0) % 1.0
                alpha = int(190 * (1.0 - phase))
                if alpha <= 0:
                    continue
                color = QColor(COZY_SLEEPY)
                color.setAlpha(alpha)
                painter.setPen(QPen(color))
                x = sx + tile_px * (0.35 + phase * 0.35) + math.sin(phase * 5.0) * 2.0
                y = sy - tile_px * (0.65 + phase * 0.8)
                painter.drawText(QPointF(x, y), "z")
        finally:
            painter.restore()
