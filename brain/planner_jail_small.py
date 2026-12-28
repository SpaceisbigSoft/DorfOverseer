"""planner_jail_small (0.118e): a small fort that is fed and watered may dig its jail though it still counts as young."""

from __future__ import annotations

from digest import _d
from planner_core_fort import food_per_dwarf

__all__ = ["DEFAULTS", "jail_small"]

DEFAULTS = {
    "jail_small_on": True,
    "jail_small_food": 10,      # this much food a head...
    "jail_small_drink": 10,     # ...and this much drink
}


def _setting(cfg: dict, key: str):
    v = _d(cfg).get(key)
    return DEFAULTS[key] if v is None else v


def jail_small(s: dict, cfg: dict, citizens: int) -> bool:
    """(0.118e) A small fort fed and watered may have its jail. The Deep mine of 27 Dec counted as young with 17 dwarves for
    fifteen months (food 13 to 16 a head, 40 asked), and its sheriff and captain of the guard fretted over the want of
    chains every week: 19,180 stress on the captain, who ended unhappy. In all three forts of that day it stopped with the
    jail. Fifteen dwarves whatever Justice says: a harsher fort's sooner jail waits until it is grown, as before."""
    return (bool(_setting(cfg, "jail_small_on")) and citizens >= cfg["min_dwarves_for_jail"]
            and food_per_dwarf(s) >= _setting(cfg, "jail_small_food")
            and (_d(s.get("stocks")).get("drink") or 0) >= citizens * _setting(cfg, "jail_small_drink"))
