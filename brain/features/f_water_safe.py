"""Keep the bridge's safe water works switch in step with the brain."""
from __future__ import annotations

from digest import _d
from planner_core import Proposal

CONFIG = {
    "water_safe_on": True,
}


def mode_rule(s, ctx, proposals, notes):
    sec = _d(s.get("water_safe"))
    current = sec.get("on")
    if not isinstance(current, bool):
        return

    want = ctx.cfg.get("water_safe_on", True) is True
    if current != want:
        action = {"type": "water_safe_mode", "on": want}
        reason = "set the bridge's switch for water works that can't flood the fort (water_safe_on)"
        proposals.append(Proposal("water_safe_mode", action, reason, 5))


FEATURE = {
    "name": "water_safe",
    "config": CONFIG,
    "rules": [("late", mode_rule)],
    "classes": {"water_safe_mode": "survival"},
    "sections": {"water_safe": {}},
    "words": {"water_safe_mode": "the safe water works, on or off"},
    "themes": {"water_safe_mode": "water works that can't flood the fort"},
}
