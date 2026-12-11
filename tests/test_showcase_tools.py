"""Showcase tools: seeds, replays, showcase mode and clip capture."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from minesim.core.game import Game  # noqa: E402
from minesim.core.replay import (  # noqa: E402
    Replay,
    ReplayAssignment,
    ReplayError,
    read_replay,
)
from minesim.scripting.replay import ReplayPlayer  # noqa: E402
from minesim.ui.main_window import MainWindow, default_pictures_dir  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "for _ in range(3):\n    move(East)\n    wait(1)\n"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _load_capture_tool():
    path = ROOT / "tools" / "capture_clip.py"
    spec = importlib.util.spec_from_file_location("minesim_capture_clip", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _replay(tmp_path: Path) -> Path:
    game = Game.new(seed=4242)
    replay = Replay.from_game(
        game,
        ticks=60,
        scripts={"main.py": SCRIPT},
        assignments=[ReplayAssignment(miner_id=0, script="main.py")],
    )
    return replay.write(tmp_path / "demo.msreplay")


def test_replay_export_import_round_trip(tmp_path, qapp) -> None:
    path = _replay(tmp_path)
    replay = read_replay(path)
    assert replay.format == "minesim-replay"
    assert replay.seed == 4242
    assert replay.ticks == 60
    assert replay.scripts["main.py"] == SCRIPT
    assert replay.assignments[0].miner_id == 0
    assert replay.savegame().seed == 4242
    with pytest.raises(ReplayError):
        Replay.from_dict({"format": "something-else", "format_version": 1})


def test_two_replay_runs_are_identical(tmp_path, qapp) -> None:
    path = _replay(tmp_path)
    first = ReplayPlayer(path)
    first.run()
    first_state = first.state_dict()
    first.close()

    second = ReplayPlayer(path)
    second.run()
    second_state = second.state_dict()
    second.close()

    assert first_state == second_state
    assert first_state["fleet"][0]["x"] == second_state["fleet"][0]["x"]


def test_showcase_hides_ui_and_f12_writes_png(tmp_path, qapp) -> None:
    window = MainWindow(Game.new(seed=99))
    window.show()
    qapp.processEvents()
    window.screenshot_dir = tmp_path
    assert window.hud.isVisible()
    assert window.toggle_showcase(True) is True
    qapp.processEvents()
    assert not window.hud.isVisible()
    assert not window.editor_panel.isVisible()
    assert not window.menuBar().isVisible()
    assert not window.tutorial_overlay.isVisible()
    path = window.save_screenshot()
    assert path is not None and path.is_file()
    image = QImage(str(path))
    assert image.width() > 0 and image.height() > 0
    window.toggle_showcase(False)
    qapp.processEvents()
    assert window.hud.isVisible()
    window.close()


def test_default_pictures_dir_is_under_home() -> None:
    path = default_pictures_dir()
    assert path.name == "MineSim"
    assert Path.home() in path.parents


def test_offline_audio_mix_length() -> None:
    import numpy as np

    capture = _load_capture_tool()
    mix_offline_audio = capture.mix_offline_audio
    write_wav = capture.write_wav

    samples = mix_offline_audio([], duration=1.5)
    assert samples.shape == (int(1.5 * 44100), 2)
    assert np.max(np.abs(samples)) == 0.0
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        target = write_wav(Path(tmp) / "a.wav", samples)
        assert target.is_file() and target.stat().st_size > 44


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
def test_capture_clip_with_ffmpeg(tmp_path, qapp) -> None:
    capture_clip = _load_capture_tool().capture_clip

    path = _replay(tmp_path)
    out = capture_clip(
        path,
        tmp_path / "clip.mp4",
        seconds=1.0,
        size=(64, 64),
        fps=10,
        speed=1,
        audio=True,
    )
    assert out.is_file() and out.stat().st_size > 0
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    assert 0.5 <= duration <= 1.5
