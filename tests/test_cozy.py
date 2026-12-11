"""Tests for the cozy ambience layer (prompt 41)."""

from __future__ import annotations

import time

import numpy as np
import pytest

from minesim.audio.ambience import ambience_length, load_ambience_beds, render_ambience
from minesim.audio.backend import NullBackend
from minesim.audio.cache import AudioCache
from minesim.audio.manager import AudioManager
from minesim.audio.settings import AudioSettings
from minesim.core.game import Game
from minesim.core.schemas import AudioProtections
from minesim.ui.cozy.events import WeatherChanged
from minesim.ui.cozy.lights import Light, compose_light_layer
from minesim.ui.cozy.settings import CozySettings
from minesim.ui.cozy.timeofday import DAY_LENGTH_TICKS, PHASES, phase_fraction, sample
from minesim.ui.cozy.weather import CLEAR, RAIN, weather_at


class _FakeCache:
    def sfx_duration(self, sound_id: str) -> float:
        return 1.0

    def ambiences(self) -> dict[str, object]:
        return {"surface_wind": object(), "rain": object(), "galleries": object()}


@pytest.fixture(scope="module")
def qapp():
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_time_of_day_is_continuous_and_periodic() -> None:
    for tick in range(0, DAY_LENGTH_TICKS, 137):
        current = sample(tick)
        following = sample(tick + 1)
        assert current.phase in PHASES
        assert 0.0 <= current.ambient <= 1.0
        assert 0.0 <= current.night <= 1.0
        assert all(0.0 <= channel <= 1.5 for channel in current.tint)
        assert abs(current.ambient - following.ambient) < 0.02
        assert abs(current.night - following.night) < 0.02
    first = sample(0)
    repeated = sample(DAY_LENGTH_TICKS)
    assert (first.fraction, first.phase, first.tint, first.ambient, first.night) == (
        repeated.fraction,
        repeated.phase,
        repeated.tint,
        repeated.ambient,
        repeated.night,
    )
    assert sample(123).tint == sample(123 + DAY_LENGTH_TICKS).tint
    assert sample(0).night > sample(DAY_LENGTH_TICKS // 2).night
    assert sample(int(phase_fraction("night") * DAY_LENGTH_TICKS)).night > 0.9


def test_weather_is_deterministic_and_windows_are_sane() -> None:
    first = weather_at(7, 1234)
    assert first == weather_at(7, 1234)
    assert first.kind in (CLEAR, RAIN)
    seen_rain = False
    for tick in range(0, 60000, 250):
        weather = weather_at(11, tick)
        assert weather.kind in (CLEAR, RAIN)
        if weather.is_rain:
            seen_rain = True
            assert weather.active_at(weather.starts)
            assert not weather.active_at(weather.ends)
            assert weather.ends > weather.starts
            assert 0.0 < weather.intensity <= 1.0
    assert seen_rain
    assert weather_at(7, 0).starts == 0


def test_light_layer_quality_and_content() -> None:
    layer = compose_light_layer(
        320,
        240,
        ambient=0.35,
        lights=[Light(160, 120, 90)],
        quality="high",
    )
    assert layer.enabled
    assert (layer.shadow.width(), layer.shadow.height()) == (320, 240)
    assert (layer.glow.width(), layer.glow.height()) == (320, 240)
    assert layer.has_content()

    disabled = compose_light_layer(
        320,
        240,
        ambient=0.35,
        lights=[Light(160, 120, 90)],
        quality="off",
    )
    assert not disabled.enabled
    assert not disabled.has_content()

    lit = compose_light_layer(160, 120, ambient=1.0, lights=[Light(80, 60, 40)])
    assert lit.has_content()


def test_light_layer_stays_under_frame_budget() -> None:
    lights = [Light(100 + index * 90, 80 + index * 45, 120) for index in range(8)]
    started = time.perf_counter()
    for tick in range(5):
        compose_light_layer(1024, 768, ambient=0.3, lights=lights, quality="high", tick=tick)
    elapsed = (time.perf_counter() - started) / 5.0
    assert elapsed < 0.020


def test_overlay_time_weather_and_idle(qapp) -> None:
    from minesim.ui.world_view import WorldView

    game = Game.new()
    view = WorldView(game)
    view.resize(640, 480)
    view.show()
    qapp.processEvents()
    view.set_viewed_layer(0)
    view.cozy.apply_settings(CozySettings(cozy_look=True, time_of_day=True, weather=True))

    seen: list[str] = []
    game.events.subscribe(WeatherChanged, lambda event: seen.append(event.kind))
    view.set_time_override("night")
    view.set_weather_override("rain")
    view.cozy.update(int(game.tick))
    assert view.cozy.time.night > 0.8
    assert view.cozy.weather.kind == RAIN
    assert view.cozy.weather.is_rain
    assert "rain" in seen
    assert view.cozy.lights()
    assert view.cozy.idle_ticks(0) >= 0
    view.cozy._idle_since[0] = int(game.tick) - 5000
    assert view.cozy.is_sleepy(0)
    assert abs(view.cozy.sway_pixels(0)) <= view.tile_px * 0.1

    view.set_viewed_layer(1)
    view.cozy.update(int(game.tick))
    assert view.cozy.weather.kind == CLEAR
    view.grab().toImage()
    view.close()


def test_ambience_beds_render_deterministic_loops() -> None:
    beds = load_ambience_beds()
    assert {"surface_wind", "rain", "galleries", "deep", "abyss"} <= set(beds)
    bed = beds["rain"]
    loop = render_ambience(bed, seed=3)
    assert loop.dtype == np.float32
    assert loop.shape == (ambience_length(bed), 2)
    assert np.isfinite(loop).all()
    assert float(np.max(np.abs(loop))) <= 1.0
    assert np.array_equal(loop, render_ambience(bed, seed=3))
    assert not np.array_equal(loop, render_ambience(bed, seed=4))


def test_manager_ambience_toggle_and_stop() -> None:
    backend = NullBackend()
    manager = AudioManager(
        AudioSettings(master=1.0, ambient_enabled=True),
        backend,
        _FakeCache(),
        AudioProtections(),
    )
    assert manager.set_ambience("rain")
    assert backend.calls[-1].kind == "ambience"
    assert backend.calls[-1].sound_id == "rain"
    manager.set_ambient_enabled(False)
    assert backend.calls[-1].kind == "stop_ambience"
    manager.set_ambient_enabled(True)
    assert backend.calls[-1].kind == "ambience"
    manager.stop_ambience()
    assert backend.calls[-1].kind == "stop_ambience"
    assert manager.ambience is None


def test_bridge_selects_rain_and_layer_beds(qapp) -> None:
    from minesim.ui.audio_bridge import AudioBridge
    from minesim.ui.world_view import WorldView

    game = Game.new()
    view = WorldView(game)
    view.resize(320, 240)
    view.show()
    view.set_follow_selected(False)
    qapp.processEvents()
    manager = AudioManager(AudioSettings(), NullBackend(), AudioCache(), AudioProtections())
    bridge = AudioBridge(game, manager, world_view=view)
    assert bridge.ambience_for_layer(0, "clear") == "surface_wind"
    assert bridge.ambience_for_layer(0, "rain") == "rain"
    assert bridge.ambience_for_layer(1, "rain") == "galleries"
    assert bridge.ambience_for_layer(2, "clear") == "deep"
    bridge.handle_weather(WeatherChanged("rain"))
    assert bridge.weather == "rain"
    assert bridge.ambience == "rain"
    view.set_viewed_layer(1)
    qapp.processEvents()
    assert bridge.ambience == "galleries"
    bridge.close()
    view.close()


def test_cozy_settings_round_trip(tmp_path) -> None:
    from PySide6.QtCore import QSettings

    path = tmp_path / "cozy.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    original = CozySettings(
        cozy_look=False,
        time_of_day=False,
        weather=True,
        lighting="low",
        ambient_sound=False,
    )
    original.save(settings)
    loaded = CozySettings.load(QSettings(str(path), QSettings.Format.IniFormat))
    assert loaded == original
    audio = AudioSettings(ambient_enabled=False)
    audio.save(settings)
    assert AudioSettings.load(settings).ambient_enabled is False
