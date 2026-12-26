"""(0.116) A fort of soldiers drills while it is small.

The played War-hold (the seventh game, 26 Dec, run 062648): two soldiers named and armed on day 105 with 13 dwarves; they stood
on Ready, untrained and with no room to train in, until day 196, when the fort had 15 (`train_min_citizens`, one line for
every type). The barracks was asked for on day 327: the seven beds never caught up with the dwarves, so
`planner_type_first.level` would not have come either.

At Militarism `type_first_slider` and up the small fort's guard trains:
  begins   on Ready by the AI's own order, food and drink over the lines of a young fort's own level, no crisis, nobody waiting
           for care, and `war_drill_workers` adults (and the type's own share) left at work; the room comes first
           (a barracks, or the training ground on a hall's floor: f_gear.drill_ground), so no hand is taken for nothing
  ends     under `war_drill_workers_keep` at work, or food or drink under half those lines, or in a crisis; then a month on
           Ready before it begins again (planner_gear_train)
Nobody more is drafted for it: the number stays planner_draft_guard's. `war_drill_on` False: as 0.115."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import care_waiting, food_per_dwarf
from planner_gear_state import on

__all__ = ["fit", "room_of", "begins", "goes_on", "wants_room", "why"]


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _militarism(s: dict) -> float:
    return float(_num(_d(_d(s.get("settings")).get("traits")).get("militarism")) or 0)


def _workers(s: dict, cfg: dict) -> tuple | None:
    """(the adults left at work, the least of the fort's type), None unread."""
    from planner_fort_type import workers_share
    from planner_workforce import held_off
    adults, mil = _num(_d(s.get("dwarves")).get("adults")), _d(s.get("military"))
    men = _num(mil.get("soldiers_all"))
    men = _num(mil.get("soldiers")) if men is None else men
    if not adults or men is None:
        return None
    return adults - men - held_off(s, cfg), math.ceil(adults * workers_share(s, cfg) - 1e-9)


def fit(s: dict, memory, cfg: dict, going: bool) -> bool:
    """May the small fort spare its guard for training? `going`: it trains now, and the lower lines hold."""
    if not on(cfg, "gear_guard_on") or cfg.get("war_drill_on") is not True or _militarism(s) < cfg["type_first_slider"]:
        return False
    if _d(getattr(memory, "crisis", None)).get("why") or {"stocks", "dwarves", "military"} & set(_d(s.get("_errors"))):
        return False
    left, half = _workers(s, cfg), 0.5 if going else 1.0
    if left is None or left[0] < max(left[1], cfg["war_drill_workers_keep" if going else "war_drill_workers"]):
        return False
    people = max(1, int(_num(_d(s.get("dwarves")).get("total")) or 0))
    drink = (_num(_d(s.get("stocks")).get("drink")) or 0) / people
    if food_per_dwarf(s) < half * cfg["character_piety_food_per_dwarf"] or drink < half * cfg["character_piety_drink_per_dwarf"]:
        return False
    return going or not care_waiting(s)


def room_of(s: dict, q: dict) -> bool:
    """Has this squad a barracks or a training ground?"""
    return any(q.get("id") in _l(b.get("squads")) for b in _l(_d(s.get("military")).get("barracks")) if isinstance(b, dict))


def begins(s: dict, memory, cfg: dict, q: dict) -> bool:
    return room_of(s, q) and fit(s, memory, cfg, False)


def goes_on(s: dict, memory, cfg: dict, q: dict) -> bool:
    return room_of(s, q) and fit(s, memory, cfg, True)


def wants_room(s: dict, memory, cfg: dict, q: dict) -> bool:
    """A squad on Ready by the AI's own order that would train if it had the room."""
    from planner_gear_state import is_ready, ready_rests
    return (int(_num(_d(s.get("dwarves")).get("total")) or 0) < cfg["train_min_citizens"] and is_ready(q.get("routine"))
            and q.get("id") in ready_rests(memory) and not q.get("ai_orders") and not room_of(s, q) and fit(s, memory, cfg, False))


def why(s: dict) -> str:
    return f"a fort of soldiers drills while it is small (Militarism {_militarism(s):+.0f}), food, drink and hands enough"
