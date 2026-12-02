"""Persisted visual-effect options (particles, text, shake and density)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = ["DENSITIES", "DENSITY_SCALE", "EffectSettings", "SETTINGS_PREFIX"]

SETTINGS_PREFIX = "fx"
DENSITIES: tuple[str, ...] = ("low", "medium", "high")
DENSITY_SCALE: dict[str, float] = {"low": 0.4, "medium": 1.0, "high": 1.6}

_PARTICLES_KEY = f"{SETTINGS_PREFIX}/particles"
_FLOATING_KEY = f"{SETTINGS_PREFIX}/floating_numbers"
_SHAKE_KEY = f"{SETTINGS_PREFIX}/camera_shake"
_REDUCE_KEY = f"{SETTINGS_PREFIX}/reduce_motion"
_DENSITY_KEY = f"{SETTINGS_PREFIX}/density"
_RUNNING_LINE_KEY = f"{SETTINGS_PREFIX}/show_running_line"


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(value)


def _as_density(value: Any, default: str = "medium") -> str:
    text = str(value or "").strip().lower()
    return text if text in DENSITIES else default


@dataclass(slots=True)
class EffectSettings:
    """Visual-effect switches loaded from and saved to QSettings."""

    particles: bool = True
    floating_numbers: bool = True
    camera_shake: bool = False
    reduce_motion: bool = False
    density: str = "medium"
    show_running_line: bool = True

    @property
    def density_scale(self) -> float:
        """Return the particle-count multiplier for :attr:`density`."""
        return DENSITY_SCALE.get(self.density, 1.0)

    def clamped(self) -> EffectSettings:
        """Return a copy with the density normalised."""
        return EffectSettings(
            particles=bool(self.particles),
            floating_numbers=bool(self.floating_numbers),
            camera_shake=bool(self.camera_shake),
            reduce_motion=bool(self.reduce_motion),
            density=_as_density(self.density),
            show_running_line=bool(self.show_running_line),
        )

    @classmethod
    def load(cls, settings: Any = None) -> EffectSettings:
        """Read the effect switches from QSettings (defaults when missing)."""
        if settings is None:
            try:
                from minesim.ui.floating_panel import ensure_settings_names

                settings = ensure_settings_names()
            except Exception:
                return cls()
        try:
            return cls(
                particles=_as_bool(settings.value(_PARTICLES_KEY, True), True),
                floating_numbers=_as_bool(settings.value(_FLOATING_KEY, True), True),
                camera_shake=_as_bool(settings.value(_SHAKE_KEY, False), False),
                reduce_motion=_as_bool(settings.value(_REDUCE_KEY, False), False),
                density=_as_density(settings.value(_DENSITY_KEY, "medium")),
                show_running_line=_as_bool(settings.value(_RUNNING_LINE_KEY, True), True),
            )
        except Exception:
            return cls()

    def save(self, settings: Any = None) -> None:
        """Persist the effect switches to QSettings."""
        if settings is None:
            try:
                from minesim.ui.floating_panel import ensure_settings_names

                settings = ensure_settings_names()
            except Exception:
                return
        try:
            settings.setValue(_PARTICLES_KEY, bool(self.particles))
            settings.setValue(_FLOATING_KEY, bool(self.floating_numbers))
            settings.setValue(_SHAKE_KEY, bool(self.camera_shake))
            settings.setValue(_REDUCE_KEY, bool(self.reduce_motion))
            settings.setValue(_DENSITY_KEY, _as_density(self.density))
            settings.setValue(_RUNNING_LINE_KEY, bool(self.show_running_line))
            settings.sync()
        except Exception:
            pass
