"""Keep an exposed ore wall when the fort can spare its metal."""

from __future__ import annotations

from math import isfinite

from digest import _d, _l
from masterplan import underground_only
from planner_capacity import weapon_bars
from planner_core import Proposal, mining_plan
from planner_ore_budget import _stores
from wonder import value as wonder_value


CONFIG = {"ore_monument_on": True}


def offer(s, ctx, proposals, notes):
    if not ctx.cfg.get("ore_monument_on", CONFIG["ore_monument_on"]):
        return
    row = _d(s.get("ore_monument"))
    if row.get("enabled") is False:
        proposals.append(Proposal("ore_monument_mode", {"type": "ore_monument_mode", "on": True}, "allow ore monuments", 8))
        return
    if row.get("eligible") is not True or (row.get("active") and row.get("remaining_unsmoothed") is not True):
        return
    grandeur = ctx.traits.get("grandeur")
    if type(grandeur) not in (int, float) or not isfinite(grandeur) or wonder_value(ctx.traits) < 40:
        return
    if grandeur < (20 if underground_only(ctx.traits) else 40):
        return
    from game_speed import danger
    if danger(s, ctx.memory):
        return
    candidate = _d(row.get("candidate"))
    tiles, products = _l(candidate.get("tiles")), _l(row.get("metals"))
    if type(candidate.get("inorganic")) is not int or candidate["inorganic"] < 0 or not 4 <= len(tiles) <= 12:
        return
    if not products or any(not isinstance(metal, str) or not metal for metal in products):
        return
    positions = []
    for tile in tiles:
        pos = tuple(_d(tile).get(k) for k in ("x", "y", "z"))
        if any(type(n) is not int or n < 0 for n in pos):
            return
        positions.append(pos)
    if len(set(positions)) != len(positions) or len({p[2] for p in positions}) != 1:
        return
    gear = _d(_d(s.get("military")).get("gear"))
    soldiers = _d(s.get("dwarves")).get("in_squads")
    if _stores(s) is None or type(soldiers) is not int or soldiers < 0 or type(gear.get("forges")) is not int or gear["forges"] <= 0:
        return
    floor = max(10, 2 * soldiers, mining_plan(ctx.traits, ctx.cfg)["bars_below"])
    if weapon_bars(s) < floor:
        return
    by_metal = _d(gear.get("all_bars"))
    if any(type(by_metal.get(m)) is not int or by_metal[m] < floor for m in products):
        return
    for p in proposals:
        a = p.action
        if a.get("type") == "mine_ore" and (p.rule == "gear_ore" or a.get("urgent") is True or a.get("reserve") is True):
            return
    action = {"type": "preserve_ore_monument", "candidate": {"inorganic": candidate["inorganic"], "tiles": tiles}, "bar_floor": floor}
    proposals.append(Proposal("preserve_ore_monument", action, "finish the exposed vein beside the working hall", 9))


def off(s, ctx, proposals, notes):
    if _d(s.get("ore_monument")).get("enabled") is True:
        proposals.append(Proposal("ore_monument_mode", {"type": "ore_monument_mode", "on": False}, "release the ore monument reserve", 4))
