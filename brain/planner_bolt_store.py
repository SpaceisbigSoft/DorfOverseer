"""Size the siege store and order its bolts after the squads have been served.

The bridge must certify military.gear.bolt_store before this rule orders.
Its units count covers protected, unloaded bolts included in gear.bolts.
Those stacks must be absent from bolts_free and both squad ammo entries.
Its throwers count covers standing AI bolt throwers from siege.engines,
whether loaded or empty.
"""

from __future__ import annotations

CONFIG = {
    "gear_bolt_store_on": True,
    "gear_bolt_store_thrower": 100,
    "gear_bolt_store_first_citizens": 30,
    "gear_bolt_store_first_bolts": 25,
    "gear_bolt_store_full_citizens": 100,
    "gear_bolt_store_full_bolts": 500,
    "gear_bolt_store_high_trait": 50,
    "gear_bolt_store_low_militarism": -50,
    "gear_bolt_store_high_scale": 1.5,
    "gear_bolt_store_low_scale": 0.5,
    "gear_bolt_store_refill_pct": 80,
}


def held(g: dict) -> int:
    """The stock already protected, even while orders for it are off."""
    from digest import _d
    from util import int_or_none as _int
    return max(0, _int(_d(g.get("bolt_store")).get("units")) or 0)


def available(g: dict) -> int:
    from util import int_or_none as _int
    return max(0, (_int(g.get("bolts")) or 0) - held(g))


def wanted(citizens: int, ranged: bool, throwers: int, traits: dict, cfg: dict) -> int:
    engines = throwers * int(cfg["gear_bolt_store_thrower"])
    first = int(cfg["gear_bolt_store_first_citizens"])
    if citizens < first or not (ranged or throwers):
        return engines
    full = int(cfg["gear_bolt_store_full_citizens"])
    growth = min(1, (citizens - first) / max(1, full - first))
    start, end = cfg["gear_bolt_store_first_bolts"], cfg["gear_bolt_store_full_bolts"]
    militarism, fortification = traits.get("militarism") or 0, traits.get("fortification") or 0
    scale = 1
    if max(militarism, fortification) >= cfg["gear_bolt_store_high_trait"]:
        scale = cfg["gear_bolt_store_high_scale"]
    elif militarism <= cfg["gear_bolt_store_low_militarism"]:
        scale = cfg["gear_bolt_store_low_scale"]
    return engines + round((start + (end - start) * growth) * scale)


def _crisis(s: dict, cfg: dict) -> bool:
    from planner_core import food_per_dwarf, held_off_threats
    from planner_farms import drink_known_short
    from planner_siege_watch import invaders
    return bool(s.get("civ_alert") is True or invaders(s) or held_off_threats(s)
                or drink_known_short(s, cfg) or food_per_dwarf(s) < cfg["found_food_per_dwarf"])


def _materials(s: dict, g: dict, cfg: dict, memory):
    from digest import _d
    from planner_bolt_supply import _bones
    from planner_bolts import _n, bars_first, wood_lots, wood_rich
    from planner_bow_dose import stock_lots
    from planner_core import GEAR_METALS, _has_shop

    buildings = _d(s.get("buildings"))
    most = int(cfg.get("bolts_order_max", 10))
    arms_wait = int(g.get("weapon_gaps") or 0) > 0 or int(g.get("armed") or 0) < int(g.get("soldiers") or 0)
    if g.get("forges") and not arms_wait and not bars_first(s, cfg):
        bars, keep = _d(g.get("bars")), int(cfg["bolt_bars_keep"])
        metal = next((m for m in GEAR_METALS if (bars.get(m) or 0) > keep), None)
        if metal:
            yield "metal_bolts", min(most, int(bars[metal]) - keep), {"material": f"INORGANIC:{metal}"}
    if _has_shop(buildings, "Craftsdwarfs"):
        yield "bone_bolts", min(_bones(s, cfg), int(cfg.get("gear_bolt_bone_max", 20))), {}
    wood = int(_d(s.get("stocks")).get("wood") or 0)
    if _has_shop(buildings, "Bowyers") and wood_rich(s, memory, cfg, wood):
        end = int(_n(cfg, "bolts_wood_rich_end"))
        lots = stock_lots(cfg, wood, end)
        if lots is None:
            lots = wood_lots(memory, cfg, share=float(_n(cfg, "bolts_wood_rich_share")), store=True)
        keep = max(end, int(cfg.get("bolt_wood_keep", 10)))
        yield "wooden_bolts", min(most, lots, wood - keep), {}


def rule(s: dict, cfg: dict, proposals: list, memory, *, engines_only: bool = False) -> None:
    from digest import _d, _l
    from planner_bolt_supply import per_lot
    from planner_bolts import BOLT_RECIPES, bolt_orders, bolts_held, bolts_low
    from planner_core import Proposal, is_ranged
    from util import int_or_none as _int

    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return
    enabled = cfg.get("gear_bolt_store_on", True)
    if not enabled:
        ext.pop("bolt_store_fill", None)

    mil = _d(s.get("military"))
    g = _d(mil.get("gear"))
    store = _d(g.get("bolt_store"))
    units, throwers, total = (_int(store.get("units")), _int(store.get("throwers")), _int(g.get("bolts")))
    if units is None or throwers is None or total is None or not 0 <= units <= total or throwers < 0:
        return
    if {"military", "orders"} & _d(s.get("_errors")).keys():
        return
    ranged = any(isinstance(q, dict) and (_int(q.get("members")) or 0) > 0 and is_ranged(q)
                 for q in _l(mil.get("squads")))
    if engines_only and ranged:
        return
    citizens = _int(_d(s.get("dwarves")).get("total")) or 0
    want = wanted(citizens, ranged, throwers, _d(_d(s.get("settings")).get("traits")), cfg) if enabled else 0
    acknowledged = _int(store.get("want"))
    if acknowledged is not None and acknowledged != want:
        if not any(p.action.get("type") == "bolt_store" for p in proposals):
            proposals.append(Proposal("bolt_store", {"type": "bolt_store", "want": want},
                                      f"keep up to {want} bolts in the siege store", 6))
        return
    if not enabled:
        return
    if units >= want:
        ext.pop("bolt_store_fill", None)
        return
    if 100 * units < want * cfg["gear_bolt_store_refill_pct"]:
        ext["bolt_store_fill"] = True
    if ext.get("bolt_store_fill") is not True or any(p.action.get("recipe") in BOLT_RECIPES for p in proposals):
        return
    # Finished stacks may still be waiting for the store's next look.
    gap = want - units - max(0, _int(g.get("bolts_free")) or 0)
    if gap <= 0:
        return
    moving, stalled = bolt_orders(s, memory, cfg)
    if moving or stalled or (_crisis(s, cfg) and not bolts_low(s, memory, cfg)):
        return

    for recipe, lots, extra in _materials(s, g, cfg, memory):
        amount = min(lots, -(-gap // per_lot(recipe)))
        if amount <= 0:
            continue
        action = {"type": "work_order", "recipe": recipe, "amount": amount, **extra}
        if recipe == "wooden_bolts":
            action["bolt_store"] = True
        if not bolts_held(recipe, action, s, memory, cfg):
            proposals.append(Proposal("bolt_store", action, f"{units} of {want} siege bolts stored: "
                                      f"make {amount} lot(s) of {recipe.replace('_', ' ')}", 6, True))
            return
