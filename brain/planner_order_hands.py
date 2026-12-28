"""No more luxury than there are hands (0.110, 3.3 first part).

run200, 24 Dec: 31 civilians held nearly every trade of a fort of 105, and of 645 cancelled orders 331 had a job waiting at a
bench. Every craft, statue and ring ordered then stands before a bed or a barrel in some dwarf's day.

The jobs of the AI's orders that wait at a bench with nobody on them are counted against the grown civilians. Over
`orders_hands_from` of them (and at least MIN_JOBS) no new luxury is ordered (crafts, jewellery, statues, gems: what
orders_first never hurries), until they are under `orders_hands_to` and MIN_DAYS are over. Never a mood's, a noble's or a
mandate's order (exempt in the order check), nor anything the fort lives by.
(0.117) Trinkets and finery wait for `orders_trinkets_hands` civilians (once there, down to two fewer): in game 7's six new
forts 15 of the 19 such orders placed with seven or eight of them were taken off: 6 after 29 to 83 days with 4 pieces of 20
made at most, 9 because furniture, mechanisms or the well wanted their stone.
(0.118) No luxury either: the statues a level that is dug has waited for `orders_level_statue_days`. Game 7's War-hold: benches
behind from winter on, and its first landmark stood open for three statues, 79 days when the year ended, never ordered.
`orders_hands_on` False: ordered as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "order_hands"
CONFIG = {"orders_hands_on": True, "orders_hands_from": 0.6, "orders_hands_to": 0.3,
          "orders_level_statue_days": 14,   # (0.118) 0: never
          "orders_trinkets_hands": 9,       # (0.117) grown civilians before the first trinkets; 0: from the first day
          "orders_gather_once_on": True,           # (0.118) a shrub with a job isn't marked again; its second and later jobs cancelled
          "orders_cook_lone_on": True}     # (0.118) a fort's one kitchen is kept for the bench crew's cook alone, or for nobody
MIN_JOBS, MIN_DAYS = 8, 3
TRINKETS = ("trinket_orders", "needs_finery")
OLD_DAYS = 5                    # the plan's measure: jobs untaken so long, of all at the benches


def on(cfg) -> bool:
    return _d(cfg).get("orders_hands_on", True) is not False


def hands(s: dict) -> int | None:
    """Grown civilians fit for work (the miners' section counts them too)."""
    n = _int(_d(s.get("dwarves")).get("work_capable"))
    return n if n is not None else _int(_d(s.get("labor")).get("adults"))


def _busy(s: dict) -> set:
    """The benches where a dwarf is at some job."""
    out = {w.get("id") for w in _l(_d(s.get("order_desk")).get("workshops"))
            if any(_d(j).get("worker") is not None for j in _l(_d(w).get("job_list")))}
    # (0.118) and where the waiting job itself says so: most benches come without a job list, furnaces never come at all
    return out | {_int(_d(_d(o).get("jobs")).get("at_id")) for o in _l(s.get("orders")) if _d(_d(o).get("jobs")).get("at_busy") is True}


def left_alone(s: dict, memory, now: int) -> dict:
    """(0.118) {bench id: recipe} of the benches where a job of ours has stood OLD_DAYS and nobody is at any job there, and
    how many benches hold our jobs. `untaken_pct` counts every job in line: a bench takes one dwarf, so five orders at one
    bench read as four untaken however hard he works (game 7 and 8: 128 of 208 such jobs stood behind another)."""
    busy = _busy(s)
    # (0.118b) counted: those with a waiting job of ours (`at_id` names no other) or a dwarf at one; not another's busy bench
    ours = {str(o.get("id")) for o in _l(s.get("orders")) if _d(o).get("by_ai")}
    all_, left = {w.get("id") for w in _l(_d(s.get("order_desk")).get("workshops")) for j in _l(_d(w).get("job_list"))
                  if _d(j).get("worker") is not None and str(_d(j).get("order")) in ours}, {}
    for o in _l(s.get("orders")):
        j = _d(_d(o).get("jobs"))
        at = _int(j.get("at_id"))
        if not _d(o).get("by_ai") or at is None:
            continue
        all_.add(at)
        w = _d(_d(getattr(memory, "order_watch", None)).get(str(o.get("id"))))
        since = max(_int(w.get("since")) or 0, _int(w.get("worked")) or 0)
        if at not in busy and since and now - since >= OLD_DAYS * TICKS_PER_DAY:
            left.setdefault(at, str(o.get("recipe") or o.get("job")))
    return {"benches": len(all_), "left": left}


def note(s: dict, state: dict, memory, cfg: dict) -> None:
    if memory is None:
        return
    if not on(cfg):
        memory.ext.pop(BOOK, None)
        return
    n = hands(s)
    if not n or "orders" in _d(s.get("_errors")) or s.get("civ_alert") is True:
        b = _d(memory.ext.get(BOOK))                    # (0.118) not counted now: what was held stays held
        n = n or _int(b.get("n")) or 0
        if b:
            s[BOOK] = state[BOOK] = {"young": b.get("young") is True, "luxury_waits": _int(b.get("since")) is not None, "hands": n, "waiting": _int(b.get("wait_n")) or 0}
        return
    wait, now_, benched, old, behind = 0, abs_tick(s), 0, 0, 0
    busy = _busy(s)
    for o in _l(s.get("orders")):
        j = _d(_d(o).get("jobs"))
        if _d(o).get("by_ai"):
            free = max(0, (_int(j.get("n")) or 0) - (_int(j.get("working")) or 0) - (_int(j.get("suspended")) or 0))
            wait += free
            benched += _int(j.get("n")) or 0
            at = _int(_d(_d(getattr(memory, "order_watch", None)).get(str(o.get("id")))).get("since"))
            if free and at is not None and now_ - at >= OLD_DAYS * TICKS_PER_DAY:
                old += free
                behind += free if _int(j.get("at_id")) in busy else 0      # (0.118) in line behind a dwarf at work
    b, now, share = memory.ext.setdefault(BOOK, {}), abs_tick(s), wait / n
    b["wait_n"], b["n"] = wait, n
    since = _int(b.get("since"))
    if since is not None and since > now:
        since = b["since"] = None
    if since is None and wait >= MIN_JOBS and share > float(_d(cfg).get("orders_hands_from", 0.6)):
        since = b["since"] = now
    elif since is not None and share < float(_d(cfg).get("orders_hands_to", 0.3)) and now - since >= MIN_DAYS * TICKS_PER_DAY:
        since = b["since"] = None
    least = _int(_d(cfg).get("orders_trinkets_hands", CONFIG["orders_trinkets_hands"])) or 0
    young = b["young"] = n < (least if b.get("young", True) else least - 2)
    alone = left_alone(s, memory, now_)
    s[BOOK] = state[BOOK] = {"benches": alone["benches"], "left": len(alone["left"]), "left_at": sorted(set(alone["left"].values()))[:6],
                                  "young": young,"waiting": wait, "hands": n, "share": round(share, 2), "luxury_waits": since is not None,
                                  "untaken_pct": round(100 * old / benched, 1) if benched else 0.0,
                                  "behind_pct": round(100 * behind / benched, 1) if benched else 0.0}


def luxury(recipe) -> bool:
    from features.f_orders import LUXURY
    r = str(recipe or "")
    return r.endswith(LUXURY) or r in ("encrust_goods", "encrust_furniture", "cut_gems")


def level_waits(p, s: dict, cfg: dict) -> bool:
    """(0.118) Is this order the statues of a level that stands dug and has waited for them long enough?"""
    days = _int(_d(cfg).get("orders_level_statue_days", CONFIG["orders_level_statue_days"])) or 0
    if days <= 0 or p.rule != "furniture" or not str(p.action.get("recipe") or "").endswith("_statue"):
        return False
    return any((_int(_d(_d(x.get("furnish")).get("waiting")).get("Statue")) or 0) > 0 and (_int(_d(x.get("furnish")).get("days")) or 0) >= days
               for x in map(_d, _l(_d(s.get("projects")).get("open"))))


def hands_held(p, s: dict, memory, cfg: dict) -> str | None:
    d = _d(s.get(BOOK))
    if on(cfg) and d.get("young") is True and p.rule in TRINKETS and luxury(p.action.get("recipe")):
        return (f"{p.rule}: no {p.action.get('recipe')} order: {d.get('hands')} civilians can work, and the first beds, doors and "
                "barrels want them all")
    from planner_trade_wide import for_sale             # (goods made for a caravan's agreement, mugs too)
    if not on(cfg) or d.get("luxury_waits") is not True or not (luxury(p.action.get("recipe")) or for_sale(p)) \
            or level_waits(p, s, cfg):
        return None
    return (f"{p.rule}: no {p.action.get('recipe')} order: {d.get('waiting')} jobs wait at the benches and {d.get('hands')} civilians "
            "can work: beds, barrels and tools first")
