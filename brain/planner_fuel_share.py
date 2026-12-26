"""planner_fuel_share (0.117, 3.1/3.2): no more orders at the forge and the smelter than there is fuel for.

Every such job burns one charcoal or coke. The order check asked only whether any lay in store, and the smelting, steel, forge
and pick rules each took the whole store for their own. Game 7, new forts in winter 250: War-hold 5 fuel and 15 jobs on order,
Deep mine 3 and 18, Hermit hold 6 and 14. The jobs stood, 17 such orders were taken off after 30 to 116 days ("for want of hands" was
said of six), and in Deep mine the coke that makes 5 of 1 lost its last fuel to them: 13 to 17 lignite lay there and the fuel stood at 0.

Under `orders_fuel_share_below` fuel, until `orders_fuel_share_until`: a new order gets what the AI's open ones leave, cut to
that or held. Coke is never held (order_feasible wants one fuel for it). A weapon for a bare soldier, the first pick, a chain,
an anvil and the last bolts wait for coke and for one another only. Not where magma heats the shop.
`orders_fuel_share_on` False: as before."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

BOOK = "fuel_share"
CONFIG = {"orders_fuel_share_on": True, "orders_fuel_share_below": 20, "orders_fuel_share_until": 30}
COKE = frozenset(("coke_bituminous", "coke_lignite"))
ALWAYS = frozenset(("metal_chain", "metal_anvil"))


def _share_c(cfg, k):
    return _d(cfg).get(k, CONFIG[k])


def burns(recipe, s: dict, cfg: dict, material=None) -> int:
    """The fuel one job takes: one unless a magma shop of its kind stands, and one more for the carbon in pig iron and in steel."""
    from order_check import FUEL_SHOPS, order_needs
    n = order_needs(recipe, {"material": material}, cfg)
    if not n["fuel"]:
        return 0
    b = _d(s.get("buildings"))
    magma = FUEL_SHOPS.get(n["shop"] or "")
    heat = not (magma and (_int({**_d(b.get("workshops")), **_d(b.get("furnaces"))}.get(magma)) or 0) > 0)
    return int(heat) + (recipe in ("pig_iron", "steel"))


def _jobs_left(o: dict, s: dict, cfg: dict) -> int:
    """The pieces an open order can still make with the bars there are: without a bar it burns nothing. (Fort C, spring 254:
    11 shields on order and no iron. Their claim held the smelting of the very ore they waited for until they were taken off.)"""
    from order_check import _gross, order_needs
    r, left = o.get("recipe"), max(0, _int(o.get("amount_left")) or 0)
    if r == "smelt_ore" and not _int(_d(o.get("jobs")).get("working")):          # (no ore of it left: the same)
        by, ore = _d(s.get("industry")).get("ore_stock_by"), str(o.get("material") or "").split(":")[-1]
        return min(left, _int(_d(_d(by).get(ore)).get("n")) or 0) if ore and by is not None else left
    need = ("bars:IRON", 1) if r in ("pig_iron", "steel") else order_needs(r, {"material": o.get("material")}, cfg)["input"]
    if not need or not str(need[0]).startswith("bars") or _int(_d(o.get("jobs")).get("working")):
        return left
    have = _gross(need[0], s)
    if have is not None and r == "steel":                                        # (a bar of each)
        have = min(have, _int(_d(_d(s.get("military")).get("gear")).get("pig_iron")) or 0)
    return left if have is None else min(left, have // max(1, need[1]))


def claimed(s: dict, cfg: dict, extra=(), only=None, exclude_id=None) -> int:
    """The fuel the AI's open orders (and this cycle's, `extra`) will still take; only: of these recipes."""
    n = 0
    for o in _l(s.get("orders")):
        if (isinstance(o, dict) and o.get("by_ai") and o.get("id") != exclude_id and (only is None or o.get("recipe") in only)):
            each = burns(o.get("recipe"), s, cfg, o.get("material"))
            n += each and each * _jobs_left(o, s, cfg)
    for a in extra:
        if only is None or a.get("recipe") in only:
            n += burns(a.get("recipe"), s, cfg, a.get("material")) * max(0, _int(a.get("amount")) or 0)
    return n


def scarce(s: dict, memory, cfg: dict) -> bool:
    fuel, ext = _int(_d(s.get("supplies")).get("fuel")), getattr(memory, "ext", None)
    if _share_c(cfg, "orders_fuel_share_on") is not True or fuel is None:
        return False
    was = isinstance(ext, dict) and ext.get(BOOK) is True
    low = fuel < int(_share_c(cfg, "orders_fuel_share_until" if was else "orders_fuel_share_below"))
    if isinstance(ext, dict) and low != was:
        ext[BOOK] = low
    return low


def _first(recipe, s: dict, memory, cfg: dict) -> frozenset:
    """The recipes that go before the rest, if this is one of them; empty: it is not."""
    from planner_bolts import BOLT_RECIPES, bolts_low
    from planner_gear_now import bare_kinds
    first = ALWAYS | bare_kinds(s, cfg)
    if _d(s.get("labor")).get("picks") == 0:
        first |= {"metal_pick"}
    if memory is not None and bolts_low(s, memory, cfg):
        first |= set(BOLT_RECIPES)
    return frozenset(first) if recipe in first else frozenset()


def share_held(p, s: dict, memory, cfg: dict, extra=()) -> str | None:
    """The order gate: why this order waits for fuel; cuts its amount to the fuel nobody has claimed."""
    a = p.action
    r = str(a.get("recipe"))
    each = burns(r, s, cfg, a.get("material"))
    if r in COKE or not each or not scarce(s, memory, cfg):
        return None
    fuel, first = _int(_d(s.get("supplies")).get("fuel")), _first(r, s, memory, cfg)
    taken = claimed(s, cfg, extra, COKE | first if first else None)
    free = (fuel - taken) // each
    if free < 1:
        return (f"{p.rule}: no {r} order: {fuel} charcoal or coke in store and {taken} job(s) on order that burn one each"
                + (f"; it takes {each} a piece" if each > 1 else ""))
    if (_int(a.get("amount")) or 0) > free:
        p.action = dict(a, amount=free)
    return None
