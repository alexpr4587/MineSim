"""Floating words and numbers that pop, rise and fade."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["MAX_FLOATING_TEXTS", "FloatingText", "FloatingTextLayer"]

MAX_FLOATING_TEXTS = 48


@dataclass(slots=True)
class FloatingText:
    """One short-lived label anchored in world coordinates."""

    text: str
    x: float
    y: float
    color: str = "#ffffff"
    life: float = 1.1
    max_life: float = 1.1
    size: int = 11
    rise: float = 1.1

    def __post_init__(self) -> None:
        self.max_life = max(0.0001, float(self.max_life))
        self.life = min(float(self.life), self.max_life)
        self.size = max(6, int(self.size))

    @property
    def alpha(self) -> int:
        """Return the current alpha in ``[0, 255]``."""
        return int(255 * max(0.0, min(1.0, self.life / self.max_life)))

    def advance(self, dt: float) -> None:
        """Rise and age the text by ``dt`` seconds."""
        dt = max(0.0, float(dt))
        self.life -= dt
        self.y -= float(self.rise) * dt

    def snapshot(self) -> tuple[object, ...]:
        """Return a rounded, comparable copy of the text state."""
        return (self.text, round(self.x, 5), round(self.y, 5), self.color, self.size)


class FloatingTextLayer:
    """A capped list of floating texts."""

    def __init__(self, capacity: int = MAX_FLOATING_TEXTS) -> None:
        self.capacity = max(0, int(capacity))
        self._texts: list[FloatingText] = []

    @property
    def texts(self) -> list[FloatingText]:
        """The live floating texts."""
        return self._texts

    def __len__(self) -> int:
        return len(self._texts)

    def clear(self) -> None:
        """Remove every floating text."""
        self._texts.clear()

    def spawn(
        self,
        text: str,
        x: float,
        y: float,
        *,
        color: str = "#ffffff",
        life: float = 1.1,
        size: int = 11,
        rise: float = 1.1,
    ) -> FloatingText | None:
        """Add one text, or return None when the layer is full."""
        if len(self._texts) >= self.capacity:
            return None
        item = FloatingText(
            text=str(text),
            x=float(x),
            y=float(y),
            color=str(color),
            life=float(life),
            max_life=float(life),
            size=int(size),
            rise=float(rise),
        )
        self._texts.append(item)
        return item

    def advance(self, dt: float) -> None:
        """Age every text and drop the dead ones."""
        if dt <= 0.0:
            return
        for item in self._texts:
            item.advance(dt)
        self._texts = [item for item in self._texts if item.life > 0.0]

    def snapshot(self) -> tuple[tuple[object, ...], ...]:
        """Return a comparable snapshot of every live text."""
        return tuple(item.snapshot() for item in self._texts)
