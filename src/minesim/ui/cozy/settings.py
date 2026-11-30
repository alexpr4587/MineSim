"""Persisted cozy-look options (time of day, weather, lights and sound)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = ["LIGHTING_QUALITIES", "CozySettings", "SETTINGS_PREFIX"]

SETTINGS_PREFIX = "cozy"
LIGHTING_QUALITIES: tuple[str, ...] = ("off", "low", "high")

_COZY_LOOK_KEY = f"{SETTINGS_PREFIX}/cozy_look"
_TIME_KEY = f"{SETTINGS_PREFIX}/time_of_day"
_WEATHER_KEY = f"{SETTINGS_PREFIX}/weather"
_LIGHTING_KEY = f"{SETTINGS_PREFIX}/lighting"
_AMBIENT_KEY = f"{SETTINGS_PREFIX}/ambient_sound"


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(value)


def _as_lighting(value: Any, default: str = "high") -> str:
    text = str(value or "").strip().lower()
    return text if text in LIGHTING_QUALITIES else default


@dataclass(slots=True)
class CozySettings:
    """Cozy-look switches loaded from and saved to QSettings."""

    cozy_look: bool = True
    time_of_day: bool = True
    weather: bool = True
    lighting: str = "high"
    ambient_sound: bool = True

    def clamped(self) -> CozySettings:
        """Return a copy with normalised values."""
        return CozySettings(
            cozy_look=bool(self.cozy_look),
            time_of_day=bool(self.time_of_day),
            weather=bool(self.weather),
            lighting=_as_lighting(self.lighting),
            ambient_sound=bool(self.ambient_sound),
        )

    @classmethod
    def load(cls, settings: Any = None) -> CozySettings:
        """Read the cozy switches from QSettings (defaults when missing)."""
        if settings is None:
            try:
                from minesim.ui.floating_panel import ensure_settings_names

                settings = ensure_settings_names()
            except Exception:
                return cls()
        try:
            return cls(
                cozy_look=_as_bool(settings.value(_COZY_LOOK_KEY, True), True),
                time_of_day=_as_bool(settings.value(_TIME_KEY, True), True),
                weather=_as_bool(settings.value(_WEATHER_KEY, True), True),
                lighting=_as_lighting(settings.value(_LIGHTING_KEY, "high")),
                ambient_sound=_as_bool(settings.value(_AMBIENT_KEY, True), True),
            )
        except Exception:
            return cls()

    def save(self, settings: Any = None) -> None:
        """Persist the cozy switches to QSettings."""
        if settings is None:
            try:
                from minesim.ui.floating_panel import ensure_settings_names

                settings = ensure_settings_names()
            except Exception:
                return
        try:
            settings.setValue(_COZY_LOOK_KEY, bool(self.cozy_look))
            settings.setValue(_TIME_KEY, bool(self.time_of_day))
            settings.setValue(_WEATHER_KEY, bool(self.weather))
            settings.setValue(_LIGHTING_KEY, _as_lighting(self.lighting))
            settings.setValue(_AMBIENT_KEY, bool(self.ambient_sound))
            sync = getattr(settings, "sync", None)
            if callable(sync):
                sync()
        except Exception:
            pass
