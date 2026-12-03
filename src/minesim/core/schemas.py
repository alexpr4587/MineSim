"""Pydantic schemas for game content data."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ContentError(Exception):
    """Raised when content data is invalid.

    The message always names the content file and the JSON path of
    the offending field, e.g. ``ores.json: $.0.hardness: ...``.
    """


class _ContentModel(BaseModel):
    """Base model for content entries (extra keys are ignored for
    forward compatibility with later prompts that add new keys)."""

    model_config = ConfigDict(extra="ignore", frozen=True)


class Config(_ContentModel):
    """Game configuration (config.json)."""

    seed_default: int
    chunk_size: int = Field(gt=0)
    region_size_chunks: int = Field(gt=0)
    base_half_size: int = Field(ge=0)
    station_half_size: int = Field(default=1, ge=0)
    shaft_ticks: int = Field(default=20, ge=0)
    tick_hz: int = Field(gt=0)
    move_ticks: int = Field(default=4, ge=1)
    mine_tick_base: int = Field(default=3, ge=0)
    sell_ticks: int = Field(default=2, ge=0)
    dock_rate: int = Field(default=4, ge=1)
    scan_ticks_per_radius: int = Field(default=1, ge=0)
    start_capacity: int = Field(default=10, ge=0)
    start_tool_power: int = Field(default=1, ge=1)
    start_tool_tier: int = Field(default=0, ge=0)
    start_scan_radius: int = Field(default=0, ge=0)
    miner_costs: list[int] = Field(default_factory=lambda: [300, 800, 2000, 5000])
    spawn_ticks: int = Field(default=5, ge=0)
    max_script_processes: int = Field(default=8, ge=1)
    shared_max_keys: int = Field(default=64, ge=1)
    shared_key_max_chars: int = Field(default=40, ge=1)
    shared_value_max_bytes: int = Field(default=4096, ge=1)
    free_calls_before_forced_tick: int = Field(default=200, ge=0)
    script_idle_timeout_s: float = Field(default=5, ge=0)
    console_max_lines: int = Field(default=500, ge=0)
    art_px_per_tile: int = Field(default=4, ge=1, le=32)
    sun_dir: list[float] = Field(default_factory=lambda: [-0.6, -0.7, 0.45])
    light_bands: int = Field(default=4, ge=1)
    ambient: float = Field(default=0.35, ge=0.0, le=1.0)
    height_scale: float = Field(default=2.0, ge=0.0)
    pit_depth: float = Field(default=0.8, ge=0.0)
    ore_bump_per_hardness: float = Field(default=0.12, ge=0.0)
    terrain_noise_scale: float = Field(default=12.0, gt=0.0)
    market_interval_ticks: int = Field(default=100, ge=1)
    market_history_len: int = Field(default=240, ge=1)
    warehouse_start_capacity: int = Field(default=100, ge=0)
    impact_per_unit: float = Field(default=0.01, ge=0.0)
    impact_recovery: float = Field(default=0.15, ge=0.0, le=1.0)
    impact_cap: float = Field(default=0.5, ge=0.0, le=1.0)
    furnace_start_slots: int = Field(default=1, ge=1)
    refine_ticks: int = Field(default=2, ge=0)
    deliver_ticks: int = Field(default=2, ge=0)
    contract_interval_ticks: int = Field(default=3000, ge=1)
    contract_start_slots: int = Field(default=3, ge=1)
    contract_deadline_min: int = Field(default=4000, ge=1)
    contract_deadline_max: int = Field(default=12000, ge=1)
    contract_premium_min: float = Field(default=1.3, ge=1.0)
    contract_premium_max: float = Field(default=2.0, ge=1.0)
    contract_value_min: int = Field(default=500, ge=1)
    contract_value_max: int = Field(default=4000, ge=1)
    world_event_interval_ticks: int = Field(default=2500, ge=1)
    world_event_chance: float = Field(default=0.6, ge=0.0, le=1.0)
    battery_start: int = Field(default=300, ge=0)
    energy_move: int = Field(default=1, ge=0)
    energy_mine_base: int = Field(default=1, ge=0)
    energy_scan_per_radius: int = Field(default=1, ge=0)
    energy_shaft: int = Field(default=15, ge=0)
    charge_rate: int = Field(default=10, ge=1)
    rescue_ticks: int = Field(default=600, ge=0)
    rescue_energy_fraction: float = Field(default=0.25, ge=0.0, le=1.0)
    rescue_loses_inventory: bool = True
    heat_gain_per_level: float = Field(default=0.12, ge=0.0)
    cool_rate: float = Field(default=2.0, gt=0.0)
    overheat_at: int = Field(default=100, gt=0)
    cooldown_ticks: int = Field(default=300, ge=0)
    cooldown_temperature: int = Field(default=50, ge=0)
    airflow_start: int = Field(default=4, ge=0)
    overload_penalty: float = Field(default=0.5, ge=0.0)
    hot_layer_min_heat: int = Field(default=1, ge=0)
    audio_hearing_radius: int = Field(default=14, ge=0)
    combo_window_ticks: int = Field(default=30, ge=0)
    day_length_ticks: int = Field(default=24000, gt=0)
    weather_cycle_ticks: int = Field(default=12000, gt=0)
    weather_chance: float = Field(default=0.55, ge=0.0, le=1.0)
    weather_min_duration_ticks: int = Field(default=1800, ge=0)
    weather_max_duration_ticks: int = Field(default=4200, ge=0)

    @field_validator("contract_deadline_max")
    @classmethod
    def _check_deadline_bounds(cls, value: int, info: object) -> int:
        data = getattr(info, "data", {})
        minimum = data.get("contract_deadline_min")
        if minimum is not None and value < int(minimum):
            raise ValueError("contract_deadline_max must be >= contract_deadline_min")
        return value

    @field_validator("contract_premium_max")
    @classmethod
    def _check_premium_bounds(cls, value: float, info: object) -> float:
        data = getattr(info, "data", {})
        minimum = data.get("contract_premium_min")
        if minimum is not None and value < float(minimum):
            raise ValueError("contract_premium_max must be >= contract_premium_min")
        return value

    @field_validator("contract_value_max")
    @classmethod
    def _check_value_bounds(cls, value: int, info: object) -> int:
        data = getattr(info, "data", {})
        minimum = data.get("contract_value_min")
        if minimum is not None and value < int(minimum):
            raise ValueError("contract_value_max must be >= contract_value_min")
        return value

    @field_validator("sun_dir")
    @classmethod
    def _check_sun_dir(cls, value: list[float]) -> list[float]:
        if len(value) != 3:
            raise ValueError("sun_dir must have exactly three components")
        if all(component == 0 for component in value):
            raise ValueError("sun_dir must not be the zero vector")
        return [float(component) for component in value]


class Ore(_ContentModel):
    """A minable ore (ores.json)."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    tier: int = Field(ge=0)
    hardness: int = Field(ge=1)
    base_value: int = Field(ge=0)
    mine_probability: float = Field(ge=0.0, le=1.0)
    regen_ticks: int = Field(ge=0)
    color: str = Field(min_length=1)
    unlocked_by: str | None = None


