"""Tests for the visual-effects package (prompt 40)."""

from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from minesim.core.content import load_content
from minesim.core.events import (
    AchievementUnlocked,
    EnergySpent,
    MineAttempted,
    OreMined,
    UpgradeBought,
)
from minesim.core.game import Game

pytest.importorskip("PySide6")

from minesim.ui.fx.particles import MAX_PARTICLES, ParticlePool  # noqa: E402
from minesim.ui.fx.pulses import MoneyCounter  # noqa: E402
from minesim.ui.fx.settings import EffectSettings  # noqa: E402
from minesim.ui.fx.system import EffectSystem  # noqa: E402
from minesim.ui.hud import HUD  # noqa: E402


class FakeView:
    """A minimal stand-in for the world view used by the pure effect tests."""

    viewed_layer = 0
    camera_x = 5.5
    camera_y = 5.5
    tile_px = 32

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        return (float(x) * 32.0, float(y) * 32.0)

    def width(self) -> int:
        return 640

    def height(self) -> int:
        return 480


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _fake_game(tick: int = 100) -> SimpleNamespace:
    miner = SimpleNamespace(
        layer=0,
        x=5,
        y=5,
        money=100,
        energy=300,
        battery_capacity=300,
    )
    return SimpleNamespace(
        tick=tick,
        seed=7,
        content=load_content(),
        miner=miner,
        engine=None,
    )


def _system(settings: EffectSettings | None = None) -> EffectSystem:
    return EffectSystem(_fake_game(), world_view=FakeView(), settings=settings)


def test_particle_pool_is_capped() -> None:
    pool = ParticlePool()
    for index in range(MAX_PARTICLES + 250):
        pool.spawn("dust", index, 0)
    assert len(pool) == MAX_PARTICLES
    assert len(pool.particles) <= 600


def test_ore_mined_spawns_dust_and_floating_text() -> None:
    effects = _system()
    effects.handle_event(OreMined(miner_id=0, ore_id="coal", amount=2, layer=0))
    assert "dust" in effects.particles.kinds()
    assert len(effects.floating.texts) == 1
    assert effects.floating.texts[0].text == "+2 coal"
    assert "dust" in effects.effect_log


def test_rare_ore_sparkles_and_zooms() -> None:
    effects = _system()
    effects.handle_event(OreMined(miner_id=0, ore_id="gold", amount=1, layer=0))
    assert "sparkle" in effects.particles.kinds()
    effects.advance(0.1)
    assert effects.zoom.factor() > 1.0
    assert effects.floating.texts[0].size == 15
    assert "rare_sparkle" in effects.effect_log


def test_reduce_motion_keeps_particles_but_drops_pulses() -> None:
    settings = EffectSettings(
        particles=True,
        floating_numbers=True,
        camera_shake=True,
        reduce_motion=True,
        density="high",
    )
    effects = _system(settings)
    effects.handle_event(OreMined(miner_id=0, ore_id="gold", amount=1, layer=0))
    effects.handle_event(UpgradeBought(miner_id=0, id="cargo", level=2))
    effects.handle_event(AchievementUnlocked(id="first_dig"))
    effects.handle_event(MineAttempted(miner_id=0, success=True))
    assert effects.shake.enabled is False
    assert effects.shake.trauma == 0.0
    assert effects.zoom.factor() == 1.0
    assert len(effects.rings) == 0
    assert effects.glow.intensity == 0.0
    assert "dust" in effects.particles.kinds()


def test_budget_at_twenty_x_allows_only_important_effects() -> None:
    effects = _system()
    effects.set_speed(20)
    budget = effects.budget_per_second
    for _ in range(1000):
        effects.handle_event(OreMined(miner_id=0, ore_id="coal", amount=1, layer=0))
    assert effects.effects_this_second <= budget
    accepted = effects.accepted_effects
    effects.handle_event(OreMined(miner_id=0, ore_id="gold", amount=1, layer=0))
    assert effects.accepted_effects == accepted + 1
    assert "sparkle" in effects.particles.kinds()
    assert "rare_sparkle" in effects.effect_log


def test_money_counter_rolls_to_target() -> None:
    counter = MoneyCounter(0)
    counter.set_target(1000)
    assert counter.text() == "0"
    counter.advance(0.5)
    assert counter.value > 0
    for _ in range(20):
        counter.advance(0.1)
    assert counter.at_target
    assert counter.text() == "1000"


def test_low_energy_reaches_the_hud(qapp) -> None:
    game = Game.new()
    hud = HUD(game)
    effects = EffectSystem(game, hud=hud)
    game.miner.energy = 10
    effects.handle_event(EnergySpent(miner_id=0, amount=5))
    assert hud.low_energy_active is True
    game.miner.energy = game.miner.battery_capacity
    effects.handle_event(EnergySpent(miner_id=0, amount=1))
    assert hud.low_energy_active is False
    hud.close()


def test_effects_are_deterministic_for_the_same_tick() -> None:
    first = _system()
    second = _system()
    for effects in (first, second):
        effects.handle_event(OreMined(miner_id=0, ore_id="gold", amount=1, layer=0))
        effects.handle_event(MineAttempted(miner_id=0, success=True))
        effects.advance(0.1)
    assert first.snapshot() == second.snapshot()


def test_options_panel_has_visual_section(qapp, monkeypatch) -> None:
    from minesim.ui.options_panel import OptionsPanel

    monkeypatch.setattr(EffectSettings, "save", lambda self, target=None: None)
    panel = OptionsPanel()
    assert "Visual" in panel.sections
    panel.effect_settings = EffectSettings()
    panel.sync_controls()
    panel.particles_checkbox.setChecked(False)
    assert panel.effect_settings.particles is False
    panel.density_combo.setCurrentIndex(panel.density_combo.findData("high"))
    assert panel.effect_settings.density == "high"
    panel.close()
