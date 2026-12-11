"""Small QPainter particles: dust, sparkles, coins, confetti and smoke."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["MAX_PARTICLES", "Particle", "ParticlePool"]

MAX_PARTICLES = 600


@dataclass(slots=True)
class Particle:
    """One pooled particle in world or screen space."""

    kind: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    life: float = 0.6
    max_life: float = 0.6
    size: float = 2.0
    color: str = "#ffffff"
    gravity: float = 0.0
    drag: float = 0.0
    space: str = "world"
    target_x: float | None = None
    target_y: float | None = None
    start_x: float = 0.0
    start_y: float = 0.0

    def __post_init__(self) -> None:
        self.max_life = max(0.0001, float(self.max_life))
        self.life = min(float(self.life), self.max_life)
        if self.target_x is not None:
            self.start_x = float(self.x)
            self.start_y = float(self.y)

    @property
    def progress(self) -> float:
        """Return how far through its life the particle is (0 to 1)."""
        return max(0.0, min(1.0, 1.0 - self.life / self.max_life))

    @property
    def alpha(self) -> int:
        """Return the current alpha in ``[0, 255]``."""
        return int(255 * max(0.0, min(1.0, self.life / self.max_life)))

    def advance(self, dt: float) -> None:
        """Move and age the particle by ``dt`` seconds."""
        dt = max(0.0, float(dt))
        self.life -= dt
        if self.target_x is not None and self.target_y is not None:
            t = self.progress
            ease = t * t * (3.0 - 2.0 * t)
            self.x = self.start_x + (self.target_x - self.start_x) * ease
            self.y = self.start_y + (self.target_y - self.start_y) * ease
            self.y -= 18.0 * t * (1.0 - t)
            return
        if self.drag > 0.0:
            factor = max(0.0, 1.0 - self.drag * dt)
            self.vx *= factor
            self.vy *= factor
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

    def snapshot(self) -> tuple[object, ...]:
        """Return a rounded, comparable copy of the particle state."""
        return (
            self.kind,
            round(self.x, 5),
            round(self.y, 5),
            round(self.vx, 5),
            round(self.vy, 5),
            round(self.life, 5),
            self.color,
            self.space,
        )


class ParticlePool:
    """A fixed-capacity pool of particles."""

    def __init__(self, capacity: int = MAX_PARTICLES) -> None:
        self.capacity = max(0, int(capacity))
        self._particles: list[Particle] = []

    @property
    def particles(self) -> list[Particle]:
        """The live particles."""
        return self._particles

    def __len__(self) -> int:
        return len(self._particles)

    def kinds(self) -> list[str]:
        """Return the kind of every live particle."""
        return [particle.kind for particle in self._particles]

    def clear(self) -> None:
        """Remove every particle."""
        self._particles.clear()

    def spawn(
        self,
        kind: str,
        x: float,
        y: float,
        *,
        vx: float = 0.0,
        vy: float = 0.0,
        life: float = 0.6,
        size: float = 2.0,
        color: str = "#ffffff",
        gravity: float = 0.0,
        drag: float = 0.0,
        space: str = "world",
        target_x: float | None = None,
        target_y: float | None = None,
    ) -> Particle | None:
        """Add one particle, or return None when the pool is full."""
        if len(self._particles) >= self.capacity:
            return None
        particle = Particle(
            kind=str(kind),
            x=float(x),
            y=float(y),
            vx=float(vx),
            vy=float(vy),
            life=float(life),
            max_life=float(life),
            size=float(size),
            color=str(color),
            gravity=float(gravity),
            drag=float(drag),
            space=str(space),
            target_x=target_x,
            target_y=target_y,
        )
        self._particles.append(particle)
        return particle

    def advance(self, dt: float) -> None:
        """Age every particle and drop the dead ones."""
        if dt <= 0.0:
            return
        for particle in self._particles:
            particle.advance(dt)
        self._particles = [particle for particle in self._particles if particle.life > 0.0]

    def snapshot(self) -> tuple[tuple[object, ...], ...]:
        """Return a comparable snapshot of every live particle."""
        return tuple(particle.snapshot() for particle in self._particles)