class Product(_ContentModel):
    """A refined product (products.json)."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    base_value: int = Field(ge=0)
    color: str = Field(min_length=1)
    unlocked_by: str | None = None


class Recipe(_ContentModel):
    """A refinery recipe (recipes.json)."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    inputs: dict[str, int]
    outputs: dict[str, int]
    ticks: int = Field(gt=0)
    unlocked_by: str | None = None

    @field_validator("inputs", "outputs")
    @classmethod
    def _check_items(cls, value: dict[str, int]) -> dict[str, int]:
        if not value:
            raise ValueError("recipe item maps must not be empty")
        for item_id, count in value.items():
            if not item_id:
                raise ValueError("recipe item ids must not be empty")
            if count <= 0:
                raise ValueError("recipe item counts must be > 0")
        return value


class MarketEntry(_ContentModel):
    """Per-item market parameters (market.json)."""

    item: str = Field(min_length=1)
    volatility: float = Field(ge=0.0)
    reversion: float = Field(ge=0.0, le=1.0)
    min_index: float = Field(gt=0.0)
    max_index: float = Field(gt=0.0)

    @field_validator("max_index")
    @classmethod
    def _check_bounds(cls, value: float, info: object) -> float:
        data = getattr(info, "data", {})
        minimum = data.get("min_index")
        if minimum is not None and value < float(minimum):
            raise ValueError("max_index must be >= min_index")
        return value


