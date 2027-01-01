"""Choose bay widths and add them to eligible hall project actions."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

CONFIG = {"bays_on": True, "bays_from": 30, "bays_wide": 11}
KINDS = ("dining", "tavern", "temple")
_PETITION_FIELDS = ("deity_hf", "religion", "profession", "ruler", "royal")


def _slider(traits: object, key: str) -> int | float | Decimal | Fraction:
    value = dict.get(traits, key, 0) if isinstance(traits, dict) else 0
    if isinstance(value, float):
        return value if math.isfinite(value) else 0
    if isinstance(value, Decimal):
        return value if value.is_finite() else 0
    if isinstance(value, (int, Fraction)) and not isinstance(value, bool):
        return value
    return 0


def bay_width(people: object, traits: object, cfg: object) -> int | None:
    if not isinstance(cfg, dict) or type(people) is not int:
        return None
    if dict.get(cfg, "bays_on", CONFIG["bays_on"]) is not True:
        return None

    minimum = dict.get(cfg, "bays_from", CONFIG["bays_from"])
    wide = dict.get(cfg, "bays_wide", CONFIG["bays_wide"])
    if type(minimum) is not int or type(wide) is not int or people < minimum:
        return None

    growth, caution = _slider(traits, "growth"), _slider(traits, "caution")
    if growth <= -50 and caution <= -50:
        return min(14, wide + 2)

    growth, caution = max(0, growth), max(0, caution)
    try:
        reduction = round((growth + caution) / 100)
    except (ArithmeticError, TypeError, ValueError):
        reduction = round((Fraction(growth) + Fraction(caution)) / 100)
    return max(9, min(14, wide - reduction))


def send(action: object, s: object, cfg: object, traits: object) -> object:
    try:
        if not isinstance(action, dict) or action.get("type", action.get("action")) != "start_project":
            return action
        if action.get("kind") not in KINDS or any(key in action for key in _PETITION_FIELDS):
            return action

        style = action.get("style", {})
        if not isinstance(style, dict) or "bays" in style:
            return action
        width = bay_width(s["dwarves"]["total"], traits, cfg)
        if width is not None:
            return {**action, "style": {**style, "bays": width}}
    except Exception:
        return action
    return action


def sent(action, s, cfg):
    """A new level as it is sent (planner_quiet_beds.quiet_action): a big hall in bays; `giveway` False with that switch off."""
    try:
        if isinstance(action, dict) and action.get("type") == "farm_plots":
            from planner_nofarm import sent as field_sent         # (wave 3)
            return field_sent(action, cfg)
        if not isinstance(action, dict) or action.get("type") != "start_project":
            return action
        from planner_core import _traits
        settings = s.get("settings") if isinstance(s, dict) else None
        action = send(action, s, cfg, _traits(s) if isinstance(settings, dict) else {})
        if cfg.get("seats_on", True) is True and action.get("kind") in ("dining", "tavern", "library"):      # (0.120, 5b) ai-seats
            action = {**action, "style": {**(action.get("style") or {}), "seats": True}}
        if action.get("kind") == "tavern" and cfg.get("working_halls_on", True):
            action = {**action, "dance_floor": True}
        if cfg.get("giveway_on", True) is False and "giveway" not in action:
            action = {**action, "giveway": False}
    except Exception:  # noqa: BLE001  (the order as it was)
        pass
    return action
