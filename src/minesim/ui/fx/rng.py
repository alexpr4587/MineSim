"""A tiny deterministic random stream for visual effects.

The stream is seeded from the game tick and the effect sequence number,
so the same event at the same tick always produces the same particles.
It reuses the pure splitmix64 helpers from :mod:`minesim.core.rng`.
"""

from __future__ import annotations

from minesim.core.rng import MASK64, mix64, unit

__all__ = ["FxRandom"]


class FxRandom:
    """A small deterministic random stream for effect spawn parameters."""

    def __init__(self, seed: int = 0) -> None:
        self._state = int(seed) & MASK64

    def next(self) -> int:
        """Return the next 64-bit value and advance the stream."""
        self._state = mix64(self._state)
        return self._state

    def unit(self) -> float:
        """Return a float in ``[0, 1)``."""
        return unit(self.next())

    def range(self, low: float, high: float) -> float:
        """Return a float in ``[low, high)``."""
        return float(low) + (float(high) - float(low)) * self.unit()

    def int(self, low: int, high: int) -> int:
        """Return an integer in ``[low, high]`` (inclusive)."""
        low = int(low)
        high = int(high)
        if high <= low:
            return low
        return low + int(self.unit() * (high - low + 1))