class WorldEventDefinition(_ContentModel):
    """One kind of random world event (events.json)."""

    kind: Literal["rich_vein", "slow_zone", "market_news"]
    radius: int = Field(default=0, ge=0)
    duration: int = Field(gt=0)
    yield_multiplier: int = Field(default=1, ge=1)
    move_cost_multiplier: int = Field(default=1, ge=1)
    min_distance: int = Field(default=0, ge=0)
    max_distance: int = Field(default=0, ge=0)
    factor_choices: list[float] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_kind_fields(self) -> WorldEventDefinition:
        if self.kind in ("rich_vein", "slow_zone"):
            if self.radius < 1:
                raise ValueError(f"{self.kind} requires radius >= 1")
            if self.max_distance < self.min_distance:
                raise ValueError("max_distance must be >= min_distance")
        if self.kind == "rich_vein" and self.yield_multiplier < 2:
            raise ValueError("rich_vein requires yield_multiplier >= 2")
        if self.kind == "slow_zone" and self.move_cost_multiplier < 2:
            raise ValueError("slow_zone requires move_cost_multiplier >= 2")
        if self.kind == "market_news":
            if not self.factor_choices:
                raise ValueError("market_news requires factor_choices")
            if any(factor <= 0 for factor in self.factor_choices):
                raise ValueError("factor_choices values must be > 0")
            if not any(factor < 1 for factor in self.factor_choices):
                raise ValueError("factor_choices needs at least one glut factor < 1")
            if not any(factor > 1 for factor in self.factor_choices):
                raise ValueError("factor_choices needs at least one shortage factor > 1")
        return self


class Layer(_ContentModel):
    """An underground layer (layers.json)."""

    index: int = Field(ge=0)
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    energy_multiplier: float = Field(default=1.0, gt=0.0)
    heat: int = Field(default=0, ge=0)
    floor_tint: str = Field(default="#4a4a42", min_length=1)
    light_ambient: float = Field(default=1.0, ge=0.0, le=1.0)
    music: str = ""
    ambience: str = ""


class Biome(_ContentModel):
    """A mine/biome (biomes.json)."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    layer: int = Field(default=0, ge=0)
    min_distance: int = Field(ge=0)
    weight: float = Field(gt=0)
    floor_color: str = Field(min_length=1)
    relief: float = Field(default=1.0, ge=0.0)
    shadow_color: str = ""
    ore_weights: dict[str, float]

    @field_validator("ore_weights")
    @classmethod
    def _check_ore_weights(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("ore_weights must not be empty")
        for ore_id, weight in value.items():
            if not ore_id:
                raise ValueError("ore_weights keys must not be empty")
            if weight < 0:
                raise ValueError("ore_weights values must be >= 0")
        if not any(weight > 0 for weight in value.values()):
            raise ValueError("ore_weights must have a positive weight")
        return value


class Upgrade(_ContentModel):
    """An upgrade (upgrades.json).

    ``stat`` names the miner stat(s) changed and ``per_level`` the
    change per level. A single-stat upgrade uses a string and an int
    (``{"stat": "capacity", "per_level": 10}``); an upgrade changing
    several stats (``pickaxe``) uses lists/dicts. Both forms are
    applied by the engine when a level is bought.
    """

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    stat: str | list[str] = Field(min_length=1)
    per_level: int | dict[str, int] | list[int]
    max_level: int = Field(ge=1)
    costs: list[int] = Field(min_length=1)
    unlocked_by: str | None = None

    @field_validator("costs")
    @classmethod
    def _check_costs(cls, value: list[int]) -> list[int]:
        if any(cost < 0 for cost in value):
            raise ValueError("costs must be >= 0")
        return value

    def cost_for_level(self, level: int) -> int:
        """Return the cost to buy ``level`` (0-based) or raise IndexError."""
        if level < 0 or level >= len(self.costs):
            raise IndexError(f"no cost for level {level} of upgrade '{self.id}'")
        return self.costs[level]

    def stat_changes(self) -> dict[str, int]:
        """Return the per-level stat change as a ``{stat: delta}`` dict."""
        if isinstance(self.stat, str):
            if "+" in self.stat or "," in self.stat:
                stats = [part.strip() for part in self.stat.replace(",", "+").split("+")]
                stats = [stat for stat in stats if stat]
            else:
                stats = [self.stat]
        else:
            stats = list(self.stat)
        if isinstance(self.per_level, dict):
            changes = {stat: int(self.per_level[stat]) for stat in stats if stat in self.per_level}
            if self.id == "pickaxe" and "tool_tier" not in changes:
                changes["tool_tier"] = changes.get("tool_power", 1)
            return changes
        if isinstance(self.per_level, list):
            return {stat: int(delta) for stat, delta in zip(stats, self.per_level, strict=True)}
        changes = {stat: int(self.per_level) for stat in stats}
        if self.id == "pickaxe" and "tool_tier" not in changes:
            changes["tool_tier"] = changes.get("tool_power", int(self.per_level))
        return changes


class FunctionSpec(_ContentModel):
    """A player API function (functions.json)."""

    name: str = Field(min_length=1)
    signature: str = ""
    doc: str = ""
    category: str = ""
    unlocked_by: str | None = None
    cost: str = ""
    example: str = ""


class ModuleSpec(_ContentModel):
    """An importable Python module (modules.json)."""

    name: str = Field(min_length=1)
    unlocked_by: str | None = None


class Feature(_ContentModel):
    """A gated game feature (features.json)."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    unlocked_by: str | None = None


