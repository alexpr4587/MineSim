"""Release checks for v0.5.0 packaging and documentation."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from minesim.core.direction import Direction
from minesim.core.game import Game
from minesim.core.save import CURRENT_VERSION, migrate

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_project_version_is_0_5_0() -> None:
    assert 'version = "0.5.0"' in _read("pyproject.toml")
    assert '__version__ = "0.5.0"' in _read("src/minesim/__init__.py")


def test_changelog_has_0_5_0_entry() -> None:
    changelog = _read("CHANGELOG.md")
    assert "## [0.5.0]" in changelog
    for phrase in (
        "procedural sound effects and music",
        "options panel",
        "game-feel effects",
        "cozy lighting",
        "time of day",
        "weather",
        "ambient sound",
        "goals widget",
        "first-run guide",
        "journal",
        "records",
        "running line",
        "run summaries",
        "seeds",
        "replays",
        "showcase mode",
        "clip capture",
        "11 new collection achievements",
        "97 achievements in 11 tabs",
        "four new cozy skins",
        "save format version 14",
        "v0.4.0",
    ):
        assert phrase in changelog.lower()


def test_changelog_has_0_4_0_entry() -> None:
    changelog = _read("CHANGELOG.md")
    assert "## [0.4.0]" in changelog
    for phrase in (
        "underground layers",
        "shaft",
        "station",
        "energy",
        "rescue",
        "heat",
        "shared ventilation",
        "shared dock",
        "minerlib",
        "eight new example scripts",
        "17 new achievements",
        "86",
        "10 tabs",
        "energy-aware helpers",
        "save format version 13",
        "v0.3.0",
        "v0.3.1",
    ):
        assert phrase in changelog.lower()


def test_changelog_has_0_3_1_entry() -> None:
    changelog = _read("CHANGELOG.md")
    assert "## [0.3.1]" in changelog
    for phrase in (
        "closable editor tabs",
        "ctrl+w",
        "ctrl+shift+t",
        "open…",
        "trash",
        "to miners",
        "high-contrast",
    ):
        assert phrase in changelog.lower()


def test_changelog_has_0_3_0_entry() -> None:
    changelog = _read("CHANGELOG.md")
    assert "## [0.3.0]" in changelog
    for phrase in (
        "fleet of miners",
        "per-miner scripts",
        "shared",
        "warehouse",
        "market",
        "price history",
        "refinery",
        "six recipes",
        "contracts",
        "world events",
        "route",
        "trading",
        "oop helpers",
        "eight new example scripts",
        "28 new achievements",
        "eight tabs",
        "save format version 8",
    ):
        assert phrase in changelog.lower()


def test_readme_documents_features_screenshots_and_links() -> None:
    readme = _read("README.md")
    assert readme.startswith("# MineSim")
    assert "MineSim is an open-source" in readme
    for image in (
        "docs/press/hero.png",
        "docs/press/cozy-dusk.png",
        "docs/press/rain.png",
        "docs/press/journal.png",
        "docs/press/goals.png",
        "docs/screenshot-layers.png",
        "docs/screenshot-climate.png",
        "docs/screenshot-miners.png",
        "docs/screenshot.png",
        "docs/screenshot-market.png",
    ):
        assert image in readme
        assert (ROOT / image).is_file()
    for target in (
        "docs/API.md",
        "docs/GUIDE.md",
        "docs/PROGRESSION.md",
        "docs/BALANCE.md",
        "docs/SHOWCASE.md",
        "docs/press/press-kit.md",
    ):
        assert target in readme
        assert (ROOT / target).is_file()
    for key in ("`O`", "`J`", "`F9`", "`F12`", "`Ctrl+Shift+M`", "`PageUp`", "`PageDown`"):
        assert key in readme
    for feature in (
        "97 achievements",
        "eleven tabs",
        "four underground layers",
        "energy and rescue",
        "shared ventilation",
        "shared dock",
        "fleet of miners",
        "warehouse",
        "price history",
        "six recipes",
        "contracts",
        "world events",
        "procedural sound effects and music",
        "cozy lighting",
        "time of day",
        "journal",
        "first-run guide",
        "showcase mode",
        "replays",
        "47 player API functions",
        "24 example scripts",
        "save format v14",
    ):
        assert feature.lower() in readme.lower()
    assert "## Features" in readme
    assert "## Controls" in readme


def test_features_page_matches_the_release() -> None:
    features = _read("docs/FEATURES.md")
    for phrase in (
        "97 achievements in eleven tabs",
        "47 player API functions",
        "24 example scripts",
        "save format v14",
        "procedural sound effects and music",
        "cozy lighting",
        "journal",
        "showcase mode",
        "four new cozy ones",
    ):
        assert phrase.lower() in features.lower()


def test_spec_bundles_examples_assets_and_qtmultimedia() -> None:
    spec = _read("minesim.spec")
    assert '"src/minesim/content"' in spec
    assert '"src/minesim/examples"' in spec
    assert '"assets"' in spec
    assert '"numpy"' in spec
    assert '"PySide6.QtMultimedia"' in spec
    assert '"PySide6.QtMultimediaWidgets"' in spec


def test_frozen_build_supports_multi_miner_scripts_and_audio() -> None:
    main = _read("src/minesim/__main__.py")
    assert "multiprocessing.freeze_support()" in main
    assert main.index("multiprocessing.freeze_support()") < main.index("ArgumentParser")
    host = _read("src/minesim/scripting/host.py")
    assert 'multiprocessing.get_context("spawn")' in host
    workflow = _read(".github/workflows/release.yml")
    assert "--selftest " in workflow or "--selftest\n" in workflow
    assert "--selftest-ui" in workflow
    assert "--selftest-audio" in workflow
    assert "layer()" in main
    assert "engine.spawn_miner()" in main
    assert "QMediaDevices" in main


def test_v0_2_0_save_fixture_migrates() -> None:
    path = FIXTURES / "save_v0.2.0.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == 3

    migrated = migrate(raw)
    assert CURRENT_VERSION == 14
    assert migrated["version"] == CURRENT_VERSION
    assert migrated["player_stats"]["money"] == 43
    assert migrated["fleet"] == [
        {
            "id": 0,
            "x": 0,
            "y": 0,
            "layer": 0,
            "facing": "west",
            "inventory": {},
            "script": "",
            "energy": 300,
            "temperature": 0.0,
            "cooldown_remaining": 0,
        }
    ]
    assert migrated["warehouse"] == {}
    assert migrated["market"] == {}

    game = Game.load(path)
    assert game.tick == 21
    assert game.player_stats.money == 43
    assert len(game.miners) == 1
    assert (game.miner.x, game.miner.y) == (0, 0)
    assert game.miner.facing is Direction.WEST
    assert game.progression_state.is_completed("first_dig")
    assert game.progression_state.is_completed("first_sale")
    assert game.engine.warehouse.total() == 0
    assert game.engine.market.step == 0


def test_v0_3_0_save_fixture_migrates() -> None:
    path = FIXTURES / "save_v0.3.0.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == 8

    migrated = migrate(raw)
    assert migrated["version"] == CURRENT_VERSION
    assert migrated["player_stats"]["upgrades"] == {"miner_bay": 1}
    assert migrated["progression"]["completed"] == {"first_miner": 40}
    assert migrated["progression"]["counters"]["miners_spawned"] == 1
    assert "12_two_miners" in migrated["progression"]["unlocked_examples"]
    assert "spawn_miner" in migrated["progression"]["unlocked_functions"]
    assert migrated["fleet"] == [
        {
            "id": 0,
            "x": 1,
            "y": 2,
            "layer": 0,
            "facing": "east",
            "inventory": {"stone": 2},
            "script": "main.py",
            "energy": 300,
            "temperature": 0.0,
            "cooldown_remaining": 0,
        }
    ]

    game = Game.load(path)
    assert game.tick == 42
    assert game.player_stats.money == 43
    assert game.player_stats.upgrades == {"miner_bay": 1}
    assert len(game.miners) == 1
    assert (game.miner.x, game.miner.y, game.miner.layer) == (1, 2, 0)
    assert game.miner.facing is Direction.EAST
    assert game.miner.energy == 300
    assert game.miner.temperature == 0.0
    assert game.progression_state.is_completed("first_miner")
    assert game.progression_state.get_counter("miners_spawned") == 1
    assert game.engine.warehouse.count("stone") == 3
    assert game.engine.shared_memory == {"goal": 5}


def test_v0_3_1_save_fixture_migrates() -> None:
    path = FIXTURES / "save_v0.3.1.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == 9

    migrated = migrate(raw)
    assert migrated["version"] == CURRENT_VERSION
    assert [entry["layer"] for entry in migrated["fleet"]] == [0, 0]
    assert [entry["energy"] for entry in migrated["fleet"]] == [300, 300]
    assert [entry["temperature"] for entry in migrated["fleet"]] == [0.0, 0.0]

    game = Game.load(path)
    assert game.tick == 55
    assert game.player_stats.money == 120
    assert len(game.miners) == 2
    assert (game.miners[0].x, game.miners[0].y, game.miners[0].layer) == (2, 1, 0)
    assert (game.miners[1].x, game.miners[1].y, game.miners[1].layer) == (-1, 2, 0)
    assert all(miner.energy == 300 for miner in game.miners.values())
    assert all(miner.temperature == 0.0 for miner in game.miners.values())
    assert game.progression_state.is_completed("first_miner")
    assert game.engine.warehouse.count("stone") == 1
    assert game.engine.shared_memory == {"goal": 10}


def test_v0_4_0_save_fixture_migrates() -> None:
    path = FIXTURES / "save_v0.4.0.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == 13
    assert "journal" not in raw
    assert "records" not in raw
    assert "tutorial" not in raw

    migrated = migrate(raw)
    assert migrated["version"] == CURRENT_VERSION == 14
    assert migrated["journal"] == {}
    assert migrated["records"] == {}
    assert migrated["tutorial"] == {}
    assert migrated["seed"] == 4242
    assert migrated["player_stats"]["money"] == 210
    assert migrated["shared_memory"] == {"goal": 12}

    game = Game.load(path)
    assert game.tick == 480
    assert game.player_stats.money == 210
    assert len(game.miners) == 2
    assert (game.miners[0].x, game.miners[0].y, game.miners[0].layer) == (3, 2, 1)
    assert (game.miners[1].x, game.miners[1].y, game.miners[1].layer) == (-2, 1, 0)
    assert game.miners[0].energy == 240
    assert game.miners[1].energy == 300
    assert game.miner.inventory == {"stone": 1, "coal": 2}
    assert game.engine.warehouse.count("stone") == 7
    assert game.engine.warehouse.count("coal") == 2
    assert game.progression_state.is_completed("first_dig")
    assert game.progression_state.is_completed("first_miner")
    assert game.journal.state.total_discovered() == 0
    assert game.journal.records.money_earned == 0
    assert game.tutorial.state.started is False
    assert game.tutorial.active is False


def test_selftest_ui_renders_chunk_and_sprite(qapp, capsys) -> None:
    pytest.importorskip("PySide6")
    from minesim.__main__ import _run_selftest_ui

    assert _run_selftest_ui() == 0
    output = capsys.readouterr().out
    assert "selftest-ui OK" in output
    assert "lit chunk" in output
    assert "skin sprite" in output
