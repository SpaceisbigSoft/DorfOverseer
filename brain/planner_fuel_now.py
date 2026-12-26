"""planner_fuel_now (0.109.4): with the fuel all but gone, the charcoal and coke jobs go before other work.

Fort B, night of 24 Dec (0.109.0), days 1165-1245 of its journal: fuel 0 or 1, "no metal_battle_axe order: no
charcoal or coke" with soldiers bare, 170-190 logs in store. The rule had acted: three charcoal orders of 10 in a row,
but DF puts one job of a kind at a bench and each waited for somebody free: about three days a piece, a month an
order. orders_first never saw it: its five days count anew with every piece. A coke order of 1 stood 28 days,
was cancelled as stuck, and held back for 28 more; asked for all the same at fuel 1, it kept charcoal off (day 1216).

- fuel under `orders_fuel_below`, until `orders_fuel_until`: such a job goes first after `orders_fuel_days` with nobody
  at it, in a place of its own (features/f_orders.first_rule, beside the bare soldiers' weapons).
- a coke order select() or the order gate will hold keeps no charcoal off (coke_waits)."""

from __future__ import annotations

from digest import _d
from util import int_or_none as _int

__all__ = ["CONFIG", "fuel_kinds", "coke_waits"]

CONFIG = {
    "orders_fuel_on": True,
    "orders_fuel_below": 5,
    "orders_fuel_until": 10,
    "orders_fuel_days": 1,
}
KINDS = frozenset(("make_charcoal", "coke_bituminous", "coke_lignite"))


def fuel_kinds(s: dict, memory, cfg: dict) -> frozenset:
    """The recipes that make fuel, while it is all but gone. Empty: enough, off, not read, or magma does the work."""
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    fuel, furn = _int(_d(s.get("supplies")).get("fuel")), _d(_d(s.get("buildings")).get("furnaces"))
    if c["orders_fuel_on"] is not True or fuel is None or furn.get("MagmaSmelter"):
        return frozenset()
    ext = getattr(memory, "ext", None)
    was = isinstance(ext, dict) and _d(ext.get("fuel_now")).get("low") is True
    low = fuel < c["orders_fuel_until" if was else "orders_fuel_below"]
    if isinstance(ext, dict) and low != was:
        ext["fuel_now"] = {"low": low}
    return KINDS if low else frozenset()


def coke_waits(p, s: dict, memory, cfg: dict) -> bool:
    """select() holds this coke order back for an earlier one cancelled as stuck."""
    if cfg.get("orders_fuel_on", True) is not True or memory is None:
        return False
    from order_check import hold_lifted
    from planner_core import TICKS_PER_DAY, abs_tick, stuck_hold_days
    sc = _d(_d(getattr(memory, "stuck_cancelled", None)).get(p.action.get("recipe")))
    at = _int(sc.get("tick"))
    now = abs_tick(s)
    if at is None or not 0 <= now - at < stuck_hold_days(sc, cfg) * TICKS_PER_DAY:
        # (0.117) its 28 days over, the order gate's own hold runs to 56: with the last fuel kept for the coke, neither coke nor
        # charcoal nor bar was made for those 28 (tests/test_117b_economy_fuel.py). Asked of a copy: the gate cuts amounts
        from order_check import order_gate
        from planner_core import Proposal
        return order_gate(Proposal(p.rule, dict(p.action), p.reason, p.priority), s, memory, cfg, now) is not None
    return int(sc.get("n") or 1) >= 2 or not hold_lifted(p, s, memory, cfg)