class CodexEntry(_ContentModel):
    """A cozy journal flavor line for one discovered entry (codex.json)."""

    category: Literal["ores", "products", "biomes", "layers", "skins", "events"]
    id: str = Field(min_length=1)
    flavor: str = Field(min_length=1)


class TutorialStep(_ContentModel):
    """One first-run guide step (tutorial.json)."""

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    highlight: str = ""
    advance_on: str = Field(min_length=1)


class CounterCriteria(_ContentModel):
    """A counter-based achievement criterion."""

    type: Literal["counter"] = "counter"
    counter: str = Field(min_length=1)
    target: int = Field(ge=1)


class ScriptDefinesFunctionCriteria(_ContentModel):
    """Criterion satisfied when a player script defines a function.

    Kept as an alias of the ``script_feature`` criterion with feature
    ``defines_function`` for existing content and saves.
    """

    type: Literal["script_defines_function"] = "script_defines_function"


class ScriptFeatureCriteria(_ContentModel):
    """Criterion satisfied when a started script has a feature."""

    type: Literal["script_feature"] = "script_feature"
    feature: str = Field(min_length=1)


Criteria = CounterCriteria | ScriptDefinesFunctionCriteria | ScriptFeatureCriteria


class Reward(_ContentModel):
    """One achievement reward (unlock something or grant money)."""

    type: Literal[
        "unlock_function",
        "unlock_ore",
        "unlock_upgrade",
        "unlock_module",
        "unlock_skin",
        "unlock_example",
        "unlock_recipe",
        "unlock_feature",
        "money",
    ]
    id: str | None = None
    amount: int | None = None


class Achievement(_ContentModel):
    """An achievement (achievements.json)."""

    id: str = Field(min_length=1)
    tab: Literal[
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
    ]
    parent: str | None = None
    title: str = Field(min_length=1)
    description: str = ""
    criteria: Criteria
    rewards: list[Reward] = Field(default_factory=list)


class MinerFrames(_ContentModel):
    """The four animation frames of one facing direction."""

    walk0: list[str]
    walk1: list[str]
    mine0: list[str]
    mine1: list[str]


class MinerSprites(_ContentModel):
    """The miner sprite grids, one frame set per facing direction."""

    down: MinerFrames
    up: MinerFrames
    left: MinerFrames
    right: MinerFrames


class Sprites(_ContentModel):
    """Sprite data (sprites.json): miner frames, the base and the shaft station."""

    miner: MinerSprites
    base: list[str]
    station: list[str]


class Example(_ContentModel):
    """An example player script (examples.json)."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    file: str = Field(min_length=1)
    unlocked_by: str | None = None


class Skin(_ContentModel):
    """A miner skin (skins.json): a palette swap of the sprite frames."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    unlocked_by: str | None = None
    palette: dict[str, str] = Field(default_factory=dict)

    @field_validator("palette")
    @classmethod
    def _check_palette(cls, value: dict[str, str]) -> dict[str, str]:
        for role, color in value.items():
            if len(role) != 1 or role == ".":
                raise ValueError(f"invalid palette role {role!r}")
            if not str(color).strip():
                raise ValueError(f"palette role {role!r} has an empty color")
        return value


