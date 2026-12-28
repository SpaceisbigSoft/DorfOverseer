"""(0.118) A peaceful fort's guard has a room, and a month in three to train in it.

The Monastery (run 004531, 27 Dec; Militarism -60): its guard of three to six stood on Ready from the first summer on, 569 days
with no room and no training, mean skill 0.0. Three doors were shut at once: "a peaceful fort puts nobody on training"
(planner_gear_train), the training ground on a hall's floor only for a squad on training or a small War-hold's (f_gear.drill_ground),
and the barracks level (6.0 on the ladder at -60) behind the temples (10.5), taverns and suites, which never ran out.

At Militarism -50 and below, from `train_min_citizens` dwarves on, one of the AI's squads at a time:
  room     the training ground first (3x3 to 5x5 of a hall's floor: enough for so few); without it nobody leaves his work
  trains   `gear_peace_drill_days` on end, then `gear_peace_drill_rest_days` on Ready, at work in uniform
  not      in a crisis or an alarm, nor under the type's own floor of workers; a squad the player put on Ready or off duty is his
  ends     before its days are over in a crisis or under that floor, and rests its whole rest then (in an alarm it stays: armed)
`gear_peace_drill_on` False: as before (one squad on Ready all year, none on training).
memory.ext["gear"]: peace_drill {squad id: since when it trains}, peace_over {squad id: when its last turn was over}."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, _traits, abs_tick
from planner_gear_state import ai_squad_ids, gear_mem, in_uniform, is_ready, on, ready_rests, resting

__all__ = ["CONFIG", "peaceful", "turns", "wants_room"]

CONFIG = {
    "gear_peace_drill_on": True,            # (0.118) all of the above
    "gear_peace_drill_days": 28,            # so long a peaceful fort's squad trains...
    "gear_peace_drill_rest_days": 56,       # ...and so long it works before its next turn
}


def peaceful(s: dict, cfg: dict) -> bool:
    return (on(cfg, "gear_ready_on") and cfg.get("gear_peace_drill_on", True) is True and float(_traits(s).get("militarism") or 0) <= -50
            and int(_d(s.get("dwarves")).get("total") or 0) >= int(cfg.get("train_min_citizens", 15)))


def _hands(s: dict, memory, cfg: dict) -> bool:
    """No crisis, no alarm, and the type's floor of workers kept with the guard away from work."""
    from planner_war_drill import _workers
    if _d(getattr(memory, "crisis", None)).get("why") or s.get("civ_alert") is True or {"dwarves", "military"} & set(_d(s.get("_errors"))):
        return False
    left = _workers(s, cfg)
    return left is not None and left[0] >= left[1]


def _called_back(s: dict, memory, cfg: dict) -> str:
    """Why the squad that trains is wanted at work before its month is over; "" where it isn't, or the count was not read."""
    from planner_war_drill import _workers
    if _d(getattr(memory, "crisis", None)).get("why"):
        return "the fort is in a crisis"
    left = None if {"dwarves", "military"} & set(_d(s.get("_errors"))) else _workers(s, cfg)
    return f"only {left[0]} are left at work, and {left[1]} are wanted" if left and left[0] < left[1] else ""


def _free(q: dict, memory, mine: set) -> bool:
    """A manned squad of the AI's, at rest by the AI's own order and on no errand."""
    if (q.get("id") not in mine or not q.get("members") or q.get("training") or q.get("ai_orders") or q.get("orders")
            or q.get("sheltering") or not resting(q)):
        return False
    if is_ready(q.get("routine")):
        return q["id"] in ready_rests(memory) or q["id"] in _l(gear_mem(memory).get("small"))
    return not (q["id"] in memory.squads_trained and q["id"] not in memory.squads_rested)      # (trained, then off duty: the player's)


def _book(memory, key: str) -> dict:
    gm = gear_mem(memory)
    if not isinstance(gm.get(key), dict):                # (a save turns an empty {} into [])
        gm[key] = {}
    return gm[key]


def wants_room(s: dict, memory, cfg: dict, q: dict) -> bool:
    """(f_gear.drill_ground) A peaceful fort's squad that would train if it had the room."""
    if memory is None or not peaceful(s, cfg):
        return False
    mine = ai_squad_ids(memory, _l(_d(s.get("military")).get("squads")))
    return _free(q, memory, mine) and _hands(s, memory, cfg)


def turns(s: dict, memory, cfg: dict, squads: list, train_to: str, rest: str) -> list:
    """One squad's turn begins, or ends."""
    from planner_gear_train import _name, _put, _tools_clash
    from planner_squads_train import squad_rooms
    now, gm = abs_tick(s), gear_mem(memory)
    book, over = _book(memory, "peace_drill"), _book(memory, "peace_over")
    mine, busy = ai_squad_ids(memory, squads), False
    here = {str(q["id"]): q for q in squads}
    for k in [k for k in book if k not in here or resting(here[k])]:
        book.pop(k)
        over[k] = now
    for k in [k for k in over if k not in here]:
        over.pop(k)
    for q in squads:
        if q["id"] not in mine or q["id"] not in memory.squads_trained or q.get("training") or resting(q):
            continue
        since = book.get(str(q["id"]))
        if not isinstance(since, int) or since > now:    # (an older save loaded)
            since = book[str(q["id"])] = now
        if q["id"] in _l(gm.get("small")):
            gm["small"].remove(q["id"])                  # (Ready from now on is a rest)
        done = now - since >= float(cfg.get("gear_peace_drill_days", 28)) * TICKS_PER_DAY
        why = "has trained its month" if done else _called_back(s, memory, cfg)
        if why and not q.get("ai_orders"):
            return [_put(q, rest, f"{_name(q)} {why if done else 'stops training, ' + why}: back to work, in "
                                  f"uniform ({rest}); in a peaceful fort the guard trains again in {cfg.get('gear_peace_drill_rest_days', 56)} days")]
        busy = True
    if busy or not _hands(s, memory, cfg):
        return []
    rests = float(cfg.get("gear_peace_drill_rest_days", 56)) * TICKS_PER_DAY
    if not any(in_uniform(q) for q in squads):
        return []                                        # (one on Ready first: the fort's standing guard)
    may = [q for q in squads if _free(q, memory, mine) and squad_rooms(s, q)[1] and not _tools_clash(s, cfg, q["id"])
           and not (isinstance(over.get(str(q["id"])), int) and 0 <= now - over[str(q["id"])] < rests)]
    if not may:
        return []
    q = min(may, key=lambda q: (over.get(str(q["id"]), 0), q["id"]))
    return [_put(q, train_to, f"{_name(q)} trains for {cfg.get('gear_peace_drill_days', 28)} days ({train_to.lower()}): a peaceful fort's "
                              "guard too forgets what it never practises; one squad at a time")]
