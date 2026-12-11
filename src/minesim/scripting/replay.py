"""Play a replay in deterministic lockstep (scripts run in subprocesses).

A :class:`ReplayPlayer` restores the replay snapshot into a fresh
:class:`~minesim.core.game.Game`, writes the recorded scripts to a
temporary scripts folder and starts each assignment at its tick. It
then advances the engine with :class:`~minesim.scripting.manager.ScriptManager`
semantics: the world only steps while every running script waits for a
game reply, so two runs of the same replay reach the same engine state.
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any

from minesim.core.game import Game
from minesim.core.replay import Replay, ReplayError
from minesim.scripting.manager import ScriptManager

__all__ = ["ReplayPlayer", "run_replay"]


class ReplayPlayer:
    """Restore and play a :class:`~minesim.core.replay.Replay`."""

    def __init__(
        self,
        replay: Replay | str | Path,
        content: Any = None,
        *,
        scripts_dir: str | Path | None = None,
        max_ticks: int | None = None,
    ) -> None:
        if not isinstance(replay, Replay):
            replay = Replay.load(replay)
        self.replay = replay
        self._temp_dir: tempfile.TemporaryDirectory[str] | None = None
        if scripts_dir is None:
            self._temp_dir = tempfile.TemporaryDirectory(prefix="minesim-replay-")
            self.scripts_dir = Path(self._temp_dir.name)
        else:
            self.scripts_dir = Path(scripts_dir)
            self.scripts_dir.mkdir(parents=True, exist_ok=True)
        self.game: Game = Game.from_savegame(replay.savegame(), content)
        self.manager = ScriptManager(self.game, self.scripts_dir)
        self.start_tick = int(self.game.tick)
        self.elapsed = 0
        self.finished = False
        self._limit = int(replay.ticks if max_ticks is None else max_ticks)
        self._limit = max(0, self._limit)
        self._started: set[int] = set()
        self._write_scripts()
        self._validate_assignments()

    # -- lifecycle ------------------------------------------------------------

    def _write_scripts(self) -> None:
        for name, source in self.replay.scripts.items():
            clean = Path(str(name)).name
            if not clean or not clean.endswith(".py"):
                continue
            (self.scripts_dir / clean).write_text(str(source), encoding="utf-8")

    def _validate_assignments(self) -> None:
        available = set(self.replay.scripts)
        for assignment in self.replay.assignments:
            name = Path(str(assignment.script)).name
            if name not in available:
                raise ReplayError(
                    f"assignment for miner {assignment.miner_id} uses missing script {name!r}"
                )

    # -- playback -------------------------------------------------------------

    @property
    def tick(self) -> int:
        """The current engine tick (absolute, including the snapshot tick)."""
        return int(self.game.tick)

    @property
    def remaining(self) -> int:
        """Ticks left before the replay ends."""
        return max(0, self._limit - self.elapsed)

    @property
    def done(self) -> bool:
        """True once the requested number of ticks has been played."""
        return bool(self.finished or self.elapsed >= self._limit)

    def _start_due(self) -> None:
        for index, assignment in enumerate(self.replay.assignments):
            if index in self._started:
                continue
            if int(assignment.start_tick) > self.elapsed:
                continue
            name = Path(str(assignment.script)).name
            source = self.replay.scripts.get(name, "")
            try:
                self.manager.start(int(assignment.miner_id), name, source)
            except Exception:
                self._started.add(index)
                raise
            self._started.add(index)

    def _step_once(self) -> bool:
        """Advance one engine tick in lockstep. Return False when idle."""
        self._start_due()
        self.manager.pump()
        running = [host for host in self.manager.hosts.values() if host.is_running]
        if running:
            if all(host.is_blocked for host in running):
                self.game.engine.step()
                self.elapsed += 1
                return True
            time.sleep(0.001)
            return True
        pending = any(
            index not in self._started and int(assignment.start_tick) > self.elapsed
            for index, assignment in enumerate(self.replay.assignments)
        )
        if bool(getattr(self.game.engine, "is_idle", True)) and not pending:
            return False
        self.game.engine.step()
        self.elapsed += 1
        return True

    def advance(self, ticks: int = 1) -> int:
        """Advance up to ``ticks`` ticks; return how many were played."""
        requested = max(0, int(ticks))
        begin = self.elapsed
        target = min(self._limit, self.elapsed + requested)
        while self.elapsed < target and not self.finished:
            if not self._step_once():
                self.finished = True
                break
        if self.elapsed >= self._limit:
            self.finished = True
        return self.elapsed - begin

    def run(self) -> Game:
        """Play the whole replay and return the final game."""
        while not self.done:
            self.advance(max(1, self.remaining))
        return self.game

    def state_dict(self) -> dict[str, Any]:
        """Return the current engine state as a save dict (for comparisons)."""
        return self.game.to_savegame().to_dict()

    def close(self) -> None:
        """Stop all scripts and remove the temporary scripts folder."""
        try:
            self.manager.stop_all()
        except Exception:
            pass
        if self._temp_dir is not None:
            try:
                self._temp_dir.cleanup()
            except Exception:
                pass
            self._temp_dir = None

    def __enter__(self) -> ReplayPlayer:
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.close()

    def __del__(self) -> None:  # pragma: no cover - best effort cleanup
        try:
            self.close()
        except Exception:
            pass


def run_replay(
    replay: Replay | str | Path,
    *,
    ticks: int | None = None,
    content: Any = None,
) -> ReplayPlayer:
    """Play ``replay`` to the end (or ``ticks``) and return the player.

    The returned player keeps the scripts alive; call
    :meth:`ReplayPlayer.close` when the resulting game is no longer needed.
    """
    player = ReplayPlayer(replay, content, max_ticks=ticks)
    player.run()
    return player
