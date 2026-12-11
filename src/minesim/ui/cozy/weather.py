"""Deterministic, visual-only surface weather.

Weather is a pure function of the world seed and the game tick. It never
touches gameplay: the overlay only draws rain, a cooler tint and
ripples. Underground layers are always dry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from minesim.core.rng import mix64

__all__ = [
    "CLEAR",
    "DEFAULT_CYCLE_TICKS",
    "RAIN",
    "Weather",
    "weather_at",
]

CLEAR = "clear"
RAIN = "rain"
DEFAULT_CYCLE_TICKS = 12000
_SALT = 0xC02FEA7
_OFFSET_SALT = 0x51A7
_DURATION_SALT = 0xD0A7
_INTENSITY_SALT = 0x1A7E


def _config_int(config: Any, name: str, default: int) -> int:
    value = getattr(config, name, default) if config is not None else default
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return default


def _config_float(config: Any, name: str, default: float) -> float:
    value = getattr(config, name, default) if config is not None else default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True, slots=True)
class Weather:
    """One deterministic weather window."""

    kind: str
    starts: int
    ends: int
    intensity: float

    @property
    def is_rain(self) -> bool:
        """Whether this window is rain."""
        return self.kind == RAIN

    def active_at(self, tick: int) -> bool:
        """Return True when ``tick`` lies inside this window."""
        return int(self.starts) <= int(tick) < int(self.ends)


def weather_at(seed: int, tick: int, config: Any = None) -> Weather:
    """Return the weather window covering ``tick`` for ``seed``.

    The timeline is split into fixed cycles. Each cycle decides once,
    deterministically, whether it rains; rainy cycles place a single
    window of a few minutes inside the cycle. The same inputs always
    produce the same window.
    """
    tick = max(0, int(tick))
    cycle = _config_int(config, "weather_cycle_ticks", DEFAULT_CYCLE_TICKS)
    chance = max(0.0, min(1.0, _config_float(config, "weather_chance", 0.55)))
    minimum = _config_int(config, "weather_min_duration_ticks", 1800)
    maximum = max(minimum, _config_int(config, "weather_max_duration_ticks", 4200))
    maximum = min(maximum, max(1, cycle - 1))
    minimum = min(minimum, maximum)

    index = tick // cycle
    cycle_start = index * cycle
    cycle_end = cycle_start + cycle
    decision = mix64(int(seed), index, _SALT)
    chosen = (decision & 0xFFFF) / 65536.0 < chance
    if not chosen:
        return Weather(CLEAR, cycle_start, cycle_end, 0.0)

    duration = minimum + (mix64(int(seed), index, _DURATION_SALT) % (maximum - minimum + 1))
    span = max(1, cycle - duration)
    offset = mix64(int(seed), index, _OFFSET_SALT) % span
    starts = cycle_start + offset
    ends = starts + duration
    intensity = 0.55 + 0.45 * ((mix64(int(seed), index, _INTENSITY_SALT) & 0xFFFF) / 65535.0)
    return Weather(RAIN, starts, ends, float(intensity))