class AudioSfxRecipe(_ContentModel):
    """A synthesized sound effect recipe (audio_sfx.json)."""

    id: str = Field(min_length=1)
    kind: Literal[
        "thunk",
        "pluck",
        "bell",
        "chime",
        "coin",
        "click",
        "whoosh",
        "pad",
        "drip",
        "hum",
        "crackle",
        "notes",
        "cascade",
        "sparkle",
        "tsk",
        "pop",
        "elevator",
        "rise",
        "bonk",
    ]
    params: dict[str, float] = Field(default_factory=dict)
    variants: int = Field(default=1, ge=1, le=16)
    pitch_jitter: float = Field(default=0.0, ge=0.0, le=1.0)
    gain: float = Field(default=1.0, ge=0.0, le=4.0)
    pitch_variants: int = Field(default=0, ge=0, le=16)

    @field_validator("params")
    @classmethod
    def _check_params(cls, value: dict[str, float]) -> dict[str, float]:
        for key, number in value.items():
            if not key:
                raise ValueError("parameter names must not be empty")
            if number != number or number in (float("inf"), float("-inf")):
                raise ValueError(f"parameter '{key}' must be finite")
        return value


class AudioAmbience(_ContentModel):
    """A procedural ambience bed (audio_ambience.json)."""

    id: str = Field(min_length=1)
    kind: Literal["wind", "rain", "galleries", "deep", "abyss"]
    duration: float = Field(default=8.0, gt=0.0, le=60.0)
    gain: float = Field(default=0.6, ge=0.0, le=4.0)
    params: dict[str, float] = Field(default_factory=dict)

    @field_validator("params")
    @classmethod
    def _check_params(cls, value: dict[str, float]) -> dict[str, float]:
        for key, number in value.items():
            if not key:
                raise ValueError("parameter names must not be empty")
            if number != number or number in (float("inf"), float("-inf")):
                raise ValueError(f"parameter '{key}' must be finite")
        return value


class AudioMood(_ContentModel):
    """A generative background music mood (audio_music.json)."""

    id: str = Field(min_length=1)
    root_note: int = Field(ge=0, le=127)
    scale: list[int] = Field(min_length=1)
    bpm: float = Field(gt=0)
    chords: list[list[int]] = Field(min_length=1)
    pad_gain: float = Field(default=0.6, ge=0.0)
    melody_density: float = Field(default=0.4, ge=0.0, le=1.0)
    bass: float = Field(default=0.4, ge=0.0)
    brightness: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("chords")
    @classmethod
    def _check_chords(cls, value: list[list[int]]) -> list[list[int]]:
        for chord in value:
            if not chord:
                raise ValueError("chords must not contain an empty chord")
        return value


class AudioDuck(_ContentModel):
    """A temporary music duck attached to an audio event rule."""

    amount: float = Field(default=0.5, ge=0.0, le=1.0)
    ms: int = Field(default=1200, ge=0)


class AudioEventRule(_ContentModel):
    """Map one EventBus event to one sound effect (audio_events.json)."""

    event: str = Field(min_length=1)
    sound: str = Field(min_length=1)
    volume: float = Field(default=1.0, ge=0.0, le=4.0)
    cooldown_ms: int = Field(default=0, ge=0)
    positional: bool = False
    layer_scoped: bool = False
    when: dict[str, Any] = Field(default_factory=dict)
    pitch: str = ""
    duck: AudioDuck | None = None


class AudioProtections(_ContentModel):
    """Voice and interval limits for the audio engine (audio.json)."""

    max_voices: int = Field(default=12, ge=1)
    min_interval_ms: dict[str, int] = Field(default_factory=dict)

    @field_validator("min_interval_ms")
    @classmethod
    def _check_intervals(cls, value: dict[str, int]) -> dict[str, int]:
        for sound_id, milliseconds in value.items():
            if not sound_id:
                raise ValueError("min_interval_ms keys must not be empty")
            if milliseconds < 0:
                raise ValueError("min_interval_ms values must be >= 0")
        return value


__all__ = [
    "Achievement",
    "AudioAmbience",
    "AudioDuck",
    "AudioEventRule",
    "AudioMood",
    "AudioProtections",
    "AudioSfxRecipe",
    "Biome",
    "CodexEntry",
    "Config",
    "ContentError",
    "CounterCriteria",
    "Criteria",
    "Example",
    "Feature",
    "FunctionSpec",
    "Layer",
    "MarketEntry",
    "MinerFrames",
    "MinerSprites",
    "ModuleSpec",
    "Ore",
    "Product",
    "Recipe",
    "Reward",
    "ScriptDefinesFunctionCriteria",
    "ScriptFeatureCriteria",
    "Skin",
    "Sprites",
    "TutorialStep",
    "Upgrade",
]
