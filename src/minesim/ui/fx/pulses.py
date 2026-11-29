"""HUD pulses, ring pulses, zoom pulses, glow and the rolling money counter."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "HudPulse",
    "MoneyCounter",
    "PulseLayer",
    "RingPulse",
    "ScreenGlow",
    "ZoomPulse",
]

MAX_RING_PULSES = 32


@dataclass(slots=True)
class RingPulse:
    """A growing ring (or a soft filled bloom) in world coordinates."""

    x: float
    y: float
    color: str = "#f2a541"
    radius: float = 1.0
    life: float = 0.5
    max_life: float = 0.5
    width: float = 2.0
    filled: bool = False
    kind: str = "ring"

    def __post_init__(self) -> None:
        self.max_life = max(0.0001, float(self.max_life))
        self.life = min(float(self.life), self.max_life)

    @property
    def progress(self) -> float:
        """Return how far through its life the pulse is (0 to 1)."""
        return max(0.0, min(1.0, 1.0 - self.life / self.max_life))

    @property
    def alpha(self) -> int:
        """Return the current alpha in ``[0, 255]``."""
        return int(255 * max(0.0, min(1.0, self.life / self.max_life)))

    def advance(self, dt: float) -> None:
        """Age the pulse by ``dt`` seconds."""
        self.life -= max(0.0, float(dt))

    def snapshot(self) -> tuple[object, ...]:
        """Return a rounded, comparable copy of the pulse state."""
        return (self.kind, round(self.x, 5), round(self.y, 5), round(self.life, 5))


class PulseLayer:
    """A capped list of ring and bloom pulses."""

    def __init__(self, capacity: int = MAX_RING_PULSES) -> None:
        self.capacity = max(0, int(capacity))
        self._pulses: list[RingPulse] = []

    @property
    def pulses(self) -> list[RingPulse]:
        """The live pulses."""
        return self._pulses

    def __len__(self) -> int:
        return len(self._pulses)

    def clear(self) -> None:
        """Remove every pulse."""
        self._pulses.clear()

    def spawn(
        self,
        x: float,
        y: float,
        *,
        color: str = "#f2a541",
        radius: float = 1.0,
        life: float = 0.5,
        width: float = 2.0,
        filled: bool = False,
        kind: str = "ring",
    ) -> RingPulse | None:
        """Add one pulse, or return None when the layer is full."""
        if len(self._pulses) >= self.capacity:
            return None
        pulse = RingPulse(
            x=float(x),
            y=float(y),
            color=str(color),
            radius=float(radius),
            life=float(life),
            max_life=float(life),
            width=float(width),
            filled=bool(filled),
            kind=str(kind),
        )
        self._pulses.append(pulse)
        return pulse

    def advance(self, dt: float) -> None:
        """Age every pulse and drop the dead ones."""
        if dt <= 0.0:
            return
        for pulse in self._pulses:
            pulse.advance(dt)
        self._pulses = [pulse for pulse in self._pulses if pulse.life > 0.0]

    def snapshot(self) -> tuple[tuple[object, ...], ...]:
        """Return a comparable snapshot of every live pulse."""
        return tuple(pulse.snapshot() for pulse in self._pulses)


class ZoomPulse:
    """A short triangular zoom bump (three percent by default)."""

    def __init__(self, amount: float = 0.03, duration: float = 0.35) -> None:
        self.amount = max(0.0, float(amount))
        self.duration = max(0.0001, float(duration))
        self.time = 0.0
        self.enabled = True

    @property
    def active(self) -> bool:
        """Whether a zoom bump is currently running."""
        return self.enabled and self.time > 0.0

    def trigger(self, amount: float | None = None) -> None:
        """Start a zoom bump."""
        if not self.enabled:
            return
        if amount is not None:
            self.amount = max(0.0, float(amount))
        self.time = self.duration

    def advance(self, dt: float) -> None:
        """Age the bump."""
        self.time = max(0.0, self.time - max(0.0, float(dt)))

    def factor(self) -> float:
        """Return the current zoom factor."""
        if not self.active:
            return 1.0
        progress = 1.0 - self.time / self.duration
        envelope = 1.0 - abs(2.0 * progress - 1.0)
        return 1.0 + self.amount * max(0.0, min(1.0, envelope))

    def reset(self) -> None:
        """Stop the bump immediately."""
        self.time = 0.0


class ScreenGlow:
    """A soft screen-edge glow that fades out."""

    def __init__(self, duration: float = 0.9) -> None:
        self.duration = max(0.0001, float(duration))
        self.time = 0.0
        self.amount = 0.0
        self.enabled = True

    @property
    def intensity(self) -> float:
        """Return the current glow intensity in ``[0, 1]``."""
        if not self.enabled or self.time <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.time / self.duration)) * self.amount

    def trigger(self, amount: float = 1.0) -> None:
        """Start or refresh the glow."""
        if not self.enabled:
            return
        self.amount = max(0.0, min(1.0, float(amount)))
        self.time = self.duration

    def advance(self, dt: float) -> None:
        """Age the glow."""
        self.time = max(0.0, self.time - max(0.0, float(dt)))

    def reset(self) -> None:
        """Stop the glow immediately."""
        self.time = 0.0
        self.amount = 0.0


class MoneyCounter:
    """A money display that rolls smoothly towards a target value."""

    def __init__(self, value: int = 0) -> None:
        self.display = float(value)
        self.target = int(value)
        self.initialised = True

    @property
    def value(self) -> int:
        """Return the rounded displayed value."""
        return int(round(self.display))

    @property
    def at_target(self) -> bool:
        """Whether the display has reached the target."""
        return self.value == self.target

    def text(self) -> str:
        """Return the display value as text."""
        return str(self.value)

    def set_target(self, value: int, *, animate: bool = True) -> None:
        """Set the target value, snapping on the first call."""
        target = int(value)
        if not self.initialised or not animate:
            self.display = float(target)
            self.target = target
            self.initialised = True
            return
        self.target = target

    def advance(self, dt: float) -> None:
        """Move the display towards the target by ``dt`` seconds."""
        dt = max(0.0, float(dt))
        difference = self.target - self.display
        if difference == 0.0:
            return
        step = max(1.0, abs(difference) * 9.0 * dt)
        if abs(difference) <= step:
            self.display = float(self.target)
        else:
            self.display += step if difference > 0.0 else -step

    def reset(self, value: int = 0) -> None:
        """Snap the counter to ``value``."""
        self.display = float(value)
        self.target = int(value)
        self.initialised = True


class HudPulse:
    """A decaying value used to pulse a HUD label."""

    def __init__(self) -> None:
        self.value = 0.0

    @property
    def active(self) -> bool:
        """Whether the pulse is still visible."""
        return self.value > 0.0

    def trigger(self, amount: float = 1.0) -> None:
        """Add a pulse."""
        self.value = min(1.5, self.value + max(0.0, float(amount)))

    def advance(self, dt: float) -> None:
        """Decay the pulse."""
        self.value = max(0.0, self.value - max(0.0, float(dt)) * 4.0)

    def reset(self) -> None:
        """Stop the pulse."""
        self.value = 0.0
