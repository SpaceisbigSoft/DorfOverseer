"""(0.107.3) Where two rules ask for the same work (used by planner_select and order_check).

Six forts' first year, 23 Dec 2026:
  * one order for one need: "planned_parts" (buildingplan's list) and "furniture"
    (the levels' list) count the same beds, doors and tables, and both ordered
    them in the same cycle: 12 pairs of bed orders, 28 orders of one recipe in one
    tick. The second then sat 14 days and was cancelled as a copy.
  * goods to sell and trinkets hold no stone, wood or bars back from what the
    fort is waiting for: B, 2 Limestone 250: 9 boulders, 7 of them for crafts, so no
    mechanism, table or cabinet could be ordered ("14 claimed by open orders").
"""

from __future__ import annotations

from digest import _d

__all__ = ["one_order", "yields", "SALE"]

SALE = {"stone_crafts", "stone_mugs", "stone_ring", "stone_earring", "stone_amulet", "stone_bracelet",
        "wood_crafts", "metal_crafts", "metal_ring", "metal_earring", "metal_amulet", "metal_bracelet"}
FINE = SALE | {"stone_statue", "metal_statue"}      # asks that wait for these as before
COUNTS_ALL = {"planned_parts", "mechanism_stock"}   # their number holds the other rules' too
APART = {"mood", "mood_reserve", "mandate", "strategist"}


def yields(recipe, asked) -> bool:
    """An open order of `recipe` doesn't count against the input `asked` needs."""
    return str(recipe) in SALE and str(asked) not in FINE


def _family(recipe):
    from planner_building_stores import PLANNED_RECIPES
    return next((same for first, same in PLANNED_RECIPES.values() if recipe == first or recipe in same), None)


def one_order(p, allowed: list, cfg: dict) -> tuple[str | None, int]:
    """p, a building's part another rule already orders this cycle: joined to that
    order. (why p is held or None, pieces added to the order that went)."""
    from planner_upkeep import cfg_of
    a = _d(p.action)
    if a.get("type") != "work_order" or p.rule in APART or not cfg_of(cfg, "upkeep_one_order"):
        return None, 0
    n, same = a.get("amount"), _family(a.get("recipe"))
    if not same or not isinstance(n, int):
        return None, 0
    for q in allowed:
        b = _d(q.action)
        m = b.get("amount")
        if b.get("type") != "work_order" or b.get("recipe") not in same or q.rule in APART or not isinstance(m, int):
            continue
        one_need = bool({p.rule, q.rule} & COUNTS_ALL)
        if b["recipe"] != a["recipe"]:                       # in wood beside stone: only what is still short
            if not one_need:
                continue
            if n > m:
                p.action = dict(a, amount=n - m)
                return None, 0
            return f"{p.rule}: {q.rule} orders the same {m} this cycle ({b['recipe']})", 0
        if a.get("material") and b.get("material") and a["material"] != b["material"]:
            continue
        total = max(n, m) if one_need else n + m
        new = dict(b, amount=total)
        if a.get("material") and not b.get("material"):
            new["material"] = a["material"]                  # the fort's own stone for it
        q.action = new
        return f"{p.rule}: one order with {q.rule}'s this cycle ({total} {str(a['recipe']).replace('_', ' ')})", total - m
    return None, 0
