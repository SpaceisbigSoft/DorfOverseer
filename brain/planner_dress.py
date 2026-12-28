"""The metal a new soldier waits for (0.112, 3.2: dressed in 56 days).

tools/dress_ledger.py over the four forts' six years (0.109, 24 Dec): 81 to 93% of the 120,000 soldier-days without greaves
were places nothing was on order for; handed out and not worn, or lying free, were 3 to 10%. No iron, and why:

  ore     the vein rule waits for under 50 tiles of digging to be left, and a growing fort always has more (182 in B). About 600
          tiles of iron ore stood open in A and B: B mined it first in summer 255, after a year and a half mostly under 15 bars (16 days
          later the forge ran, half a year later 61 of 63 had greaves); A never, C once, F asked in its first year and was refused. `ore_wanted`: while
          the bars and the ore in store don't cover the bare places, a vein is mined whatever else waits.
  steel   makes pig iron of every iron bar over 6, and greaves ask for 10 (three pairs, 4 bars kept): `iron_held` keeps the
          bars the bare places need. Pig iron already made still becomes steel: that gives a bar more.
  batch   orders for limbs waited for three pieces' bars: one piece will do while none of its kind is on order.
  copper  limbs in copper waited for every shirt and helm to be there: not when no iron is left at all.
  uniform (0.118) a squad in leather goes over to metal once shirts and helms are there for all of it, and the pieces its men had
          been given counted for nothing. DF hands iron mail to a leather place: War-hold's seven (night of 26 Dec) had 16 shirts
          and 15 helms forged for them, days 171 to 298, before the first shield; the next one's eight stood so at the game's end.
          `core_metal`: the metal ones on their places, from the bridge.
`gear_metal_on` False: none of it.
"""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {
    "gear_metal_on": True,
    "gear_bolts_after_armour_on": True,     # no metal bolts while soldiers lack armour, but when nearly out
    "gear_ore_days": 14,           # days between two veins mined for bare soldiers
    "gear_ore_most": 30,           # tiles of ore at a time
    "gear_wood_shield_on": True,   # (0.118v) wooden shields for men in leather while no forge stands (planner_leather)
    "gear_iron_gone": 2,           # so much iron ore and bars, or less, is none
}
KINDS = ("body", "helms", "shields", "boots", "gloves", "pants")
BARS_AN_ORE = 4


def on(cfg) -> bool:
    return bool(_d(cfg).get("gear_on", True)) and _d(cfg).get("gear_metal_on", False) is True


def bare(s: dict) -> dict:
    """{kind: places with no piece given and none free}; {} when the army's gear wasn't read."""
    from planner_armoury import _bare, _gear
    g = _gear(s)
    return {k: max(0, n - free) for k, (n, free) in _bare(g).items() if k in KINDS or k == "weapons"} if g else {}


def core_metal(gear: dict, squad: dict, cfg) -> dict:
    """{"body": n, "helms": n}: the metal shirts and helms given to a squad's men; 0 when not read (an older bridge)."""
    row = _d(_d(gear.get("core_metal")).get(str(squad.get("id")))) if on(cfg) else {}
    return {k: max(0, _int(row.get(k)) or 0) for k in ("body", "helms")}


def bars_due(s: dict, cfg: dict) -> int:
    """The bars those places take."""
    cost = _d(cfg.get("gear_bars"))
    return sum(n * int(cost.get(k, 1) or 1) for k, n in bare(s).items())


def _bars(s: dict) -> dict:
    return {k: _int(v) or 0 for k, v in _d(_d(_d(s.get("military")).get("gear")).get("bars")).items()}


def _ore(s: dict, metal: str) -> int:
    rows = _d(_d(s.get("industry")).get("ore_stock_by")).values()
    return sum(_int(v.get("n")) or 0 for v in rows if isinstance(v, dict) and metal in _l(v.get("metals")))


def iron_held(s: dict, cfg: dict) -> int:
    """Iron bars that make no pig iron: the bare places', less what the other metals cover."""
    if not on(cfg):
        return 0
    b = _bars(s)
    return max(0, bars_due(s, cfg) - sum(v for k, v in b.items() if k != "IRON"))


