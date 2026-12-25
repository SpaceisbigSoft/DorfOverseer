"""No more luxury than there are hands (0.110, 3.3 first part).

run200, 24 Dec: 31 civilians held nearly every trade of a fort of 105, and of 645 cancelled orders 331 had a job waiting at a
bench. Every craft, statue and ring ordered then stands before a bed or a barrel in some dwarf's day.

The jobs of the AI's orders that wait at a bench with nobody on them are counted against the grown civilians. Over
`orders_hands_from` of them (and at least MIN_JOBS) no new luxury is ordered (crafts, jewellery, statues, gems: what
orders_first never hurries), until they are under `orders_hands_to` and MIN_DAYS are over. Never a mood's, a noble's or a
mandate's order (exempt in the order check), nor anything the fort lives by.
`orders_hands_on` False: ordered as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "order_hands"
CONFIG = {"orders_hands_on": True, "orders_hands_from": 0.6, "orders_hands_to": 0.3}
MIN_JOBS, MIN_DAYS = 8, 3
OLD_DAYS = 5                    # the plan's measure: jobs untaken so long, of all at the benches


def on(cfg) -> bool:
    return _d(cfg).get("orders_hands_on", True) is not False


def hands(s: dict) -> int | None:
    """Grown civilians fit for work (the miners' section counts them too)."""
    n = _int(_d(s.get("dwarves")).get("work_capable"))
    return n if n is not None else _int(_d(s.get("labor")).get("adults"))


def note(s: dict, state: dict, memory, cfg: dict) -> None:
    if memory is None:
        return
    if not on(cfg):
        memory.ext.pop(BOOK, None)
        return
    n = hands(s)
    if not n or "orders" in _d(s.get("_errors")) or s.get("civ_alert") is True:
        return
    wait, now_, benched, old = 0, abs_tick(s), 0, 0
    for o in _l(s.get("orders")):
        j = _d(_d(o).get("jobs"))
        if _d(o).get("by_ai"):
            free = max(0, (_int(j.get("n")) or 0) - (_int(j.get("working")) or 0) - (_int(j.get("suspended")) or 0))
            wait += free
            benched += _int(j.get("n")) or 0
            at = _int(_d(_d(getattr(memory, "order_watch", None)).get(str(o.get("id")))).get("since"))
            if free and at is not None and now_ - at >= OLD_DAYS * TICKS_PER_DAY:
                old += free
    b, now, share = memory.ext.setdefault(BOOK, {}), abs_tick(s), wait / n
    since = _int(b.get("since"))
    if since is not None and since > now:
        since = b["since"] = None
    if since is None and wait >= MIN_JOBS and share > float(_d(cfg).get("orders_hands_from", 0.6)):
        since = b["since"] = now
    elif since is not None and share < float(_d(cfg).get("orders_hands_to", 0.3)) and now - since >= MIN_DAYS * TICKS_PER_DAY:
        since = b["since"] = None
    s[BOOK] = state[BOOK] = {"waiting": wait, "hands": n, "share": round(share, 2), "luxury_waits": since is not None,
                                  "untaken_pct": round(100 * old / benched, 1) if benched else 0.0}


def luxury(recipe) -> bool:
    from features.f_orders import LUXURY
    r = str(recipe or "")
    return r.endswith(LUXURY) or r in ("encrust_goods", "encrust_furniture", "cut_gems")


def hands_held(p, s: dict, memory, cfg: dict) -> str | None:
    d = _d(s.get(BOOK))
    from planner_trade_wide import for_sale             # (goods made for a caravan's agreement, mugs too)
    if not on(cfg) or d.get("luxury_waits") is not True or not (luxury(p.action.get("recipe")) or for_sale(p)):
        return None
    return (f"{p.rule}: no {p.action.get('recipe')} order: {d.get('waiting')} jobs wait at the benches and {d.get('hands')} civilians "
            "can work: beds, barrels and tools first")
