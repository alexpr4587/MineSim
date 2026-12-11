"""Tests for the v0.5 collection achievements and cozy skins (prompt 45)."""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from minesim.core.content import load_content
from minesim.core.events import (
    CodexDiscovered,
    EventBus,
    OreMined,
    TickAdvanced,
    TutorialCompleted,
    WeatherChanged,
)
from minesim.core.game import Game
from minesim.core.progression.service import ProgressionService

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"

TABS = {
    "code",
    "mining",
    "business",
    "trading",
    "industry",
    "fleet",
    "explorer",
    "data",
    "engineering",
    "depths",
    "collection",
}

NEW_ACHIEVEMENTS = {
    "welcome": ("code", None, "tutorial_done", 1),
    "first_entry": ("collection", None, "codex_entries", 1),
    "rock_collector": ("collection", "first_entry", "codex:ores", 7),
    "bar_collector": ("collection", "first_entry", "codex:products", 6),
    "biome_tourist": ("collection", "first_entry", "codex:biomes", 6),
    "four_floors_down": ("collection", "biome_tourist", "codex:layers", 4),
    "event_witness": ("collection", "first_entry", "codex:events", 3),
    "lucky_day": ("collection", "rock_collector", "rare_finds", 25),
    "codex_complete": ("collection", "rock_collector", "codex_entries", 25),
    "cozy_hour": ("collection", None, "ticks_played", 36000),
    "rainy_day": ("collection", "cozy_hour", "rain_seen", 1),
}

NEW_SKINS = {
    "lantern_bot": "first_entry",
    "moss_bot": "rock_collector",
    "night_owl": "biome_tourist",
    "golden_hour": "four_floors_down",
}


@pytest.fixture(scope="module")
def content():
    return load_content()


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_content_validation_passes_and_has_eleven_tabs(content):
    assert len(content.achievements) == 97
    assert {achievement.tab for achievement in content.achievements.values()} == TABS
    for achievement_id, (tab, parent, counter, target) in NEW_ACHIEVEMENTS.items():
        achievement = content.achievements[achievement_id]
        assert achievement.tab == tab
        assert achievement.parent == parent
        assert achievement.criteria.counter == counter
        assert achievement.criteria.target == target


def test_collection_achievement_titles_and_rewards(content):
    titles = {
        "welcome": "Welcome Aboard",
        "first_entry": "First Entry",
        "rock_collector": "Rock Collector",
        "bar_collector": "Bar Collector",
        "biome_tourist": "Biome Tourist",
        "four_floors_down": "Four Floors Down",
        "event_witness": "Event Witness",
        "lucky_day": "Lucky Day",
        "codex_complete": "Codex Complete",
        "cozy_hour": "Cozy Hour",
        "rainy_day": "Rainy Day",
    }
    for achievement_id, title in titles.items():
        assert content.achievements[achievement_id].title == title


def test_every_unlockable_thing_has_exactly_one_unlocking_achievement(content):
    collections = {
        "function": content.functions,
        "ore": content.ores,
        "upgrade": content.upgrades,
        "module": content.modules,
        "skin": content.skins,
        "example": content.examples,
        "recipe": content.recipes,
        "feature": content.features,
    }
    reward_kinds = {
        "unlock_function": "function",
        "unlock_ore": "ore",
        "unlock_upgrade": "upgrade",
        "unlock_module": "module",
        "unlock_skin": "skin",
        "unlock_example": "example",
        "unlock_recipe": "recipe",
        "unlock_feature": "feature",
    }
    rewarders: dict[tuple[str, str], list[str]] = defaultdict(list)
    for achievement in content.achievements.values():
        for reward in achievement.rewards:
            kind = reward_kinds.get(reward.type)
            if kind is None:
                continue
            assert reward.id is not None
            rewarders[(kind, str(reward.id))].append(achievement.id)

    for kind, entries in collections.items():
        for ident, entry in entries.items():
            unlocked_by = entry.unlocked_by
            matching = rewarders.get((kind, ident), [])
            if unlocked_by is None:
                assert not matching, f"{kind} '{ident}' has a reward but no unlocked_by"
                continue
            assert unlocked_by in content.achievements
            assert matching == [unlocked_by], (
                f"{kind} '{ident}' should be unlocked by exactly '{unlocked_by}', got {matching}"
            )


def test_cozy_skins_are_wired_to_collection_achievements(content):
    for skin_id, achievement_id in NEW_SKINS.items():
        skin = content.get_skin(skin_id)
        assert skin.unlocked_by == achievement_id
        assert skin.name
        assert skin.description
        assert set(skin.palette) == set(content.get_skin("rusty_bot").palette)
        assert content.codex_flavor("skins", skin_id)