def ore_wanted(s: dict, memory, cfg: dict, metals) -> tuple[str, int, str] | None:
    """(metal, tiles, why) of the vein bare soldiers wait for, whatever other digging waits; None: no need."""
    if not on(cfg) or memory is None or s.get("civ_alert") is True or not (_int(_d(s.get("labor")).get("miners")) or 0):
        return None
    from planner_core import player_rules
    # (copper is the second best: neither its ore nor its bars stand in for iron that can be had)
    need, have = bars_due(s, cfg), sum(v for k, v in _bars(s).items() if k != "COPPER" or "IRON" not in metals)
    if need < 1 or not player_rules(s)["make_gear"]:
        return None
    ore = {m: _ore(s, m) for m in ("IRON", "COPPER")}
    have += BARS_AN_ORE * (ore["IRON"] if "IRON" in metals else sum(ore.values()))
    metal = next((m for m in ("IRON", "COPPER") if m in metals), None)
    if have >= need or metal is None:
        return None
    for rule in ("gear_ore", "ore"):                     # (the industry's own vein serves as well)
        last = _int(_d(getattr(memory, "last_fired", None)).get(rule))
        if last is not None and 0 <= abs_tick(s) - last < int(cfg.get("gear_ore_days", 14)) * TICKS_PER_DAY:
            return None
    # not every tile leaves its ore: twice the tiles, ten at least
    n = min(int(cfg.get("gear_ore_most", 30)), max(10, 2 * math.ceil((need - have) / BARS_AN_ORE)))
    who = sum(bare(s).values())
    return metal, n, (f"{who} piece(s) of armour or arms are missing on the soldiers, {need} bars' worth, and the bars and ore in "
                      f"store make {have}")


def least(cfg: dict, row: dict, usual: int) -> int:
    """The fewest pieces an order may be for."""
    return 1 if on(cfg) and not (_int(row.get("order")) or 0) else usual


def iron_gone(s: dict, cfg: dict, ore: int) -> bool:
    """No iron in store: copper serves shirts and helms too, and the limbs don't wait for them. (Iron still in the rock takes
    weeks, and may lie where nobody gets at it: `ore_wanted` mines it meanwhile, and copper is better than a bare chest.)"""
    return on(cfg) and ore <= int(cfg.get("gear_iron_gone", 2)) and _bars(s).get("IRON", 0) <= int(cfg.get("gear_iron_gone", 2))


def bare_ore(s, ctx, proposals: list, notes: list) -> None:
    """(works) The vein, as a rule of its own: `ore` is an industry that waits in a crisis and for the digging."""
    from planner_core import Proposal, _has_shop, _traits, mining_plan
    cfg, b = ctx.cfg, _d(s.get("buildings"))
    if (not on(cfg) or {"industry", "military", "labor", "buildings"} & set(_d(s.get("_errors")))
            or not (_has_shop(b, "MetalsmithsForge") and _has_shop(b, "Smelter"))
            or any(p.action.get("type") == "mine_ore" and p.action.get("metal") != "GEM" for p in proposals)):
        return
    ores = {k: v for k, v in _d(_d(s.get("industry")).get("ores")).items() if isinstance(v, dict) and (_int(v.get("tiles")) or 0) > 0}
    mp = mining_plan(_traits(s) if isinstance(s.get("settings"), dict) else {}, cfg)
    got = ore_wanted(s, ctx.memory, cfg, ores) if mp["veins"] else None
    if got:
        metal, n, why = got
        proposals.append(Proposal("gear_ore", {"type": "mine_ore", "metal": metal, "count": min(n, int(mp["vein_tiles"]))},
                                  f"{why}; {ores[metal]['tiles']} tiles of {metal.lower()} ore uncovered: mine the vein", 4))


def rooms_ready(p: dict) -> list:
    """(0.118 q-ore) The shops of a level still being dug whose own rooms are dug (the bridge's early_shops)."""
    return [x for x in _l(_d(p.get("early")).get("ready")) if isinstance(x, str)]


def smelter_goes_on(s: dict, cfg: dict) -> bool:
    """(0.118 q-ore) A young fort without a farm digs nothing for metal: food first. But where the smelter stands and there is
    food and drink, burning and smelting cost a bench hand now and then. A Deep mine that found no soil (night of 26 Dec,
    004431) had furnaces and forge by day 244, 75 ore, 38 lignite and 36 logs in reach, 13 drinks a head, and its first
    charcoal on day 461, when it came to 20 dwarves: three guards without a shield all that time."""
    from planner_core import food_per_dwarf
    if cfg.get("industry_farmless_on") is not True or "stocks" in _d(s.get("_errors")):
        return False
    furnaces, drink = _d(_d(s.get("buildings")).get("furnaces")), _d(s.get("stocks")).get("drink")
    pop = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    return (bool(furnaces.get("Smelter") or furnaces.get("MagmaSmelter")) and isinstance(drink, (int, float))
            and drink >= cfg["urgent_drink_per_dwarf"] * 2 * pop and food_per_dwarf(s) >= cfg["found_food_per_dwarf"])
