"""Cozy visual and ambient layer: time of day, weather, lights and life."""

from __future__ import annotations

from minesim.ui.cozy.events import WeatherChanged
from minesim.ui.cozy.lights import LIGHTING_QUALITIES, Light, LightLayer, compose_light_layer
from minesim.ui.cozy.overlay import CozyOverlay
from minesim.ui.cozy.settings import CozySettings
from minesim.ui.cozy.timeofday import PHASES, TimeOfDay, phase_fraction, sample
from minesim.ui.cozy.weather import Weather, weather_at

__all__ = [
    "LIGHTING_QUALITIES",
    "PHASES",
    "CozyOverlay",
    "CozySettings",
    "Light",
    "LightLayer",
    "TimeOfDay",
    "Weather",
    "WeatherChanged",
    "compose_light_layer",
    "phase_fraction",
    "sample",
    "weather_at",
]
