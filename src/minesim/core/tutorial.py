"""First-run guide logic (content/tutorial.json).

The guide is a tiny state machine: one step at a time, each step advances
on an event or a UI action. It is deliberately UI-free so it can be
tested headless and saved with the game.
"""

from __future__ import annotations

from typing import Any

from minesim.core.events import (
    AchievementUnlocked,
    EventBus,
    Moved,
    OreMined,
    ScriptStarted,
    Sold,
    TutorialCompleted,
    UpgradeBought,
)

__all__ = ["TutorialService", "TutorialState"]


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class TutorialState:
    """Saved progress of the first-run guide."""

    __slots__ = ("completed", "dismissed", "step_index", "started")

    def __init__(
        self,
        completed: bool = False,
        dismissed: bool = False,
        step_index: int = 0,
        started: bool = False,
    ) -> None:
        self.completed = bool(completed)
        self.dismissed = bool(dismissed)
        self.step_index = max(0, int(step_index))
        self.started = bool(started)

    def to_dict(self) -> dict[str, Any]:
        return {
            "completed": bool(self.completed),
            "dismissed": bool(self.dismissed),
            "step_index": int(self.step_index),
            "started": bool(self.started),
        }

    @classmethod
    def from_dict(cls, data: Any) -> TutorialState:
        if not isinstance(data, dict):
            return cls()
        return cls(
            completed=bool(data.get("completed", False)),
            dismissed=bool(data.get("dismissed", False)),
            step_index=int(data.get("step_index", 0) or 0),
            started=bool(data.get("started", False)),
        )

    def reset(self) -> None:
        """Return to a fresh, not-yet-started guide."""
        self.completed = False
        self.dismissed = False
        self.step_index = 0
        self.started = False

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, TutorialState):
            return self.to_dict() == other.to_dict()
        return NotImplemented

    def __repr__(self) -> str:
        return (
            f"TutorialState(started={self.started!r}, step_index={self.step_index!r}, "
            f"completed={self.completed!r}, dismissed={self.dismissed!r})"
        )


class TutorialService:
    """Drive the first-run guide and publish :class:`TutorialCompleted`."""

    def __init__(
        self,
        content: Any = None,
        state: Any = None,
        events: Any = None,
        progression: Any = None,
    ) -> None:
        self._content = content
        self._state = state if isinstance(state, TutorialState) else TutorialState.from_dict(state)
        self._events = events if events is not None else EventBus()
        self._progression = progression
        self._subscribed_bus: Any = None
        self._subscribe(self._events)

    @property
    def content(self) -> Any:
        """The game content."""
        return self._content

    @content.setter
    def content(self, value: Any) -> None:
        self._content = value

    @property
    def state(self) -> TutorialState:
        """The saved guide state."""
        return self._state

    @state.setter
    def state(self, value: TutorialState) -> None:
        self._state = value

    @property
    def steps(self) -> list[Any]:
        """The tutorial steps in file order."""
        raw = _get(self._content, "tutorial")
        if isinstance(raw, (list, tuple)):
            return list(raw)
        return []

    @property
    def active(self) -> bool:
        """True while the guide is showing a step."""
        return bool(self._state.started and not self._state.completed and not self._state.dismissed)

    @property
    def completed(self) -> bool:
        """True after the last step (or after dismissing the guide)."""
        return bool(self._state.completed or self._state.dismissed)

    @property
    def step_index(self) -> int:
        """Index of the current step."""
        return int(self._state.step_index)

    @property
    def current_step(self) -> Any:
        """The current step (``None`` when inactive or finished)."""
        if not self.active:
            return None
        steps = self.steps
        if 0 <= self._state.step_index < len(steps):
            return steps[self._state.step_index]
        return None

    def maybe_start(self, is_new_game: bool = True) -> bool:
        """Start at step 0 for a brand-new game; return True if started."""
        if not is_new_game or not self.steps:
            return False
        if self._state.completed or self._state.dismissed:
            return False
        self._state.started = True
        self._state.step_index = min(self._state.step_index, len(self.steps) - 1)
        return True

    def start(self) -> bool:
        """Start the guide from its current step (used by Reset tutorial)."""
        if not self.steps:
            return False
        self._state.started = True
        self._state.completed = False
        self._state.dismissed = False
        self._state.step_index = 0
        return True

    def reset(self) -> None:
        """Reset all progress so the guide can start again."""
        self._state.reset()

    def notify(self, name: str) -> bool:
        """Advance when ``name`` matches the current step's ``advance_on``."""
        if not self.active:
            return False
        step = self.current_step
        if step is None:
            return False
        advance_on = str(_get(step, "advance_on", "") or "")
        if not advance_on or str(name) != advance_on:
            return False
        return self.advance()

    def notify_action(self, name: str) -> bool:
        """Alias for :meth:`notify` (used by UI actions)."""
        return self.notify(name)

    def advance(self) -> bool:
        """Move to the next step; complete the guide after the last one."""
        if not self.active:
            return False
        self._state.step_index += 1
        if self._state.step_index >= len(self.steps):
            self._state.step_index = max(0, len(self.steps) - 1)
            self._state.started = False
            self._state.completed = True
            self._mark_done()
            return True
        return True

    def skip_step(self) -> bool:
        """Skip the current step (the last skip finishes the guide)."""
        return self.advance()

    def dismiss(self) -> None:
        """Hide the whole guide without completing it."""
        self._state.started = False
        self._state.dismissed = True

    def _mark_done(self) -> None:
        progression = self._progression
        state = _get(progression, "state")
        if state is not None and hasattr(state, "counters"):
            state.counters["tutorial_done"] = 1
        bus = self._events
        if bus is not None and hasattr(bus, "publish"):
            bus.publish(TutorialCompleted())

    # -- subscriptions --------------------------------------------------------

    def _subscribe(self, bus: Any) -> None:
        if bus is None or bus is self._subscribed_bus:
            return
        self._subscribed_bus = bus
        try:
            bus.subscribe(ScriptStarted, lambda _event: self.notify("script_started"))
            bus.subscribe(Moved, lambda _event: self.notify("miner_moved"))
            bus.subscribe(OreMined, lambda _event: self.notify("ore_mined"))
            bus.subscribe(Sold, lambda _event: self.notify("sold"))
            bus.subscribe(UpgradeBought, lambda _event: self.notify("upgrade_bought"))
            bus.subscribe(AchievementUnlocked, self._on_achievement)
        except Exception:
            return

    def _on_achievement(self, event: Any) -> None:
        achievement_id = str(_get(event, "id", "") or "")
        if achievement_id:
            self.notify(f"achievement:{achievement_id}")

    def to_dict(self) -> dict[str, Any]:
        """Return the guide state for saving."""
        return self._state.to_dict()

    @classmethod
    def from_dict(
        cls,
        data: Any,
        content: Any = None,
        events: Any = None,
        progression: Any = None,
    ) -> TutorialService:
        """Rebuild a service from :meth:`to_dict` output."""
        return cls(content=content, state=data, events=events, progression=progression)
