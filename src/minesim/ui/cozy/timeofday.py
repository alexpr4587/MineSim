"""Smooth, deterministic time of day for the surface layer.

The function is a pure function of the game tick. It only changes
visuals: a colour tint, an ambient level in ``[0, 1]`` and a night
factor. Underground layers keep their own ambient from ``layers.json``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = [
    "DAY_LENGTH_TICKS",
    "PHASES",
    "TimeOfDay",
    "for_config",
    "phase_fraction",
    "sample",
]

DAY_LENGTH_TICKS = 24000
PHASES: tuple[str, ...] = ("dawn", "day", "dusk", "night")

# ``(fraction, tint, ambient, night)`` keyframes. The first and last
# keyframes are identical so the curve is continuous and periodic.
_KEYFRAMES: tuple[tuple[float, tuple[float, float, float], float, float], ...] = (
    (0.00, (0.46, 0.52, 0.78), 0.34, 1.00),
    (0.12, (0.52, 0.58, 0.82), 0.40, 0.88),
    (0.20, (1.06, 0.84, 0.72), 0.74, 0.18),
    (0.30, (1.00, 1.00, 1.00), 1.00, 0.00),
    (0.62, (1.00, 1.00, 1.00), 1.00, 0.00),
    (0.74, (1.08, 0.86, 0.66), 0.80, 0.10),
    (0.82, (1.14, 0.72, 0.50), 0.64, 0.30),
    (0.90, (0.54, 0.58, 0.82), 0.42, 0.82),
    (1.00, (0.46, 0.52, 0.78), 0.34, 1.00),
)

_PHASE_FRACTIONS: dict[str, float] = {
    "dawn": 0.20,
    "day": 0.45,
    "dusk": 0.80,
    "night": 0.00,
}


def _smoothstep(value: float) -> float:
    return value * value * (3.0 - 2.0 * value)


def _config_day_length(config: Any) -> int:
    value = getattr(config, "day_length_ticks", DAY_LENGTH_TICKS)
    try:
        length = int(value)
    except (TypeError, ValueError):
        return DAY_LENGTH_TICKS
    return max(1, length)


@dataclass(frozen=True, slots=True)
class TimeOfDay:
    """Visual state of the sun for one tick."""

    tick: int
    fraction: float
    phase: str
    tint: tuple[float, float, float]
    ambient: float
    night: float


def phase_fraction(phase: str) -> float:
    """Return the canonical day fraction for a named phase."""
    return _PHASE_FRACTIONS.get(str(phase).strip().lower(), 0.45)


def _phase_name(night: float, fraction: float) -> str:
    if night >= 0.6:
        return "night"
    if 0.16 <= fraction < 0.32:
        return "dawn"
    if 0.70 <= fraction < 0.88:
        return "dusk"
    return "day"


def sample(tick: int, day_length_ticks: int = DAY_LENGTH_TICKS) -> TimeOfDay:
    """Return the :class:`TimeOfDay` for ``tick``.

    The curve interpolates smoothly between dawn, day, golden dusk and a
    soft blue night. It is continuous at every tick and repeats exactly
    every ``day_length_ticks`` ticks.
    """
    length = max(1, int(day_length_ticks))
    tick = int(tick)
    wrapped = tick % length
    fraction = wrapped / float(length)

    for index in range(len(_KEYFRAMES) - 1):
        start = _KEYFRAMES[index]
        end = _KEYFRAMES[index + 1]
        if start[0] <= fraction <= end[0]:
            span = max(1e-9, end[0] - start[0])
            local = _smoothstep((fraction - start[0]) / span)
            tint = tuple(
                start[1][channel] + (end[1][channel] - start[1][channel]) * local
                for channel in range(3)
            )
            ambient = start[2] + (end[2] - start[2]) * local
            night = start[3] + (end[3] - start[3]) * local
            return TimeOfDay(
                tick=tick,
                fraction=fraction,
                phase=_phase_name(night, fraction),
                tint=(float(tint[0]), float(tint[1]), float(tint[2])),
                ambient=max(0.0, min(1.0, float(ambient))),
                night=max(0.0, min(1.0, float(night))),
            )

    last = _KEYFRAMES[-1]
    return TimeOfDay(
        tick=tick,
        fraction=fraction,
        phase=_phase_name(last[3], fraction),
        tint=(float(last[1][0]), float(last[1][1]), float(last[1][2])),
        ambient=max(0.0, min(1.0, float(last[2]))),
        night=max(0.0, min(1.0, float(last[3]))),
    )


def for_config(tick: int, config: Any) -> TimeOfDay:
    """Return the time of day using ``day_length_ticks`` from ``config``."""
    return sample(tick, _config_day_length(config))
