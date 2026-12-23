"""Workshops by need (0.106 benches): the plug of brain/planner_capacity.py.

The rules themselves run where the old ones did (planner_industry's
_bottleneck_rule, planner_industry_stone's _industry_rules); here are the
switch, the memory they read (what is wanted since when, drink per dwarf by
the week), the filter over every rule's workshops levels, and the overdue
benches (said to the suggestion inbox and tried another way).
"""

from __future__ import annotations

import planner_capacity as C
from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

NAME = "benches"
KEEP_DAYS = 14          # a want that comes back within this is the same want
DRINK_EVERY_DAYS = 7
DRINK_KEEP = 12         # samples: a season


def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = {}
        memory.ext = ext
    if not isinstance(ext.get(NAME), dict):
        ext[NAME] = {}
    return ext[NAME]


def note_cycle(s: dict, memory, cfg: dict) -> None:
    """Since when each bench is wanted, and the week's drink per dwarf."""
    if memory is None or not C.on(cfg):
        return
    b = _d(s.get("buildings"))
    now = abs_tick(s)
    if not isinstance(now, int) or not b or "error" in b or "buildings" in _d(s.get("_errors")):
        return                                  # not read: nothing learned
    m = _book(memory)
    m["t"] = now
    old = _d(m.get("want"))
    new = {}
    for w in C.wants(s, cfg, memory):
        r = _d(old.get(w.shop))
        if not isinstance(r.get("since"), int) or r["since"] > now or r.get("n") != w.have:
            r = {"since": now, "n": w.have, "tries": 0, "next": 0}
        new[w.shop] = dict(r, last=now)
    for shop, r in old.items():                 # not wanted this cycle: kept a while (a count at its line comes and goes)
        r = _d(r)
        if (shop not in new and isinstance(r.get("last"), int) and 0 <= now - r["last"] <= KEEP_DAYS * TICKS_PER_DAY
                and C.standing(b, shop) <= (r.get("n") or 0)):
            new[shop] = r
    m["want"] = new
    per = C.drink_per(s)
    drink = [x for x in _l(m.get("drink")) if isinstance(x, list) and len(x) == 2 and isinstance(x[0], int)
             and 0 <= now - x[0] <= DRINK_KEEP * DRINK_EVERY_DAYS * TICKS_PER_DAY]
    if per is not None and (not drink or now - drink[-1][0] >= DRINK_EVERY_DAYS * TICKS_PER_DAY):
        drink.append([now, round(per, 2)])
    m["drink"] = drink[-DRINK_KEEP:]


def record(action, reply, memory, now) -> None:
    """An overdue bench tried another way (done or refused): the next try waits, doubling."""
    a = _d(action if isinstance(action, dict) else getattr(action, "action", None))
    m = _d(_d(getattr(memory, "ext", None)).get(NAME))
    t = m.get("t")
    if not isinstance(t, int) or not (a.get("type") == "place_mood_shop"
                                      or a.get("type") == "start_project" and a.get("join") is False):
        # (an ordinary level is no other way tried: it must not put one off)
        return
    line = C.CONFIG["benches_overdue_days"]
    for shop in set(_l(a.get("shops")) + [a.get("kind")]):
        r = _d(_d(m.get("want")).get(shop))
        if r and (t - r["since"]) // TICKS_PER_DAY >= line:
            days = min(C.CONFIG["benches_retry_max_days"], C.CONFIG["benches_urgent_days"] * 2 ** int(r.get("tries") or 0))
            r["tries"], r["next"] = int(r.get("tries") or 0) + 1, t + days * TICKS_PER_DAY


def journal(s: dict, memory) -> list:
    """One line when a bench becomes overdue."""
    out = []
    want = _d(C.book(memory).get("want"))
    for x in C.overdue(s, {}, memory):
        r = want[x["shop"]]
        if not r.get("told"):
            r["told"] = 1
            out.append({"kind": "overdue_step", "shop": x["shop"], "days": x["days"], "stage": x["stage"]})
    return out


def _overdue(s, ctx, proposals, notes) -> None:
    if C.on(ctx.cfg):
        C.overdue_rule(s, ctx.memory, ctx.cfg, proposals, notes)


def _shape(s, ctx, proposals, notes) -> None:
    if C.on(ctx.cfg):
        C.shape_levels(s, ctx.memory, ctx.cfg, proposals, notes)


FEATURE = {
    "name": NAME,
    "config": dict(C.CONFIG),
    "rules": [("late", _overdue), ("filter", _shape)],
    "note_cycle": note_cycle,
    "record": record,
    "journal": journal,
}
