"""(0.110 2.1) A cavern well's hatch judged by whether a beast can be there before it is shut (lua/ai-shaft-reach.lua:
the geometry), not by "a great beast is somewhere in the cavern layer" (planner_shaft_guard).

The bridge gives each linked shaft a `reach` row: every great beast alive in its cavern, seen by the fort or not,
its distance, and the tiles it can go in two of the watcher's looks. `clear` and everything read: the layer guard
lets that shaft go. It holds as before when the watcher isn't running or failed, when a beast can't be read, when the
bridge's switch isn't on yet, and for a shaft not yet dug through (held_shaft_beast: nothing is dug into a beast's layer).

(0.119 n4) The spell (`water_shaft_spell_on`, off as shipped: switches_off.TRIAL): while a patient thirsts (SPELL_THIRST), no
other water is in the fort and no shaft may be opened by the ordinary marks, ONE shaft is judged by the bridge's close look
(every 10 ticks) for two days at most: shut at 40 tiles, opened from 65, any great beast taken for as fast as DF lets
anything be. Two looks of 100 ticks ask 109 and 134 of a map with 144 from its middle to its edge: the wells of a fort in
the middle were shut for as long as the beast lived. Without the switch nothing opens a hatch for thirst over a flier or
climber alive in its layer (until 0.119 n4 thirst did, from 35,000).
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["reach_on", "reach_clear", "reach_release", "reach_words", "reach_switch",
           "gives_water", "spell_on", "on_the_book", "spell_turn"]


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


SPELL_OPEN = 65                  # lua/ai-shaft-reach.lua: two close looks at a tile a tick, SLACK, and SHUT_MORE
SPELL_HOLD = 600                 # the bridge's SHAFT_CLEAR: more is left of the day a shut hatch stays shut
SPELL_THIRST = 25000             # of 75000: "thirsty" (planner_thirst); a bucket's way to a bed and two tries


def spell_on(cfg: dict | None = None) -> bool:
    from util import conf_soft
    return reach_on(cfg) and conf_soft(cfg, "water_shaft_spell_on") is True


def on_the_book(gates: list) -> bool:
    """A spell runs, or one that ended has a hatch not yet read shut: no other shaft is opened."""
    return any(_d(_d(x.get("reach")).get("close")).get(k) for x in gates for k in ("spell", "ending"))


def gives_water(s: dict, x: dict) -> bool:
    """Would this shaft, open, give anybody water: its well stands, there is water under it, its door isn't locked."""
    from planner_wells_caverns import _frost_wells
    if x.get("door_locked") or x.get("digging") or x.get("breaking") or x.get("held") or x.get("cancelled"):
        return False
    if any(_d(p).get("id") == x.get("project_id") for p in _l(_d(s.get("projects")).get("open"))):
        return False                                    # the well over it is still to be built
    at = (_d(x.get("shaft_hatch")).get("x"), _d(x.get("shaft_hatch")).get("y"))
    return not any(w.get("water") in ("dry", "ice") and (w.get("x"), w.get("y")) == at for w in _frost_wells(s))


def _spell_thirst(s: dict) -> str:
    from planner_shaft_guard import WELL_ONLY_THIRST
    rows = [r for r in _l(_d(s.get("thirst")).get("list")) if isinstance(r, dict) and r.get("reason") in WELL_ONLY_THIRST
            and isinstance(r.get("timer"), (int, float)) and r["timer"] >= SPELL_THIRST]
    if not rows:
        return ""
    more = f" and {len(rows) - 2} more" if len(rows) > 2 else ""
    return ", ".join(str(r.get("name") or f"unit {r.get('id')}") for r in rows[:2]) + more


def _spell_fit(s: dict, x: dict) -> int | None:
    """How far off the nearest great beast is for a shaft a spell may open, None for one it may not."""
    r, near = _d(x.get("reach")), _d(x.get("watch_near"))
    c = _d(r.get("close"))
    if (x.get("gate") != "closed" or x.get("breach_lock") or not gives_water(s, x)
            or r.get("on") is not True or r.get("read") is not True or r.get("clear") is not False
            or x.get("watching") is not True or x.get("watch_error") or not c or c.get("late") or c.get("spell") or c.get("ending") or c.get("rest")
            or (near and near.get("by_reach") is not True) or (x.get("shut_hold") or 0) > SPELL_HOLD):
        return None
    ds = [_d(g).get("d") for g in _l(r.get("great"))]
    return min(ds) if ds and all(isinstance(d, int) and d >= SPELL_OPEN for d in ds) else None


def spell_turn(s: dict, gates: list, short: str, cfg: dict | None = None) -> tuple:
    """(what the well_shaft step carries as `spell`: a shaft's id, False to end one, None nothing; why; the gates' rows as
    they are to be judged now)."""
    running = next((_d(_d(x.get("reach")).get("close")).get("spell") for x in gates
                    if _d(_d(x.get("reach")).get("close")).get("spell")), None)
    who = _spell_thirst(s) if spell_on(cfg) and short else ""
    if running is not None:
        if not who:
            return False, "nobody lies thirsty for well water now: the cavern well goes by the beast's whole reach again", gates
        return None, "", gates
    if not who:
        return None, "", gates
    fit = [(d, -x["project_id"], x) for x in gates if isinstance(x.get("project_id"), int) and (d := _spell_fit(s, x)) is not None]
    # a well that gives water, or one the ordinary marks let open (at once, or when its hold is over): no spell beside it
    if not fit or any(gives_water(s, x) and (x.get("gate") == "open" or x.get("gate") == "closed" and reach_clear(x)
                                             and not x.get("watch_near") and not x.get("breach_lock")) for x in gates):
        return None, "", gates
    d, _n, best = max(fit, key=lambda t: t[:2])
    name = str(_d(_l(best["reach"]["great"])[0]).get("name") or "the great beast")[:60]
    row = {k: v for k, v in best.items() if k != "watch_near"}
    row.update(reach=dict(best["reach"], clear=True), shut_hold=0)
    why = (f"{who} thirsty with only well water to save them: one cavern well opened for two days at most, {name} "
           f"{d} tiles off, looked at every 10 ticks and shut out at 40")
    return best["project_id"], why, [row if x is best else x for x in gates]
