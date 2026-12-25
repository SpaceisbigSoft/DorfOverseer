"""(0.110 2.1) A cavern well's hatch judged by whether a beast can be there before it is shut (lua/ai-shaft-reach.lua:
the geometry), not by "a great beast is somewhere in the cavern layer" (planner_shaft_guard).

The bridge gives each linked shaft a `reach` row: every great beast alive in its cavern, seen by the fort or not,
its distance, and the tiles it can go in two of the watcher's looks. `clear` and everything read: the layer guard
lets that shaft go. It holds as before when the watcher isn't running or failed, when a beast can't be read, when the
bridge's switch isn't on yet, and for a shaft not yet dug through (held_shaft_beast: nothing is dug into a beast's layer).
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["reach_on", "reach_clear", "reach_release", "reach_words", "reach_switch", "reach_thirst"]


def reach_on(cfg: dict | None = None) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_shaft_reach_on") is True and conf_soft(cfg, "water_on") is not False


def reach_clear(x: dict) -> bool:
    r = _d(x.get("reach"))
    return (r.get("on") is True and r.get("read") is True and r.get("clear") is True
            and x.get("watching") is True and not x.get("watch_error") and not x.get("cancelled"))


def reach_release(gates: list, guard: dict, cfg: dict | None = None) -> list:
    """Takes the shafts no beast can reach in time out of `guard`; their gates."""
    if not reach_on(cfg):
        return []
    out = [x for x in gates if x.get("project_id") in guard and reach_clear(x)]
    for x in out:
        guard.pop(x["project_id"], None)
    return out


def reach_words(x: dict) -> str:
    """'<name> 150 tiles off, 42 are enough' for a shaft let go."""
    g = next((_d(b) for b in _l(_d(x.get("reach")).get("great"))), {})
    if not g:
        return "no great beast is left in its cavern"
    return (f"{str(g.get('name') or 'the great beast')[:60]} is {g.get('d')} tiles off and the hatch is shut before it "
            f"can come {g.get('need')}")


def reach_switch(gates: list, cfg: dict | None = None):
    """The bridge's switch to send with the next well_shaft step (None: it stands as wished, or an older bridge)."""
    rows = [_d(x.get("reach")) for x in gates if isinstance(x.get("reach"), dict)]
    want = reach_on(cfg)
    return want if any(r.get("on") is not want for r in rows) else None


REACH_THIRST = 35000             # of 75000, the end: ten game days before "dehydrated", for the bucket's way to a bed


def reach_thirst(s: dict, cfg: dict | None = None) -> str:
    """Who has only well water to save them and has gone without so long that one shaft opens though a beast lives in
    its layer: thirst wins over all but an enemy at the opening (24 Dec: B's two patients died waiting for "dehydrated").
    Words, "" when nobody or switched off."""
    if not reach_on(cfg):
        return ""
    from planner_shaft_guard import WELL_ONLY_THIRST
    rows = [r for r in _l(_d(s.get("thirst")).get("list")) if isinstance(r, dict) and r.get("reason") in WELL_ONLY_THIRST
            and isinstance(r.get("timer"), (int, float)) and r["timer"] >= REACH_THIRST]
    if not rows:
        return ""
    return (", ".join(str(r.get("name") or f"unit {r.get('id')}") for r in rows[:3])
            + (f" and {len(rows) - 3} more" if len(rows) > 3 else "") + " parched, with only well water to save them")
