"""Generate ``docs/API.md``, ``docs/GUIDE.md`` and ``docs/PROGRESSION.md``.

Usage: ``python tools/gen_docs.py``
The default outputs are ``docs/API.md``, ``docs/GUIDE.md`` and
``docs/PROGRESSION.md`` relative to the repository root.
"""

from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path
from typing import Any

# Make the src layout importable when run as a plain script.
_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_ROOT = Path(__file__).resolve().parents[1]
_CONTENT = _ROOT / "src" / "minesim" / "content"
_DOCS = _ROOT / "docs"

__all__ = ["generate_api_md", "generate_guide_md", "generate_progression_md", "main"]

_TAB_ORDER = (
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
)
_TAB_TITLES = {
    "code": "Code",
    "mining": "Mining",
    "business": "Business",
    "trading": "Trading",
    "industry": "Industry",
    "fleet": "Fleet",
    "explorer": "Explorer",
    "data": "Data",
    "engineering": "Engineering",
    "depths": "Depths",
    "collection": "Collection",
}


def _load_json(name: str) -> Any:
    with open(_CONTENT / name, encoding="utf-8") as handle:
        return json.load(handle)


def _minerlib_doc(name: str) -> str:
    """Return the docstring of a :mod:`minesim.runner.minerlib` function."""
    from minesim.runner import minerlib

    fn = getattr(minerlib, name, None)
    if fn is None:
        return ""
    return inspect.getdoc(fn) or ""


def _achievement_titles() -> dict[str, str]:
    titles: dict[str, str] = {}
    for entry in _load_json("achievements.json"):
        if isinstance(entry, dict) and entry.get("id"):
            titles[str(entry["id"])] = str(entry.get("title", entry["id"]))
    return titles


def _unlocked_by_label(unlocked_by: Any, titles: dict[str, str]) -> str:
    if not unlocked_by:
        return "available from the start"
    title = titles.get(str(unlocked_by), str(unlocked_by))
    return f"unlocks with the **{title}** achievement"


