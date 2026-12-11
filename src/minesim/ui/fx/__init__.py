"""Soft, deterministic visual effects for the world view and HUD."""

from __future__ import annotations

from minesim.ui.fx.floating_text import MAX_FLOATING_TEXTS, FloatingText, FloatingTextLayer
from minesim.ui.fx.particles import MAX_PARTICLES, Particle, ParticlePool
from minesim.ui.fx.pulses import (
    MAX_RING_PULSES,
    HudPulse,
    MoneyCounter,
    PulseLayer,
    RingPulse,
    ScreenGlow,
    ZoomPulse,
)
from minesim.ui.fx.rng import FxRandom
from minesim.ui.fx.settings import DENSITIES, DENSITY_SCALE, EffectSettings
from minesim.ui.fx.shake import Shake
from minesim.ui.fx.system import BASE_BUDGET_PER_SECOND, RARE_ORES, EffectSystem

__all__ = [
    "BASE_BUDGET_PER_SECOND",
    "DENSITIES",
    "DENSITY_SCALE",
    "EffectSettings",
    "EffectSystem",
    "FloatingText",
    "FloatingTextLayer",
    "FxRandom",
    "HudPulse",
    "MAX_FLOATING_TEXTS",
    "MAX_PARTICLES",
    "MAX_RING_PULSES",
    "MoneyCounter",
    "Particle",
    "ParticlePool",
    "PulseLayer",
    "RARE_ORES",
    "RingPulse",
    "ScreenGlow",
    "Shake",
    "ZoomPulse",
]
