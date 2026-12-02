"""Journal, discoveries and personal records.

The journal is pure bookkeeping: it listens to engine events, remembers
which ores, products, biomes, layers, skins and world events the player
has seen and keeps the lifetime totals and personal bests shown in the
Journal's Records tab. It never holds hidden content numbers such as an
ore's true mining probability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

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
    WorldEventStarted,
)

__all__ = [
    "CATEGORIES",
    "JournalService",
    "JournalState",
    "RecordValue",
    "Records",
    "income_series",
    "rolling_income",
]

CATEGORIES: tuple[str, ...] = ("ores", "products", "biomes", "layers", "skins", "events")


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _key(category: str, entry_id: str) -> str:
    return f"{category}:{entry_id}"


@dataclass(slots=True)
class RecordValue:
    """A personal best and the tick at which it happened."""

    value: int = 0
    tick: int = 0

    def update(self, value: int, tick: int) -> bool:
        """Store ``value`` when it beats the current best; return True if so."""
        value = int(value)
        if value <= self.value:
            return False
        self.value = value
        self.tick = int(tick)
        return True

    def to_dict(self) -> dict[str, int]:
        return {"value": int(self.value), "tick": int(self.tick)}

    @classmethod
    def from_dict(cls, data: Any) -> RecordValue:
        if not isinstance(data, dict):
            return cls()
        return cls(value=int(data.get("value", 0) or 0), tick=int(data.get("tick", 0) or 0))


def income_series(
    history: Any,
    now_tick: int,
    tick_hz: int,
    minutes: int = 60,
) -> list[int]:
    """Bucket income history into ``minutes`` one-minute buckets.

    ``history`` is an iterable of ``(tick, money)`` pairs. Only entries in
    the last ``minutes`` minutes of game time are included so the result
    is a small sparkline series.
    """
    minutes = max(1, int(minutes))
    tick_hz = max(1, int(tick_hz))
    bucket = tick_hz * 60
    now_tick = int(now_tick)
    start = now_tick - minutes * bucket
    result = [0] * minutes
    for entry in history or ():
        try:
            tick, money = int(entry[0]), int(entry[1])
        except (TypeError, ValueError, IndexError):
            continue
        if tick <= start or tick > now_tick or money == 0:
            continue
        index = (tick - start - 1) // bucket
        if 0 <= index < minutes:
            result[index] += money
    return result


def rolling_income(
    history: Any,
    now_tick: int,
    tick_hz: int,
    minutes: int = 1,
) -> int:
    """Return the income per minute over the last ``minutes`` of game time.

    Unlike :func:`income_series` this is a true rolling window: sales
    older than the window are dropped and the total is averaged over the
    window length, so the value is always money per minute.
    """
    minutes = max(1, int(minutes))
    tick_hz = max(1, int(tick_hz))
    now_tick = int(now_tick)
    window = minutes * tick_hz * 60
    start = now_tick - window
    total = 0
    for entry in history or ():
        try:
            tick, money = int(entry[0]), int(entry[1])
        except (TypeError, ValueError, IndexError):
            continue
        if start < tick <= now_tick:
            total += money
    return int(total / minutes)


@dataclass(slots=True)
class Records:
    """Lifetime totals and personal bests shown in the Records tab."""

    ores_mined: dict[str, int] = field(default_factory=dict)
    money_earned: int = 0
    ticks_played: int = 0
    scripts_run: int = 0
    biggest_sale: RecordValue = field(default_factory=RecordValue)
    best_streak: RecordValue = field(default_factory=RecordValue)
    deepest_layer: RecordValue = field(default_factory=RecordValue)
    most_miners: RecordValue = field(default_factory=RecordValue)
    income: list[list[int]] = field(default_factory=list)

    def add_income(self, tick: int, money: int) -> None:
        """Remember a sale at ``tick`` for the income sparkline."""
        if int(money) <= 0:
            return
        self.income.append([int(tick), int(money)])

    def trim_income(self, now_tick: int, tick_hz: int, minutes: int = 60) -> None:
        """Drop income older than the sparkline window."""
        tick_hz = max(1, int(tick_hz))
        cutoff = int(now_tick) - max(1, int(minutes)) * tick_hz * 60
        self.income = [entry for entry in self.income if int(entry[0]) > cutoff]

    def income_per_minute(self, now_tick: int, tick_hz: int, minutes: int = 60) -> list[int]:
        """Return the income sparkline series for the last hour."""
        return income_series(self.income, now_tick, tick_hz, minutes)

    def rolling_income(self, now_tick: int, tick_hz: int, minutes: int = 1) -> int:
        """Return the rolling income per minute over the last ``minutes``."""
        return rolling_income(self.income, now_tick, tick_hz, minutes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ores_mined": {str(key): int(value) for key, value in self.ores_mined.items()},
            "money_earned": int(self.money_earned),
            "ticks_played": int(self.ticks_played),
            "scripts_run": int(self.scripts_run),
            "biggest_sale": self.biggest_sale.to_dict(),
            "best_streak": self.best_streak.to_dict(),
            "deepest_layer": self.deepest_layer.to_dict(),
            "most_miners": self.most_miners.to_dict(),
            "income": [[int(tick), int(money)] for tick, money in self.income],
        }

    @classmethod
    def from_dict(cls, data: Any) -> Records:
        if not isinstance(data, dict):
            return cls()
        return cls(
            ores_mined={
                str(key): int(value) for key, value in dict(data.get("ores_mined", {})).items()
            },
            money_earned=int(data.get("money_earned", 0) or 0),
            ticks_played=int(data.get("ticks_played", 0) or 0),
            scripts_run=int(data.get("scripts_run", 0) or 0),
            biggest_sale=RecordValue.from_dict(data.get("biggest_sale")),
            best_streak=RecordValue.from_dict(data.get("best_streak")),
            deepest_layer=RecordValue.from_dict(data.get("deepest_layer")),
            most_miners=RecordValue.from_dict(data.get("most_miners")),
            income=[
                [int(entry[0]), int(entry[1])]
                for entry in data.get("income", [])
                if isinstance(entry, (list, tuple)) and len(entry) >= 2
            ],
        )


@dataclass(slots=True)
class JournalState:
    """The player's discoveries and per-entry observations."""

    discovered: dict[str, set[str]] = field(
        default_factory=lambda: {category: set() for category in CATEGORIES}
    )
    viewed: set[str] = field(default_factory=set)
    first_found: dict[str, int] = field(default_factory=dict)
    units: dict[str, int] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)
    successes: dict[str, int] = field(default_factory=dict)
    visits: dict[str, int] = field(default_factory=dict)

    def entries(self, category: str) -> set[str]:
        """Return the discovered ids in ``category``."""
        return set(self.discovered.get(category, set()))

    def is_discovered(self, category: str, entry_id: str) -> bool:
        """Return True when the entry has been found."""
        return str(entry_id) in self.discovered.get(str(category), set())

    def discover(self, category: str, entry_id: str, tick: int = 0) -> bool:
        """Mark an entry discovered; return True when it is new."""
        category = str(category)
        entry_id = str(entry_id)
        bucket = self.discovered.setdefault(category, set())
        if entry_id in bucket:
            return False
        bucket.add(entry_id)
        self.first_found.setdefault(_key(category, entry_id), int(tick))
        return True

    def mark_viewed(self, category: str, entry_id: str) -> bool:
        """Mark an entry as viewed; return True when it was new."""
        key = _key(str(category), str(entry_id))
        if key in self.viewed:
            return False
        self.viewed.add(key)
        return True

    def is_viewed(self, category: str, entry_id: str) -> bool:
        """Return True when the entry's NEW badge has been cleared."""
        return _key(str(category), str(entry_id)) in self.viewed

    def is_new(self, category: str, entry_id: str) -> bool:
        """Return True for a discovered entry that has not been viewed."""
        return self.is_discovered(category, entry_id) and not self.is_viewed(category, entry_id)

    def add_units(self, category: str, entry_id: str, amount: int) -> int:
        """Add to the player's unit total for an entry."""
        key = _key(str(category), str(entry_id))
        self.units[key] = int(self.units.get(key, 0)) + int(amount)
        return self.units[key]

    def units_for(self, category: str, entry_id: str) -> int:
        """Return the player's unit total for an entry."""
        return int(self.units.get(_key(str(category), str(entry_id)), 0))

    def note_attempt(self, ore_id: str, success: bool) -> None:
        """Record a mining attempt for an ore (success or miss)."""
        key = _key("ores", str(ore_id))
        self.attempts[key] = int(self.attempts.get(key, 0)) + 1
        if success:
            self.successes[key] = int(self.successes.get(key, 0)) + 1

    def success_rate(self, ore_id: str) -> float:
        """Return the observed success rate for an ore (0.0 when unknown)."""
        key = _key("ores", str(ore_id))
        attempts = int(self.attempts.get(key, 0))
        if attempts <= 0:
            return 0.0
        return int(self.successes.get(key, 0)) / attempts

    def first_found_tick(self, category: str, entry_id: str) -> int | None:
        """Return the tick an entry was first found, if known."""
        value = self.first_found.get(_key(str(category), str(entry_id)))
        return int(value) if value is not None else None

    def note_visit(self, category: str, entry_id: str) -> int:
        """Count one visit to a biome/layer/event entry."""
        key = _key(str(category), str(entry_id))
        self.visits[key] = int(self.visits.get(key, 0)) + 1
        return self.visits[key]

    def visits_for(self, category: str, entry_id: str) -> int:
        """Return the visit count for an entry."""
        return int(self.visits.get(_key(str(category), str(entry_id)), 0))

    def total_discovered(self) -> int:
        """Return the number of discovered entries across all categories."""
        return sum(len(self.discovered.get(category, set())) for category in CATEGORIES)

    def new_count(self, category: str | None = None) -> int:
        """Return the number of discovered-but-unviewed entries."""
        if category is not None:
            return sum(
                1
                for entry_id in self.discovered.get(str(category), set())
                if self.is_new(str(category), entry_id)
            )
        return sum(self.new_count(item) for item in CATEGORIES)

    def to_dict(self) -> dict[str, Any]:
        return {
            "discovered": {
                str(category): sorted(str(entry_id) for entry_id in ids)
                for category, ids in self.discovered.items()
            },
            "viewed": sorted(self.viewed),
            "first_found": {str(key): int(value) for key, value in self.first_found.items()},
            "units": {str(key): int(value) for key, value in self.units.items()},
            "attempts": {str(key): int(value) for key, value in self.attempts.items()},
            "successes": {str(key): int(value) for key, value in self.successes.items()},
            "visits": {str(key): int(value) for key, value in self.visits.items()},
        }

    @classmethod
    def from_dict(cls, data: Any) -> JournalState:
        if not isinstance(data, dict):
            return cls()
        discovered = {category: set() for category in CATEGORIES}
        raw = data.get("discovered", {})
        if isinstance(raw, dict):
            for category, ids in raw.items():
                discovered[str(category)] = {str(entry_id) for entry_id in ids or ()}
        return cls(
            discovered=discovered,
            viewed={str(item) for item in data.get("viewed", []) or ()},
            first_found={
                str(key): int(value) for key, value in dict(data.get("first_found", {})).items()
            },
            units={str(key): int(value) for key, value in dict(data.get("units", {})).items()},
            attempts={
                str(key): int(value) for key, value in dict(data.get("attempts", {})).items()
            },
            successes={
                str(key): int(value) for key, value in dict(data.get("successes", {})).items()
            },
            visits={str(key): int(value) for key, value in dict(data.get("visits", {})).items()},
        )