def generate_api_md(output: str | Path | None = None) -> Path:
    """Generate ``docs/API.md`` and return its path."""
    functions = _load_json("functions.json")
    modules = _load_json("modules.json")
    titles = _achievement_titles()

    lines: list[str] = []
    lines.append("# MineSim API")
    lines.append("")
    lines.append(
        "MineSim exposes a small, deterministic API to player scripts. "
        "The game process never executes player code; scripts run in a "
        "separate subprocess started by `minesim.scripting.host`. "
        "See the README for the safety note."
    )
    lines.append("")

    lines.append("## Player API functions")
    lines.append("")
    lines.append(
        "Functions are called directly, e.g. `move(East)`, `mine()`, "
        "`sell()`. Locked functions raise `NotUnlockedError` until the "
        "required achievement is unlocked."
    )
    lines.append("")
    lines.append("| Function | Signature | Description | Cost | Example | Unlocked by |")
    lines.append("|---|---|---|---|---|---|")
    for entry in functions:
        name = str(entry.get("name", ""))
        signature = str(entry.get("signature", ""))
        doc = str(entry.get("doc", ""))
        cost = str(entry.get("cost", ""))
        example = str(entry.get("example", ""))
        unlocked_by = entry.get("unlocked_by")
        lines.append(
            f"| `{name}` | `{signature}` | {doc} | {cost} | `{example}` | "
            f"{_unlocked_by_label(unlocked_by, titles)} |"
        )
    lines.append("")

    for entry in functions:
        name = str(entry.get("name", ""))
        signature = str(entry.get("signature", ""))
        doc = str(entry.get("doc", ""))
        category = str(entry.get("category", ""))
        unlocked_by = entry.get("unlocked_by")
        lines.append(f"### `{name}`")
        lines.append("")
        lines.append(f"**Signature:** `{signature}`")
        lines.append("")
        lines.append(f"**Category:** {category}")
        lines.append("")
        lines.append(f"**Description:** {doc}")
        lines.append("")
        lines.append(f"**Cost:** {entry.get('cost', '')}")
        lines.append("")
        lines.append("**Example:**")
        lines.append("")
        lines.append("```python")
        lines.append(str(entry.get("example", "")))
        lines.append("```")
        lines.append("")
        lines.append(f"**Unlocked by:** {_unlocked_by_label(unlocked_by, titles)}")
        lines.append("")

    lines.append("## minerlib helper module")
    lines.append("")
    lines.append(
        "`minerlib` is a pure-Python helper module importable by player scripts. "
        "The primitive API functions (`move`, `mine`, `peek`, `position`) are "
        "injected by the runner; the helpers below are implemented in "
        "`src/minesim/runner/minerlib.py`."
    )
    lines.append("")

    helper_names = (
        "goto",
        "go_home",
        "sweep",
        "spiral",
        "ring",
        "nearest",
        "goto_nearest",
        "mine_here",
        "mine_until",
        "haul",
        "farm",
        "route",
        "goto_route",
        "ore_map",
        "energy_to",
        "can_return",
        "charge_full",
        "safe_farm",
        "to_station",
        "go_down",
        "go_up",
        "dive",
        "cool_down",
        "heat_budget",
        "smart_unload",
        "stagger",
        "sma",
        "trend",
        "sell_if",
        "best_item_to_sell",
        "moving_average",
        "linear_fit",
        "refine_all",
        "wait_for_refinery",
        "best_contract",
        "fulfill",
    )
    for name in helper_names:
        doc = _minerlib_doc(name)
        lines.append(f"### `minerlib.{name}`")
        lines.append("")
        if doc:
            # Render the docstring, indenting continuation lines.
            for paragraph in doc.split("\n\n"):
                lines.append(paragraph.strip())
                lines.append("")
        else:
            lines.append("*No documentation.*")
            lines.append("")

    class_names = (
        "Forecast",
        "Worker",
        "EnergyAwareWorker",
        "MinerWorker",
        "HaulerWorker",
        "Fleet",
        "Samples",
    )
    for name in class_names:
        doc = _minerlib_doc(name)
        lines.append(f"### `minerlib.{name}`")
        lines.append("")
        if doc:
            for paragraph in doc.split("\n\n"):
                lines.append(paragraph.strip())
                lines.append("")
        else:
            lines.append("*No documentation.*")
            lines.append("")

    lines.append("## Standard library modules")
    lines.append("")
    lines.append(
        "Player scripts may import the standard-library modules below once the "
        "required achievement is unlocked. All other imports are blocked."
    )
    lines.append("")
    lines.append("| Module | Unlocked by |")
    lines.append("|---|---|")
    for entry in modules:
        name = str(entry.get("name", ""))
        unlocked_by = entry.get("unlocked_by")
        lines.append(f"| `{name}` | {_unlocked_by_label(unlocked_by, titles)} |")
    lines.append("")

    from minesim.runner.aliases import DEPRECATED_ALIASES

    lines.append("## Deprecated")
    lines.append("")
    lines.append(
        "These old function names still work as aliases, print one console "
        "notice per script run and will be removed in a future release."
    )
    lines.append("")
    for old_name, new_name in DEPRECATED_ALIASES.items():
        lines.append(f"- `{old_name}` -> `{new_name}`")
    lines.append("")

    lines.append("## Safety")
    lines.append("")
    lines.append(
        "Player scripts run in a separate subprocess with a restricted namespace. "
        "This is **not** a security sandbox: only run scripts you trust."
    )
    lines.append("")

    out = Path(output) if output else (_DOCS / "API.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def _criteria_label(criteria: Any) -> str:
    """Return a human-readable description of an achievement criterion."""
    if not isinstance(criteria, dict):
        return "Unknown."
    criteria_type = criteria.get("type")
    if criteria_type == "counter":
        counter = str(criteria.get("counter", ""))
        target = criteria.get("target", 1)
        return f"`{counter}` reaches {target}."
    if criteria_type == "script_feature":
        feature = str(criteria.get("feature", ""))
        return f"A script uses `{feature}`."
    if criteria_type == "script_defines_function":
        return "A script defines a function."
    return "Unknown."


def _reward_label(reward: Any) -> str:
    """Return a human-readable description of one achievement reward."""
    if not isinstance(reward, dict):
        return ""
    reward_type = reward.get("type")
    reward_id = reward.get("id")
    if reward_type == "money":
        return f"+{reward.get('amount', 0)} money"
    if not reward_id:
        return ""
    labels = {
        "unlock_function": "function",
        "unlock_ore": "ore",
        "unlock_upgrade": "upgrade",
        "unlock_module": "module",
        "unlock_skin": "skin",
        "unlock_example": "example",
        "unlock_recipe": "recipe",
        "unlock_feature": "feature",
    }
    kind = labels.get(str(reward_type))
    if kind is None:
        return ""
    return f"{kind} `{reward_id}`"


def _unlocked_by_entries(achievement_id: str) -> list[str]:
    """Return every content entry whose ``unlocked_by`` is the achievement."""
    collections = (
        ("ores.json", "id", "ore"),
        ("functions.json", "name", "function"),
        ("modules.json", "name", "module"),
        ("upgrades.json", "id", "upgrade"),
        ("skins.json", "id", "skin"),
        ("examples.json", "id", "example"),
        ("recipes.json", "id", "recipe"),
        ("features.json", "id", "feature"),
    )
    entries: list[str] = []
    for filename, key, kind in collections:
        try:
            data = _load_json(filename)
        except FileNotFoundError:
            continue
        for entry in data:
            if isinstance(entry, dict) and entry.get("unlocked_by") == achievement_id:
                entries.append(f"{kind} `{entry.get(key, '')}`")
    return entries


def generate_guide_md(output: str | Path | None = None) -> Path:
    """Generate ``docs/GUIDE.md`` and return its path."""
    achievements = _load_json("achievements.json")
    titles = {
        str(entry.get("id")): str(entry.get("title", entry.get("id")))
        for entry in achievements
        if isinstance(entry, dict)
    }

    lines: list[str] = []
    lines.append("# MineSim Achievement Guide")
    lines.append("")
    lines.append(
        "Every achievement belongs to one of eleven tabs: Code, Mining, Business, "
        "Trading, Industry, Fleet, Explorer, Data, Engineering, Depths and "
        "Collection. An "
        "achievement becomes available once its parent is completed. Completing it "
        "grants the rewards and unlocks listed below."
    )
    lines.append("")

    for tab_id in _TAB_ORDER:
        tab_achievements = [
            entry
            for entry in achievements
            if isinstance(entry, dict) and entry.get("tab") == tab_id
        ]
        if not tab_achievements:
            continue
        lines.append(f"## {_TAB_TITLES[tab_id]}")
        lines.append("")
        for entry in tab_achievements:
            achievement_id = str(entry.get("id", ""))
            title = str(entry.get("title", achievement_id))
            lines.append(f"### {title} (`{achievement_id}`)")
            lines.append("")
            description = str(entry.get("description", ""))
            if description:
                lines.append(description)
                lines.append("")
            parent = entry.get("parent")
            if parent:
                lines.append(f"**Requires:** {titles.get(str(parent), str(parent))}")
                lines.append("")
            lines.append(f"**Criteria:** {_criteria_label(entry.get('criteria'))}")
            lines.append("")
            rewards = [
                label
                for label in (_reward_label(reward) for reward in entry.get("rewards", []))
                if label
            ]
            lines.append(f"**Rewards:** {'; '.join(rewards) if rewards else 'None.'}")
            lines.append("")
            unlocked = _unlocked_by_entries(achievement_id)
            lines.append(f"**Unlocks:** {'; '.join(unlocked) if unlocked else 'Nothing.'}")
            lines.append("")

    out = Path(output) if output else (_DOCS / "GUIDE.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


_COUNTER_ROWS: tuple[tuple[str, str, str], ...] = (
    ("tiles_moved", "`Moved`", "Tiles moved, in total."),
    ("max_distance", "`Moved`", "Maximum Chebyshev distance from `(0, 0)` ever reached."),
    ("biome:<id>", "`Moved`", "`1` once the biome `<id>` has been visited."),
    ("biomes_visited", "`Moved`", "Number of distinct biomes visited."),
    ("mined:any", "`OreMined`", "Ore items mined, in total."),
    ("mined:<ore_id>", "`OreMined`", "Items mined of one ore."),
    (
        "unique_ores_mined",
        "`OreMined`",
        "Number of distinct ores mined at least once.",
    ),
    (
        "attempts:any",
        "`MineAttempted`",
        "Mining attempts that rolled the dice (success or `miss`).",
    ),
    ("attempts:<ore_id>", "`MineAttempted`", "Dice-rolled attempts on one ore."),
    (
        "fail:<reason>",
        "`MineAttempted`, `MoveRefused`",
        "Every non-success outcome, including `miss` and rule failures "
        "(`locked_ore`, `tool_too_weak`, `inventory_full`, `nothing_to_mine`, "
        "`low_energy`, `overheated`).",
    ),
    ("streak", "`MineAttempted`", "Best run of consecutive successful attempts."),
    ("fail_streak", "`MineAttempted`", "Best run of consecutive `miss` attempts."),
    ("sales", "`Sold`", "Sales that earned money."),
    ("money_earned", "`Sold`", "Total money earned from sales."),
    ("largest_sale", "`Sold`", "Largest amount of money earned by a single sale."),
    (
        "ores_in_one_sale",
        "`Sold`",
        "Largest number of distinct ores in a single sale.",
    ),
    ("upgrades_bought", "`UpgradeBought`", "Upgrade levels bought."),
    ("regens", "`TileRegenerated`", "Tiles regenerated by `World.advance`."),
    ("scripts_run", "`ScriptStarted`", "Scripts started."),
    ("scripts_finished", "`ScriptFinished`", "Scripts that finished normally."),
    (
        "script_feature:<feature>",
        "`ScriptStarted`",
        "`1` once a script with that feature starts (internal; used by `script_feature` criteria).",
    ),
    (
        "good_estimates",
        "`EstimateSubmitted`",
        "Estimates judged good (within tolerance).",
    ),
    (
        "unloads",
        "`Unloaded`",
        "Unloads that moved at least one item into the warehouse.",
    ),
    (
        "warehouse_peak",
        "`Unloaded`, `RefineFinished`, `StockSold`, `TickAdvanced`",
        "Largest number of items ever stored in the warehouse.",
    ),
    (
        "sold_high",
        "`Sold`",
        "Items sold while the market index was at least `1.25`.",
    ),
    ("recipe:<id>", "`RefineFinished`", "Completed runs of recipe `<id>`."),
    ("bars_made", "`RefineFinished`", "Refined output items produced."),
    (
        "contracts_done",
        "`ContractDelivered`",
        "Delivery contracts completed.",
    ),
    (
        "contract_reward_total",
        "`ContractDelivered`",
        "Total money earned from completed contracts.",
    ),
    ("miners_spawned", "`MinerSpawned`", "Miners added to the fleet."),
    (
        "max_miners_alive",
        "`MinerSpawned`, `MinerRemoved`",
        "Largest fleet size ever reached.",
    ),
    (
        "events_started",
        "`WorldEventStarted`",
        "Random world events that started.",
    ),
    (
        "rich_vein_mined",
        "`OreMined`",
        "Ore items mined while a rich vein was active.",
    ),
    (
        "slow_zone_moves",
        "`Moved`",
        "Moves made into or inside a slow zone.",
    ),
    ("max_layer", "`LayerChanged`", "Deepest layer ever reached."),
    ("descents", "`LayerChanged`", "Moves to a deeper layer."),
    ("mined_layer:<n>", "`OreMined`", "Ore items mined on layer `<n>`."),
    (
        "energy_used",
        "`EnergySpent`",
        "Total energy spent starting actions.",
    ),
    ("charges", "`Charged`", "Recharge actions that restored energy."),
    (
        "strandings",
        "`MinerStranded`",
        "Miners that ran out of energy away from a station.",
    ),
    (
        "rescues",
        "`MinerRescued`",
        "Stranded miners towed back to a station.",
    ),
    (
        "overheats",
        "`MinerOverheated`",
        "Miners that reached the overheat threshold.",
    ),
    (
        "peak_temp",
        "`TemperatureChanged`",
        "Highest whole-degree temperature reached without overheating.",
    ),
    (
        "dock_wait_ticks",
        "`DockServed`",
        "Total ticks miners waited in the dock queue.",
    ),
    ("dock_units", "`DockServed`", "Units served by the shared dock."),
    (
        "peak_deep_miners",
        "`LayerChanged`, `MinerSpawned`, `MinerRemoved`, `TickAdvanced`",
        "Largest number of miners at the same time on layers with `heat > 0`.",
    ),
    (
        "fail:low_energy",
        "`MineAttempted`, `MoveRefused`",
        "Rule failures or refused moves caused by an empty battery.",
    ),
    (
        "fail:overheated",
        "`MineAttempted`, `MoveRefused`",
        "Rule failures or refused moves caused by an overheated miner.",
    ),
    ("api:<function>", "`ApiCalled`", "Successful calls to the player API function `<function>`."),
    (
        "codex_entries",
        "`CodexDiscovered`",
        "Journal entries discovered, in total.",
    ),
    (
        "codex:<category>",
        "`CodexDiscovered`",
        "Discovered entries in one Journal category (`ores`, `products`, "
        "`biomes`, `layers`, `skins` or `events`).",
    ),
    (
        "rare_finds",
        "`OreMined`",
        "Units of gold or ruby mined.",
    ),
    ("ticks_played", "`TickAdvanced`", "Highest engine tick reached."),
    (
        "rain_seen",
        "`WeatherChanged`",
        "Rain periods the player was present for.",
    ),
    (
        "tutorial_done",
        "`TutorialCompleted`",
        "`1` once the first-run guide is finished.",
    ),
)


def generate_progression_md(output: str | Path | None = None) -> Path:
    """Generate ``docs/PROGRESSION.md`` and return its path."""
    lines: list[str] = []
    lines.append("# Progression counters")
    lines.append("")
    lines.append(
        "`ProgressionService` and `JournalService` maintain every counter below "
        "from engine and script events. Achievement criteria of type `counter` "
        "read the counter named by `counter`; `script_feature` criteria read the "
        "internal `script_feature:<feature>` counters. All counters are stored in "
        "the save file (save version 14) and default to `0` when a save predates "
        "them."
    )
    lines.append("")
    lines.append("| Counter | Event | Meaning |")
    lines.append("|---|---|---|")
    for name, event, meaning in _COUNTER_ROWS:
        lines.append(f"| `{name}` | {event} | {meaning} |")
    lines.append("")
    lines.append("## Features and recipe unlocks")
    lines.append("")
    lines.append(
        "`features.json` names every gated game feature (`warehouse`, `market`, "
        "`refinery`, `contracts`, `miners`). A feature or recipe with "
        "`unlocked_by: null` starts unlocked; otherwise the achievement named "
        "there grants it with an `unlock_feature` or `unlock_recipe` reward. "
        "The UI shows an overlay with `Unlocks with: <achievement title>` while "
        "a feature is locked, and game actions on the feature refuse with "
        "`reason: locked_feature`."
    )
    lines.append("")
    lines.append("## Script features")
    lines.append("")
    lines.append(
        "`scripting/host.py` parses the script with `ast.parse` (never executes "
        "it) and reports a `frozenset[str]` on `ScriptStarted`:"
    )
    lines.append("")
    lines.append("| Feature | Detected when the script contains |")
    lines.append("|---|---|")
    feature_rows = (
        ("defines_function", "a `def` or `async def`"),
        ("uses_import", "an `import` or `from ... import`"),
        (
            "uses_comprehension",
            "a list/set/dict comprehension or a generator expression",
        ),
        ("uses_class", "a `class`"),
        ("uses_try", "a `try` statement"),
        ("uses_recursion", "a function that calls itself by name"),
        ("uses_lambda", "a `lambda`"),
        ("uses_generator", "a `yield` or `yield from` inside a function"),
        ("uses_inheritance", "a `class` with a base other than `object`"),
    )
    for feature, detected in feature_rows:
        lines.append(f"| `{feature}` | {detected} |")
    lines.append("")
    lines.append(
        "The legacy criteria type `script_defines_function` is an alias of the "
        "`script_feature` criterion with feature `defines_function`."
    )
    lines.append("")
    lines.append("## Attempts and failures")
    lines.append("")
    lines.append(
        "A `mine()` that rolls the dice is an attempt, whether it succeeds or "
        "misses. A rule failure (`locked_ore`, `tool_too_weak`, "
        "`inventory_full`, `nothing_to_mine`, `low_energy`, `overheated`) is not "
        "an attempt, but it still increments `fail:<reason>`. A `Move` refused "
        "because the battery is empty or the miner is overheated publishes "
        "`MoveRefused` and increments the same `fail:<reason>` counter. Rule "
        "failures do not break a success or miss streak because they are not "
        "attempts."
    )
    lines.append("")

    out = Path(output) if output else (_DOCS / "PROGRESSION.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    """Entry point for the docs generator."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        base = Path(args[0])
        api_path = generate_api_md(base)
        guide_path = generate_guide_md(base.with_name("GUIDE.md"))
        progression_path = generate_progression_md(base.with_name("PROGRESSION.md"))
    else:
        api_path = generate_api_md()
        guide_path = generate_guide_md()
        progression_path = generate_progression_md()
    print(str(api_path))
    print(str(guide_path))
    print(str(progression_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
