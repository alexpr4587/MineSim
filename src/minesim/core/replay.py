"""Replay files: a deterministic snapshot of a game and its scripts.

A replay is a small zip archive with a single ``replay.json`` entry. It
stores the world seed, the game version, a save-game snapshot at the
start, the player scripts, the miner-to-script assignments and the
number of ticks to play. Replays only contain player scripts; manual UI
actions are never recorded, which keeps playback deterministic.

This module is pure core code: it never imports the UI, audio or the
script runner. :class:`minesim.scripting.replay.ReplayPlayer` turns a
replay into a running lockstep session.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from minesim.core.save import SaveGame

__all__ = [
    "REPLAY_EXTENSION",
    "REPLAY_FORMAT",
    "REPLAY_FORMAT_VERSION",
    "Replay",
    "ReplayAssignment",
    "ReplayError",
    "load_replay",
    "read_replay",
    "save_replay",
    "ticks_for_seconds",
    "write_replay",
]

REPLAY_EXTENSION = ".msreplay"
REPLAY_FORMAT = "minesim-replay"
REPLAY_FORMAT_VERSION = 1
ENTRY_NAME = "replay.json"


class ReplayError(Exception):
    """Raised when a replay file is missing, corrupted or too new."""


def _game_version() -> str:
    try:
        from minesim import __version__

        return str(__version__)
    except Exception:  # pragma: no cover - defensive
        return "unknown"


def ticks_for_seconds(seconds: float, tick_hz: int = 10) -> int:
    """Convert a duration in seconds to a whole number of engine ticks."""
    return max(0, int(round(float(seconds) * max(1, int(tick_hz)))))


class ReplayAssignment(BaseModel):
    """One miner running one script from a tick (relative to the replay start)."""

    model_config = ConfigDict(extra="ignore")

    miner_id: int = 0
    script: str = ""
    start_tick: int = 0


class Replay(BaseModel):
    """A serialised, deterministic replay (``replay.json`` inside a zip)."""

    model_config = ConfigDict(extra="ignore")

    format: str = REPLAY_FORMAT
    format_version: int = REPLAY_FORMAT_VERSION
    game_version: str = Field(default_factory=_game_version)
    seed: int = 0
    tick_hz: int = 10
    start_tick: int = 0
    ticks: int = 0
    save: dict[str, Any] = Field(default_factory=dict)
    scripts: dict[str, str] = Field(default_factory=dict)
    assignments: list[ReplayAssignment] = Field(default_factory=list)

    @property
    def duration_seconds(self) -> float:
        """The replay length in seconds at its recording tick rate."""
        return float(self.ticks) / float(max(1, int(self.tick_hz)))

    def assignment_list(self) -> list[ReplayAssignment]:
        """Return the assignments as plain pydantic models (stable order)."""
        return list(self.assignments)

    @classmethod
    def from_game(
        cls,
        game: Any,
        *,
        ticks: int | None = None,
        seconds: float | None = None,
        scripts: dict[str, str] | None = None,
        assignments: list[ReplayAssignment | dict[str, Any]] | None = None,
        start_tick: int | None = None,
    ) -> Replay:
        """Build a replay from ``game`` without touching the filesystem.

        Either ``ticks`` or ``seconds`` is required (``seconds`` uses the
        content tick rate). The save snapshot is taken at the current
        tick and the assignment ticks are relative to it.
        """
        content = getattr(game, "content", None)
        config = getattr(content, "config", None)
        tick_hz = int(getattr(config, "tick_hz", 10) or 10)
        if ticks is None:
            ticks = ticks_for_seconds(seconds or 0.0, tick_hz)
        if int(ticks) < 0:
            raise ReplayError("ticks must be >= 0")
        savegame = game.to_savegame()
        if start_tick is None:
            start_tick = int(getattr(game, "tick", 0) or 0)
        parsed: list[ReplayAssignment] = []
        for entry in assignments or []:
            if isinstance(entry, ReplayAssignment):
                parsed.append(entry)
            else:
                parsed.append(ReplayAssignment.model_validate(entry))
        return cls(
            format=REPLAY_FORMAT,
            format_version=REPLAY_FORMAT_VERSION,
            game_version=_game_version(),
            seed=int(savegame.seed),
            tick_hz=tick_hz,
            start_tick=int(start_tick),
            ticks=int(ticks),
            save=savegame.to_dict(),
            scripts={str(name): str(text) for name, text in (scripts or {}).items()},
            assignments=parsed,
        )

    def savegame(self) -> SaveGame:
        """Return the starting snapshot as a :class:`SaveGame`."""
        if not self.save:
            raise ReplayError("replay has no save snapshot")
        try:
            return SaveGame.from_dict(self.save)
        except Exception as exc:
            raise ReplayError(f"replay contains an invalid save snapshot: {exc}") from None

    def to_dict(self) -> dict[str, Any]:
        """Return the replay as a JSON-serialisable dict."""
        return self.model_dump()

    def to_json(self) -> str:
        """Return the replay JSON payload (stable key order)."""
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    @classmethod
    def from_dict(cls, data: Any) -> Replay:
        """Validate and build a replay from a raw dict."""
        try:
            replay = cls.model_validate(data)
        except ValidationError as exc:
            raise ReplayError(f"invalid replay data: {exc}") from None
        replay._validate_format()
        return replay

    def _validate_format(self) -> None:
        if self.format != REPLAY_FORMAT:
            raise ReplayError(f"not a MineSim replay (format {self.format!r})")
        if int(self.format_version) > REPLAY_FORMAT_VERSION:
            raise ReplayError(
                f"replay format {self.format_version} is newer than "
                f"the supported version {REPLAY_FORMAT_VERSION}"
            )

    def write(self, path: str | Path) -> Path:
        """Write the replay zip to ``path`` and return it."""
        target = Path(path)
        if target.suffix.lower() != REPLAY_EXTENSION:
            target = target.with_suffix(REPLAY_EXTENSION)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = self.to_json().encode("utf-8")
        try:
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                info = zipfile.ZipInfo(ENTRY_NAME, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, payload)
        except OSError as exc:
            raise ReplayError(f"could not write replay to {target}: {exc}") from exc
        return target

    dump = write

    @classmethod
    def load(cls, path: str | Path) -> Replay:
        """Read a replay zip (or plain JSON) from ``path``."""
        target = Path(path)
        try:
            if zipfile.is_zipfile(target):
                with zipfile.ZipFile(target) as archive:
                    try:
                        payload = archive.read(ENTRY_NAME)
                    except KeyError:
                        raise ReplayError(f"replay {target} is missing {ENTRY_NAME}") from None
            else:
                payload = target.read_bytes()
        except FileNotFoundError:
            raise ReplayError(f"replay file not found: {target}") from None
        except OSError as exc:
            raise ReplayError(f"could not read replay {target}: {exc}") from exc
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ReplayError(f"corrupted replay {target}: {exc}") from None
        return cls.from_dict(data)

    read = load
    open = load


def write_replay(replay: Replay | dict[str, Any], path: str | Path) -> Path:
    """Write ``replay`` (a Replay or dict) to ``path``."""
    if isinstance(replay, dict):
        replay = Replay.from_dict(replay)
    return replay.write(path)


def read_replay(path: str | Path) -> Replay:
    """Read a replay from ``path``."""
    return Replay.load(path)


load_replay = read_replay
save_replay = write_replay
