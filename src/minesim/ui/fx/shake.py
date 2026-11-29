"""A tiny camera shake driven by decaying trauma."""

from __future__ import annotations

from minesim.core.rng import mix64, unit

__all__ = ["Shake"]


class Shake:
    """Trauma-based camera shake with very small amplitudes."""

    def __init__(self, seed: int = 0, *, max_px: float = 4.0) -> None:
        self.seed = int(seed)
        self.max_px = max(0.0, float(max_px))
        self.enabled = True
        self.trauma = 0.0
        self.time = 0.0

    def add(self, amount: float) -> None:
        """Add trauma in ``[0, 1]`` (ignored while disabled)."""
        if not self.enabled:
            return
        self.trauma = max(0.0, min(1.0, self.trauma + float(amount)))

    def advance(self, dt: float) -> None:
        """Decay trauma and advance the noise clock."""
        dt = max(0.0, float(dt))
        self.time += dt
        self.trauma = max(0.0, self.trauma - dt * 1.7)

    def reset(self) -> None:
        """Drop all trauma."""
        self.trauma = 0.0

    def offset(self) -> tuple[float, float]:
        """Return the current pixel offset (zero when calm or disabled)."""
        if not self.enabled or self.trauma <= 0.0 or self.max_px <= 0.0:
            return (0.0, 0.0)
        amount = self.trauma * self.trauma
        sample = int(self.time * 1000.0)
        dx = (unit(mix64(self.seed, sample, 11)) * 2.0 - 1.0) * amount * self.max_px
        dy = (unit(mix64(self.seed, sample, 23)) * 2.0 - 1.0) * amount * self.max_px
        return (dx, dy)