class JournalService:
    """Listen to events and maintain :class:`JournalState` and :class:`Records`."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        content = kwargs.pop("content", None)
        state = kwargs.pop("state", None) or kwargs.pop("journal_state", None)
        records = kwargs.pop("records", None)
        events = kwargs.pop("events", None) or kwargs.pop("event_bus", None)
        progression = kwargs.pop("progression", None)
        if progression is None or not hasattr(progression, "state"):
            progression = None
        for arg in args:
            if arg is None:
                continue
            if content is None and hasattr(arg, "ores") and hasattr(arg, "config"):
                content = arg
            elif state is None and isinstance(arg, JournalState):
                state = arg
            elif records is None and isinstance(arg, Records):
                records = arg
            elif events is None and hasattr(arg, "subscribe") and hasattr(arg, "publish"):
                events = arg
            elif progression is None and hasattr(arg, "is_achievement_unlocked"):
                progression = arg
        if kwargs:
            raise TypeError(f"unexpected arguments: {sorted(kwargs)}")
        self._content = content
        self._state = state if isinstance(state, JournalState) else JournalState.from_dict(state)
        self._records = records if isinstance(records, Records) else Records.from_dict(records)
        self._events = events if events is not None else EventBus()
        self._progression = progression
        self._tick = 0
        self._current_streak = 0
        self._miner_ids: set[int] = set()
        self._subscribed_bus: Any = None
        self._subscribe(self._events)

    # -- properties -----------------------------------------------------------

    @property
    def content(self) -> Any:
        """The game content."""
        return self._content

    @content.setter
    def content(self, value: Any) -> None:
        self._content = value

    @property
    def state(self) -> JournalState:
        """The journal discovery state."""
        return self._state

    @state.setter
    def state(self, value: JournalState) -> None:
        self._state = value

    @property
    def journal_state(self) -> JournalState:
        """Alias for :attr:`state`."""
        return self._state

    @property
    def records(self) -> Records:
        """The lifetime records."""
        return self._records

    @records.setter
    def records(self, value: Records) -> None:
        self._records = value

    @property
    def events(self) -> Any:
        """The event bus."""
        return self._events

    @property
    def progression(self) -> Any:
        """The progression service, when attached."""
        return self._progression

    @progression.setter
    def progression(self, value: Any) -> None:
        self._progression = value

    @property
    def tick(self) -> int:
        """The current game tick."""
        return int(self._tick)

    def set_tick(self, tick: int) -> None:
        """Set the current game tick (used after loading a save)."""
        self._tick = int(tick)

    # -- subscriptions --------------------------------------------------------

    def _subscribe(self, bus: Any) -> None:
        if bus is None or bus is self._subscribed_bus:
            return
        self._subscribed_bus = bus
        try:
            bus.subscribe(MineAttempted, self._on_mine_attempted)
            bus.subscribe(OreMined, self._on_ore_mined)
            bus.subscribe(Moved, self._on_moved)
            bus.subscribe(LayerChanged, self._on_layer_changed)
            bus.subscribe(WorldEventStarted, self._on_world_event_started)
            bus.subscribe(RefineFinished, self._on_refine_finished)
            bus.subscribe(AchievementUnlocked, self._on_achievement_unlocked)
            bus.subscribe(Sold, self._on_sold)
            bus.subscribe(ScriptStarted, self._on_script_started)
            bus.subscribe(TickAdvanced, self._on_tick)
            bus.subscribe(MinerSpawned, self._on_miner_spawned)
            bus.subscribe(MinerRemoved, self._on_miner_removed)
        except Exception:
            return

    def _publish(self, event: Any) -> None:
        bus = self._events
        if bus is not None and hasattr(bus, "publish"):
            bus.publish(event)

    # -- discovery ------------------------------------------------------------

    def is_discovered(self, category: str, entry_id: str) -> bool:
        """Return True when the entry is in the journal."""
        return self._state.is_discovered(category, entry_id)

    def is_new(self, category: str, entry_id: str) -> bool:
        """Return True when the entry still shows a NEW badge."""
        return self._state.is_new(category, entry_id)

    def discover(
        self,
        category: str,
        entry_id: str,
        tick: int | None = None,
        amount: int = 0,
    ) -> bool:
        """Discover an entry (adding ``amount`` units) and announce it."""
        tick = self._tick if tick is None else int(tick)
        category = str(category)
        entry_id = str(entry_id)
        is_new = self._state.discover(category, entry_id, tick)
        if amount:
            self._state.add_units(category, entry_id, int(amount))
        if is_new:
            self._publish(CodexDiscovered(category=category, id=entry_id))
            self._sync_counters()
        return is_new

    def mark_viewed(self, category: str, entry_id: str) -> bool:
        """Clear an entry's NEW badge."""
        return self._state.mark_viewed(category, entry_id)

    def mark_category_viewed(self, category: str) -> None:
        """Clear every NEW badge in one journal category."""
        for entry_id in self._state.discovered.get(str(category), set()):
            self._state.mark_viewed(str(category), entry_id)

    def new_count(self, category: str | None = None) -> int:
        """Return the number of discovered-but-unviewed entries."""
        return self._state.new_count(category)

    def _sync_counters(self) -> None:
        progression = self._progression
        state = _get(progression, "state")
        if state is None or not hasattr(state, "counters"):
            return
        for category in CATEGORIES:
            state.counters[f"codex:{category}"] = len(self._state.discovered.get(category, set()))
        state.counters["codex_entries"] = self._state.total_discovered()

    # -- records --------------------------------------------------------------

    def _record(self, name: str, value: int, tick: int | None = None) -> bool:
        tick = self._tick if tick is None else int(tick)
        record: RecordValue = getattr(self._records, name)
        if record.update(int(value), tick):
            self._publish(RecordBroken(name=name, value=int(value)))
            return True
        return False

    # -- event handlers -------------------------------------------------------

    def _on_mine_attempted(self, event: Any) -> None:
        ore_id = _get(event, "ore_id")
        success = bool(_get(event, "success", False))
        reason = _get(event, "reason")
        if reason is None and not success:
            reason = "miss"
        if not (success or reason == "miss"):
            return
        if ore_id:
            self._state.note_attempt(str(ore_id), success)
        if success:
            self._current_streak += 1
            self._record("best_streak", self._current_streak)
        else:
            self._current_streak = 0

    def _on_ore_mined(self, event: Any) -> None:
        ore_id = _get(event, "ore_id")
        amount = int(_get(event, "amount", 1) or 1)
        if not ore_id or amount <= 0:
            return
        ore_id = str(ore_id)
        self._records.ores_mined[ore_id] = int(self._records.ores_mined.get(ore_id, 0)) + amount
        self.discover("ores", ore_id, amount=amount)

    def _biome_id_at(self, x: int, y: int) -> str | None:
        world = _get(self._progression, "engine")
        world = _get(world, "world")
        if world is None:
            return None
        try:
            tile = world.tile_at(x, y, self._tick)
        except Exception:
            return None
        biome_id = _get(tile, "biome_id")
        return str(biome_id) if biome_id else None

    def _on_moved(self, event: Any) -> None:
        x = int(_get(event, "x", 0) or 0)
        y = int(_get(event, "y", 0) or 0)
        biome_id = _get(event, "biome_id") or self._biome_id_at(x, y)
        if biome_id:
            biome_id = str(biome_id)
            self._state.note_visit("biomes", biome_id)
            self.discover("biomes", biome_id)

    def _layer_id(self, index: int) -> str | None:
        layers = _get(self._content, "layers")
        if isinstance(layers, dict):
            layer = layers.get(int(index))
            layer_id = _get(layer, "id")
            if layer_id:
                return str(layer_id)
        return str(int(index))

    def _on_layer_changed(self, event: Any) -> None:
        to_layer = int(_get(event, "to_layer", 0) or 0)
        layer_id = self._layer_id(to_layer)
        if layer_id is not None:
            self._state.note_visit("layers", layer_id)
            self.discover("layers", layer_id)
        self._record("deepest_layer", to_layer)

    def _on_world_event_started(self, event: Any) -> None:
        kind = str(_get(event, "kind", "") or "")
        if not kind:
            return
        self._state.note_visit("events", kind)
        self.discover("events", kind)

    def _on_refine_finished(self, event: Any) -> None:
        outputs = _get(event, "outputs") or {}
        if not isinstance(outputs, dict):
            return
        for item_id, count in outputs.items():
            count = int(count)
            if count > 0:
                self.discover("products", str(item_id), amount=count)

    def _on_achievement_unlocked(self, event: Any) -> None:
        progression = self._progression
        if progression is None:
            return
        skins = getattr(getattr(progression, "state", None), "unlocked_skins", set())
        for skin_id in sorted(skins):
            self.discover("skins", str(skin_id))

    def _on_sold(self, event: Any) -> None:
        money = int(_get(event, "money", 0) or 0)
        if money <= 0:
            return
        self._records.money_earned += money
        self._records.add_income(self._tick, money)
        self._record("biggest_sale", money)

    def _on_script_started(self, event: Any) -> None:
        self._records.scripts_run += 1

    def _on_tick(self, event: Any) -> None:
        tick = _get(event, "tick")
        if tick is not None:
            self._tick = int(tick)
        if self._tick > self._records.ticks_played:
            self._records.ticks_played = self._tick
        self._records.trim_income(self._tick, self._tick_hz())

    def _on_miner_spawned(self, event: Any) -> None:
        miner_id = int(_get(event, "id", 0) or 0)
        self._miner_ids.add(miner_id)
        self._record("most_miners", len(self._miner_ids))

    def _on_miner_removed(self, event: Any) -> None:
        miner_id = int(_get(event, "id", 0) or 0)
        self._miner_ids.discard(miner_id)

    def _tick_hz(self) -> int:
        config = _get(self._content, "config")
        return max(1, int(_get(config, "tick_hz", 10) or 10))

    def sync_miners(self, miners: Any) -> None:
        """Seed the miner count from the fleet (used after loading a save)."""
        if isinstance(miners, dict):
            self._miner_ids = {int(miner_id) for miner_id in miners}
            self._record("most_miners", len(self._miner_ids))

    def sync_from_progression(self) -> None:
        """Discover skins that are already unlocked (for loaded games)."""
        progression = self._progression
        if progression is None:
            return
        skins = getattr(getattr(progression, "state", None), "unlocked_skins", set())
        for skin_id in sorted(skins):
            self._state.discover("skins", str(skin_id), self._tick)
        self._sync_counters()

    # -- dispatch -------------------------------------------------------------

    def handle_event(self, event: Any) -> None:
        """Dispatch ``event`` manually (same logic as subscriptions)."""
        if isinstance(event, MineAttempted):
            self._on_mine_attempted(event)
        elif isinstance(event, OreMined):
            self._on_ore_mined(event)
        elif isinstance(event, Moved):
            self._on_moved(event)
        elif isinstance(event, LayerChanged):
            self._on_layer_changed(event)
        elif isinstance(event, WorldEventStarted):
            self._on_world_event_started(event)
        elif isinstance(event, RefineFinished):
            self._on_refine_finished(event)
        elif isinstance(event, AchievementUnlocked):
            self._on_achievement_unlocked(event)
        elif isinstance(event, Sold):
            self._on_sold(event)
        elif isinstance(event, ScriptStarted):
            self._on_script_started(event)
        elif isinstance(event, TickAdvanced):
            self._on_tick(event)
        elif isinstance(event, MinerSpawned):
            self._on_miner_spawned(event)
        elif isinstance(event, MinerRemoved):
            self._on_miner_removed(event)

    def to_dict(self) -> dict[str, Any]:
        """Return the journal and records as one JSON-ready mapping."""
        return {"journal": self._state.to_dict(), "records": self._records.to_dict()}

    @classmethod
    def from_dict(
        cls,
        data: Any,
        content: Any = None,
        events: Any = None,
        progression: Any = None,
    ) -> JournalService:
        """Rebuild a service from :meth:`to_dict` output."""
        if not isinstance(data, dict):
            data = {}
        return cls(
            content=content,
            state=JournalState.from_dict(data.get("journal")),
            records=Records.from_dict(data.get("records")),
            events=events,
            progression=progression,
        )
