"""UI-side cozy events (never published by the deterministic core)."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["WeatherChanged"]


@dataclass(frozen=True, slots=True)
class WeatherChanged:
    """The visual weather window changed on the surface."""

    kind: str
    starts: int = 0
    ends: int = 0
