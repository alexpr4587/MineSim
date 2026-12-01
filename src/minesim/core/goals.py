"""Pick the small set of next goals shown by the HUD widget.

A goal is an available achievement (its parent is completed and it is
not done yet). Goals are ordered by progress fraction, highest first, so
the player sees the ones they are closest to finishing. Ties keep the
achievement file order.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = ["Goal", "goal_hint", "select_goals"]


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _reward_hint(achievement: Any) -> str:
    rewards = _get(achievement, "rewards") or []
    parts: list[str] = []
    for reward in rewards:
        reward_type = _get(reward, "type")
        reward_id = _get(reward, "id")
        amount = _get(reward, "amount")
        if reward_type == "unlock_function" and reward_id:
            parts.append(f"Unlocks {reward_id}()")
        elif reward_type == "unlock_ore" and reward_id:
            parts.append(f"Unlocks {reward_id} ore")
        elif reward_type == "unlock_upgrade" and reward_id:
            parts.append(f"Unlocks {reward_id} upgrade")
        elif reward_type == "unlock_module" and reward_id:
            parts.append(f"Unlocks the {reward_id} module")
        elif reward_type == "unlock_skin" and reward_id:
            parts.append(f"Unlocks the {reward_id} skin")
        elif reward_type == "unlock_example" and reward_id:
            parts.append(f"Unlocks example {reward_id}")
        elif reward_type == "unlock_recipe" and reward_id:
            parts.append(f"Unlocks {reward_id}")
        elif reward_type == "unlock_feature" and reward_id:
            parts.append(f"Unlocks {reward_id}")
        elif reward_type == "money" and amount is not None:
            parts.append(f"+{int(amount)} money")
    return "; ".join(parts)


def goal_hint(achievement: Any) -> str:
    """Return a short hint about what completing ``achievement`` unlocks."""
    hint = _reward_hint(achievement)
    if hint:
        return hint
    description = str(_get(achievement, "description", "") or "")
    if description:
        return description
    return "A new achievement"


@dataclass(frozen=True, slots=True)
class Goal:
    """One next-goal row for the HUD widget."""

    achievement_id: str
    title: str
    description: str
    current: int
    target: int
    fraction: float
    hint: str

    @property
    def id(self) -> str:
        """Alias for :attr:`achievement_id`."""
        return self.achievement_id

    @property
    def progress(self) -> tuple[int, int]:
        """Return ``(current, target)``."""
        return (self.current, self.target)


def _achievements(content: Any) -> list[Any]:
    raw = _get(content, "achievements")
    if isinstance(raw, dict):
        return list(raw.values())
    if isinstance(raw, list):
        return list(raw)
    return []


def select_goals(progression: Any, content: Any = None, limit: int = 3) -> list[Goal]:
    """Return up to ``limit`` next goals ordered by progress fraction."""
    if progression is None:
        return []
    limit = max(0, int(limit))
    if limit == 0:
        return []
    content = content if content is not None else _get(progression, "content")
    achievements = _achievements(content)
    order = {str(_get(achievement, "id")): index for index, achievement in enumerate(achievements)}
    candidates: list[tuple[float, int, Goal]] = []
    for achievement in achievements:
        achievement_id = str(_get(achievement, "id", ""))
        if not achievement_id:
            continue
        try:
            if not progression.is_available(achievement_id):
                continue
            current, target = progression.progress(achievement_id)
        except Exception:
            continue
        current = int(current)
        target = int(target)
        fraction = (current / target) if target > 0 else 0.0
        fraction = max(0.0, min(1.0, fraction))
        candidates.append(
            (
                -fraction,
                order.get(achievement_id, 0),
                Goal(
                    achievement_id=achievement_id,
                    title=str(_get(achievement, "title", achievement_id)),
                    description=str(_get(achievement, "description", "") or ""),
                    current=current,
                    target=target,
                    fraction=fraction,
                    hint=goal_hint(achievement),
                ),
            )
        )
    candidates.sort(key=lambda item: (item[0], item[1]))
    return [goal for _fraction, _order, goal in candidates[:limit]]
