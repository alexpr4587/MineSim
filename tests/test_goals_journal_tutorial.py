"""Tests for goals, the journal, records and the first-run guide (prompt 42)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from minesim.core.content import load_content
from minesim.core.events import (
    AchievementUnlocked,
    CodexDiscovered,
    EventBus,
    LayerChanged,
    MineAttempted,
    MinerRemoved,
    MinerSpawned,
    Moved,
    OreMined,
    RecordBroken,
    RefineFinished,
    ScriptStarted,
    Sold,
    TickAdvanced,
    TutorialCompleted,
    UpgradeBought,
    WorldEventStarted,
)
from minesim.core.game import Game
from minesim.core.goals import select_goals
from minesim.core.journal import CATEGORIES, JournalService, Records
from minesim.core.save import CURRENT_VERSION, SaveGame, migrate
from minesim.core.tutorial import TutorialService

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def content():
    return load_content()


class _FakeProgression:
    def __init__(self, available, progress, counters=None, skins=()):
        self.available = set(available)
        self.progress_by_id = dict(progress)
        self.state = SimpleNamespace(
            counters={} if counters is None else counters,
            unlocked_skins=set(skins),
        )

    def is_available(self, achievement_id):
        return achievement_id in self.available

    def progress(self, achievement_id):
        return self.progress_by_id.get(achievement_id, (0, 1))

    def is_achievement_unlocked(self, achievement_id):
        return not self.is_available(achievement_id)


def _achievement(achievement_id, title, description="", rewards=None):
    return SimpleNamespace(
        id=achievement_id,
        title=title,
        description=description,
        rewards=rewards or [],
    )


def _goals_content():
    return SimpleNamespace(
        achievements={
            "a": _achievement("a", "A"),
            "b": _achievement("b", "B"),
            "c": _achievement("c", "C"),
            "locked": _achievement("locked", "Locked"),
            "done": _achievement("done", "Done"),
        }
    )


def test_goals_are_available_ordered_by_fraction_and_limited():
    progression = _FakeProgression(
        available={"a", "b", "c"},
        progress={"a": (1, 10), "b": (9, 10), "c": (0, 5), "locked": (10, 10)},
    )
    goals = select_goals(progression, _goals_content(), limit=2)
    assert [goal.achievement_id for goal in goals] == ["b", "a"]
    assert goals[0].fraction == 0.9
    assert goals[0].progress == (9, 10)
    assert goals[0].hint
    # Locked and unavailable achievements never appear.
    assert all(goal.achievement_id != "locked" for goal in goals)


def test_goal_hint_mentions_rewards():
    content = SimpleNamespace(
        achievements={
            "a": _achievement(
                "a",
                "A",
                rewards=[SimpleNamespace(type="unlock_function", id="scan", amount=None)],
            )
        }
    )
    progression = _FakeProgression({"a"}, {"a": (0, 1)})
    goal = select_goals(progression, content)[0]
    assert "scan()" in goal.hint


def test_every_codex_entry_has_flavor_and_known_content(content):
    assert content.codex
    for entry in content.codex.values():
        assert str(entry.flavor).strip()
        assert entry.category in CATEGORIES
    assert {entry.category for entry in content.codex.values()} == set(CATEGORIES)
    for category in CATEGORIES:
        entries = [entry for entry in content.codex.values() if entry.category == category]
        assert entries, category


def test_discovery_works_for_every_category(content):
    progression = _FakeProgression(available=set(), progress={}, skins={"rusty_bot"})
    bus = EventBus()
    journal = JournalService(content=content, events=bus, progression=progression)
    discovered: list[CodexDiscovered] = []
    bus.subscribe(CodexDiscovered, discovered.append)

    bus.publish(OreMined(ore_id="stone", amount=2))
    bus.publish(RefineFinished(outputs={"copper_bar": 1}))
    journal._biome_id_at = lambda _x, _y: "quarry"
    bus.publish(Moved(miner_id=0, x=1, y=1))
    bus.publish(LayerChanged(miner_id=0, from_layer=0, to_layer=0))
    bus.publish(WorldEventStarted(kind="rich_vein", id=1))
    bus.publish(AchievementUnlocked(id="first_dig"))

    for category in CATEGORIES:
        assert journal.state.entries(category), category
    assert journal.is_discovered("ores", "stone")
    assert journal.state.units_for("ores", "stone") == 2
    assert journal.state.visits_for("biomes", "quarry") == 1
    assert len(discovered) == 6
    assert progression.state.counters["codex_entries"] == 6
    assert progression.state.counters["codex:ores"] == 1
    # Discovering again does not announce or recount.
    assert not journal.discover("ores", "stone")
    assert len(discovered) == 6


def test_records_update_and_publish_record_broken(content):
    bus = EventBus()
    journal = JournalService(content=content, events=bus)
    broken: list[RecordBroken] = []
    bus.subscribe(RecordBroken, broken.append)

    bus.publish(TickAdvanced(tick=50))
    bus.publish(OreMined(ore_id="stone", amount=3))
    bus.publish(Sold(miner_id=0, money=40))
    bus.publish(ScriptStarted())
    for _ in range(3):
        bus.publish(MineAttempted(miner_id=0, ore_id="stone", success=True))
    bus.publish(LayerChanged(miner_id=0, from_layer=0, to_layer=2))
    bus.publish(MinerSpawned(id=0))
    bus.publish(MinerSpawned(id=1))
    bus.publish(MinerRemoved(id=1))

    records = journal.records
    assert records.ores_mined == {"stone": 3}
    assert records.money_earned == 40
    assert records.ticks_played == 50
    assert records.scripts_run == 1
    assert records.biggest_sale.value == 40
    assert records.best_streak.value == 3
    assert records.deepest_layer.value == 2
    assert records.most_miners.value == 2
    names = {event.name for event in broken}
    assert {"biggest_sale", "best_streak", "deepest_layer", "most_miners"} <= names
    assert len(records.income) == 1


def test_records_round_trip(content):
    records = Records(
        ores_mined={"stone": 4},
        money_earned=12,
        ticks_played=90,
        scripts_run=2,
    )
    records.biggest_sale.update(7, 30)
    records.add_income(20, 5)
    restored = Records.from_dict(records.to_dict())
    assert restored.to_dict() == records.to_dict()


def test_income_series_uses_minute_buckets(content):
    records = Records()
    # tick_hz=10 -> 600 ticks per minute, 60 buckets over one hour.
    records.add_income(10, 5)
    records.add_income(700, 7)
    series = records.income_per_minute(1200, 10, minutes=2)
    assert len(series) == 2
    assert sum(series) == 12


def test_tutorial_advances_on_events_and_actions():
    steps = [
        SimpleNamespace(id="open", text="Open", highlight="", advance_on="editor_opened"),
        SimpleNamespace(id="run", text="Run", highlight="", advance_on="script_started"),
        SimpleNamespace(id="move", text="Move", highlight="", advance_on="miner_moved"),
        SimpleNamespace(id="mine", text="Mine", highlight="", advance_on="achievement:first_dig"),
        SimpleNamespace(id="sell", text="Sell", highlight="", advance_on="sold"),
        SimpleNamespace(id="buy", text="Buy", highlight="", advance_on="upgrade_bought"),
        SimpleNamespace(id="look", text="Look", highlight="", advance_on="achievements_opened"),
    ]
    bus = EventBus()
    progression = _FakeProgression(set(), {})
    tutorial = TutorialService(
        content=SimpleNamespace(tutorial=steps),
        events=bus,
        progression=progression,
    )
    completed: list[TutorialCompleted] = []
    bus.subscribe(TutorialCompleted, completed.append)

    assert not tutorial.active
    assert tutorial.maybe_start(False) is False
    assert tutorial.maybe_start(True) is True
    assert tutorial.current_step.id == "open"

    assert tutorial.notify_action("script_started") is False
    assert tutorial.notify_action("editor_opened") is True
    bus.publish(ScriptStarted())
    bus.publish(Moved(miner_id=0, x=1, y=0))
    bus.publish(AchievementUnlocked(id="first_dig"))
    bus.publish(Sold(miner_id=0, money=3))
    bus.publish(UpgradeBought(miner_id=0, id="speed", level=1))
    assert tutorial.current_step.id == "look"
    tutorial.notify_action("achievements_opened")
    assert tutorial.completed
    assert progression.state.counters["tutorial_done"] == 1
    assert len(completed) == 1


def test_tutorial_can_skip_steps_and_be_dismissed():
    steps = [
        SimpleNamespace(id="a", text="A", highlight="", advance_on="one"),
        SimpleNamespace(id="b", text="B", highlight="", advance_on="two"),
        SimpleNamespace(id="c", text="C", highlight="", advance_on="three"),
    ]
    tutorial = TutorialService(content=SimpleNamespace(tutorial=steps), events=EventBus())
    assert tutorial.maybe_start(True)
    assert tutorial.skip_step()
    assert tutorial.current_step.id == "b"
    assert tutorial.skip_step()
    assert tutorial.current_step.id == "c"
    tutorial.dismiss()
    assert not tutorial.active
    assert tutorial.state.dismissed
    # A dismissed guide never starts again for a loaded/new game.
    assert not tutorial.maybe_start(True)
    tutorial.reset()
    assert tutorial.maybe_start(True)


def test_guide_does_not_start_on_a_loaded_game():
    game = Game.load(FIXTURES / "save_v13.json")
    assert not game.is_new_game
    assert not game.tutorial.active
    assert game.tutorial.current_step is None
    assert not game.tutorial.maybe_start(game.is_new_game)
    fresh = Game.new(seed=7)
    assert fresh.is_new_game
    assert fresh.tutorial.maybe_start(fresh.is_new_game)


def test_v13_fixture_migrates_to_journal_version():
    raw = json.loads((FIXTURES / "save_v13.json").read_text(encoding="utf-8"))
    assert raw["version"] == 13
    migrated = migrate(raw)
    assert migrated["version"] == CURRENT_VERSION == 14
    assert migrated["journal"] == {}
    assert migrated["records"] == {}
    assert migrated["tutorial"] == {}

    savegame = SaveGame.load(FIXTURES / "save_v13.json")
    assert savegame.version == 14
    assert savegame.journal == {}
    assert savegame.records == {}
    assert savegame.tutorial == {}

    game = Game.load(FIXTURES / "save_v13.json")
    assert game.journal.state.total_discovered() == 0
    assert game.records.money_earned == 0
    assert not game.tutorial.active


def test_journal_and_records_round_trip_in_save(tmp_path):
    game = Game.new(seed=3)
    game.journal.discover("ores", "stone", amount=2)
    game.journal.records.money_earned = 11
    game.journal.records.biggest_sale.update(11, 4)
    game.tutorial.maybe_start(True)
    game.tutorial.skip_step()
    path = game.save(tmp_path / "journal.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == CURRENT_VERSION == 14
    assert "journal" in raw and "records" in raw and "tutorial" in raw

    loaded = Game.load(path)
    assert loaded.journal.is_discovered("ores", "stone")
    assert loaded.journal.state.units_for("ores", "stone") == 2
    assert loaded.records.money_earned == 11
    assert loaded.records.biggest_sale.value == 11
    assert loaded.tutorial.state.step_index == 1
    assert not loaded.is_new_game


def test_journal_never_contains_hidden_mine_probability(content):
    game = Game.new(seed=5)
    game.journal.discover("ores", "ruby", amount=1)
    state = game.journal.state.to_dict()
    assert "mine_probability" not in json.dumps(state)
    assert "probability" not in json.dumps(state).lower()
    # Build the panel and verify its labels do not reveal the hidden value.
    from PySide6.QtWidgets import QApplication, QLabel

    app = QApplication.instance() or QApplication([])
    from minesim.ui.journal_panel import JournalPanel

    panel = JournalPanel(game=game)
    try:
        texts = [label.text() for label in panel.findChildren(QLabel)]
        joined = " ".join(texts).lower()
        assert "mine_probability" not in joined
        assert "probability" not in joined
        hidden = float(content.get_ore("ruby").mine_probability)
        assert str(hidden) not in joined
    finally:
        panel.close()
        app.processEvents()
