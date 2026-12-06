"""(0.105.151 item11) A hostile that killed a citizen keeps the squads out.

C (5 Dec 18:06:00): a Cyclops killed the 4 citizens shut outside by a stuck
hatch; once the last was dead it could reach nobody, and "no more threats"
(planner_military) called the squads back with it alive on the map. The
fort's citizens' killers (an outsider, a great beast, a wild animal, from
the bridge's death events: killer_id, killer_kind) are booked here for a
game day; while one of them is alive on the map (a row of
others_on_map.threats), the recall leaves the AI's squads on their orders
(planner_beast_hold.recall_kept)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

KILL_HOLD_DAYS = 1                  # a citizen's killer keeps the squads out this long after the kill
HOSTILE_KILLERS = ("outsider", "great beast", "animal")


def note_citizen_killers(state: dict, memory, events: list) -> int:
    """Book each citizen's death by a hostile (not a citizen, not a ghost, not
    dead itself) as memory.citizen_killers {killer id (str): {tick, name}};
    entries older than KILL_HOLD_DAYS dropped. Returns how many booked."""
    from rests import citizen_death
    book = getattr(memory, "citizen_killers", None)
    if not isinstance(book, dict):
        book = {}
    now, n = abs_tick(state), 0
    for e in events or []:
        if not (isinstance(e, dict) and citizen_death(e) and not e.get("again")):
            continue
        k = e.get("killer_id")
        if (not isinstance(k, int) or isinstance(k, bool) or e.get("killer_dead")
                or e.get("killer_kind") not in HOSTILE_KILLERS):
            continue
        book[str(k)] = {"tick": now, "name": str(e.get("killer") or "")[:80]}
        n += 1
    memory.citizen_killers = {k: v for k, v in book.items()
                              if isinstance(_d(v).get("tick"), int)
                              and 0 <= now - v["tick"] < KILL_HOLD_DAYS * TICKS_PER_DAY}
    return n


def live_killers(s: dict, memory) -> list:
    """The threat rows (alive on the map) of hostiles that killed a citizen in
    the last KILL_HOLD_DAYS, whether or not they can reach anyone now."""
    book = _d(getattr(memory, "citizen_killers", None)) if memory is not None else {}
    if not book:
        return []
    now = abs_tick(s)
    fresh = {k for k, v in book.items()
             if isinstance(_d(v).get("tick"), int) and 0 <= now - v["tick"] < KILL_HOLD_DAYS * TICKS_PER_DAY}
    return [t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and str(t.get("id")) in fresh and not t.get("dead") and not t.get("caged")]


def killer_hold_squads(s: dict, memory) -> set:
    """The AI's squads on orders while a fresh citizen-killer lives: "no more
    threats" leaves them be."""
    if not live_killers(s, memory):
        return set()
    return {q.get("id") for q in _l(_d(s.get("military")).get("squads"))
            if isinstance(q, dict) and q.get("id") is not None and q.get("ai_orders")}