def test_codex_counters_with_synthetic_events(content):
    bus = EventBus()
    progression = ProgressionService(content=content, events=bus)
    state = progression.state
    order = (
        ("ores", "stone"),
        ("ores", "coal"),
        ("ores", "copper"),
        ("ores", "iron"),
        ("ores", "silver"),
        ("ores", "gold"),
        ("ores", "ruby"),
        ("products", "copper_bar"),
        ("products", "iron_bar"),
        ("products", "steel_bar"),
        ("products", "silver_bar"),
        ("products", "gold_bar"),
        ("products", "cut_ruby"),
        ("biomes", "quarry"),
        ("biomes", "deep_vein"),
        ("biomes", "crystal_caverns"),
        ("biomes", "gallery"),
        ("biomes", "deep_seam"),
        ("biomes", "abyssal_vein"),
        ("layers", "surface"),
        ("layers", "galleries"),
        ("layers", "deep"),
        ("layers", "abyss"),
        ("events", "rich_vein"),
        ("events", "slow_zone"),
        ("events", "market_news"),
    )
    for category, entry_id in order:
        bus.publish(CodexDiscovered(category=category, id=entry_id))

    assert state.get_counter("codex_entries") == len(order)
    assert state.get_counter("codex:ores") == 7
    assert state.get_counter("codex:products") == 6
    assert state.get_counter("codex:biomes") == 6
    assert state.get_counter("codex:layers") == 4
    assert state.get_counter("codex:events") == 3
    for achievement_id in (
        "first_entry",
        "rock_collector",
        "bar_collector",
        "biome_tourist",
        "four_floors_down",
        "event_witness",
        "codex_complete",
    ):
        assert achievement_id in state.completed
    assert state.is_skin_unlocked("lantern_bot")
    assert state.is_skin_unlocked("moss_bot")
    assert state.is_skin_unlocked("night_owl")
    assert state.is_skin_unlocked("golden_hour")


def test_rare_finds_ticks_rain_and_tutorial_counters():
    game = Game.new(seed=2)
    state = game.progression_state
    bus = game.events

    bus.publish(OreMined(ore_id="gold", amount=10))
    bus.publish(OreMined(ore_id="ruby", amount=15))
    assert state.get_counter("rare_finds") == 25

    bus.publish(TickAdvanced(tick=100))
    bus.publish(TickAdvanced(tick=36000))
    assert state.get_counter("ticks_played") == 36000
    assert "cozy_hour" in state.completed

    bus.publish(WeatherChanged(kind="clear", starts=0, ends=10))
    bus.publish(WeatherChanged(kind="rain", starts=10, ends=20))
    bus.publish(WeatherChanged(kind="rain", starts=10, ends=20))
    assert state.get_counter("rain_seen") == 1
    assert "rainy_day" in state.completed
    bus.publish(WeatherChanged(kind="rain", starts=30, ends=40))
    assert state.get_counter("rain_seen") == 2

    bus.publish(TutorialCompleted())
    assert state.get_counter("tutorial_done") == 1
    assert "welcome" in state.completed


def test_lucky_day_needs_the_rock_collector_parent():
    game = Game.new(seed=3)
    state = game.progression_state
    game.events.publish(OreMined(ore_id="gold", amount=25))
    assert state.get_counter("rare_finds") == 25
    assert "lucky_day" not in state.completed
    for ore_id in ("stone", "coal", "copper", "iron", "silver", "gold", "ruby"):
        game.events.publish(CodexDiscovered(category="ores", id=ore_id))
    assert "rock_collector" in state.completed
    assert "lucky_day" in state.completed


def test_wardrobe_shows_new_skins_locked_then_unlocked(qapp):
    from minesim.ui.wardrobe_panel import WardrobePanel

    game = Game.new(seed=4)
    panel = WardrobePanel(game=game)
    for skin_id in NEW_SKINS:
        card = panel.cards[skin_id]
        assert not card.is_unlocked()
        assert card.status_label.text() == f"Unlocked by: {card.requirement_text()}"

    game.events.publish(CodexDiscovered(category="ores", id="stone"))
    panel.refresh()
    assert panel.cards["lantern_bot"].is_unlocked()
    assert panel.cards["lantern_bot"].status_label.text() == "Click to select"
    panel.select("lantern_bot")
    assert game.selected_skin == "lantern_bot"
    panel.close()


def test_v13_save_defaults_new_counters_to_zero():
    game = Game.load(FIXTURES / "save_v13.json")
    state = game.progression_state
    for name in (
        "codex_entries",
        "codex:ores",
        "codex:products",
        "codex:biomes",
        "codex:layers",
        "codex:skins",
        "codex:events",
        "rare_finds",
        "ticks_played",
        "rain_seen",
        "tutorial_done",
    ):
        assert state.get_counter(name) == 0, name


def test_generated_docs_are_up_to_date(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT))
    try:
        from tools import gen_docs
    finally:
        sys.path.pop(0)
    output = tmp_path / "PROGRESSION.md"
    gen_docs.generate_progression_md(output)
    assert output.read_text(encoding="utf-8") == (ROOT / "docs" / "PROGRESSION.md").read_text(
        encoding="utf-8"
    )
