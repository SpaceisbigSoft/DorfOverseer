"""(0.111 magma, 8.5) Glass and obsidian, on the maps that hold them.

Glass. The rule before began only with a fifth of the dwarves idle AND few goods to sell, so a sand map could go years
without a furnace, and with it without raw glass for a mood, a vial for a soldier or a window. Now each use asks for
itself, the first that is short first:
  vials     soldiers without a flask and no leather to spare: the sand for them (planner_army orders the vials)
  raw       the raw green glass kept for moods: the sand (planner_moods orders the glass)
  windows   a fort whose halls take windows (Grandeur): a few lying ready (the hall places free ones only)
  crafts    idle hands and few goods to sell, as before
The chain is the old one, a step a cycle: furnace, sand zone, fuel, bags of sand, goods. A magma glass furnace burns no
fuel. No sand on the map: nothing.

Obsidian is kept by DF as an "economic" stone, so no mason or crafter touches it until it is allowed; it is worth three
times other rock. A pile of it dug up: allowed, and crafts to sell are made of it by name. Casting it (water on magma)
is not here: that moves both.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, Proposal, _has_shop, _traits, queued, stone_short, young_fort
from util import int_or_none as _int

CONFIG = {
    "glass_uses_on": True,             # glass made for what the fort lacks, not for idle hands alone
    "glass_windows_ready": 3,          # windows lying free, where halls take them
    "glass_uses_min_citizens": 25,
    "obsidian_on": True,               # obsidian allowed to the crafters, and crafts made of it
    "obsidian_min": 12,                # boulders of it before the first is used
    "obsidian_cooldown_ticks": 7 * 1200,
}
for _k, _v in CONFIG.items():
    PLANNER_CONFIG.setdefault(_k, _v)

__all__ = ["CONFIG", "on", "uses", "rule", "obsidian"]
CHAIN = ("collect_sand", "glass_crafts", "glass_window", "glass_vial", "raw_green_glass", "make_charcoal")


def on(cfg) -> bool:
    return _d(cfg).get("glass_uses_on", True) is True


def _citizens(s) -> int:
    dw = _d(s.get("dwarves"))
    return _int(dw.get("citizens")) or _int(dw.get("adults")) or 0


def goods_short(s) -> bool:
    return (_int(_d(s.get("trade")).get("goods")) or 0) < max(10, _citizens(s) * 2)


def _idle(s) -> float:
    dw = _d(s.get("dwarves"))
    return (_int(dw.get("idle_adults")) or 0) / max(1, _int(dw.get("adults")) or 1)


def uses(s: dict, cfg: dict) -> list:
    """[(use, how many, why)] of glass short now, the most needed first. What the report does not say is no use."""
    out = []
    grown = _citizens(s) >= int(cfg.get("glass_uses_min_citizens", 25))
    sup, stocks = _d(s.get("supplies")), _d(s.get("stocks"))
    g = _d(_d(s.get("military")).get("gear"))
    if grown and _int(g.get("flask_places")) is not None and "error" not in g:
        short = g["flask_places"] - (_int(g.get("flasks_assigned")) or 0) - (_int(g.get("flasks_free")) or 0)
        from planner_mood_kit import kit_want
        spare = (_int(stocks.get("leather")) or 0) - kit_want(s, cfg, "leather", int(cfg.get("reserve_leather") or 0))
        if short > 0 and (spare <= 0 or not _has_shop(s.get("buildings") or {}, "Leatherworks")):
            out.append(("vials", short, f"{short} soldier(s) without a flask and no leather to spare"))
    raw = _int(sup.get("green_glass"))
    if grown and raw is not None:
        from planner_mood_kit import kit_want
        want = kit_want(s, cfg, "green_glass", int(cfg.get("reserve_green_glass") or 0))
        if raw < want:
            out.append(("raw", want - raw, f"{raw} raw green glass of the {want} kept for strange moods"))
    free = _int(sup.get("windows_free"))
    want = int(cfg.get("glass_windows_ready", 3))
    if grown and free is not None and free < want and (_traits(s).get("grandeur", 0) or 0) >= cfg["hall_windows_grandeur"]:
        out.append(("windows", want - free, f"{free} window(s) lie ready for the halls ({want} wanted)"))
    if (_idle(s) >= cfg["idle_share"] or stone_short(s, 10)) and goods_short(s):
        out.append(("crafts", 5, f"{round(100 * _idle(s))}% of the dwarves are idle and there are only "
                                 f"{_int(_d(s.get('trade')).get('goods')) or 0} crafts to sell"))
    return out


def rule(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """One step of the glass chain, for the first use that is short."""
    from planner_industry_stone import _workshops_busy
    sup = _d(s.get("supplies"))
    layers, zones = _l(sup.get("sand_layers")), _int(sup.get("sand_zones")) or 0
    if (not layers and not zones) or young_fort(s, cfg) or any(queued(s, {r}) for r in CHAIN):
        return
    want = uses(s, cfg)
    if not want:
        return
    b = s["buildings"]
    why = want[0][2]
    fuel, bags = _int(sup.get("fuel")) or 0, _int(sup.get("sand_bags")) or 0
    magma = bool(_d(b.get("furnaces")).get("MagmaGlassFurnace"))       # (it burns no fuel)
    need = 0 if magma else int(cfg["glass_fuel_min"])

    def ask(action, words, order=False):
        proposals.append(Proposal("glass", action, words, 6, order))

    if not _has_shop(b, "GlassFurnace"):
        open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
        if not _workshops_busy(open_):
            shops = ["GlassFurnace"] + (["WoodFurnace"] if not _has_shop(b, "WoodFurnace") and fuel < 5 else [])
            ask({"type": "start_project", "kind": "workshops", "shops": shops},
                f"the fort has sand ({', '.join(map(str, layers[:2])) or 'a sand zone'}) and {why}: build "
                f"{' and '.join(shops)} for glass")
        return
    if zones == 0:
        ask({"type": "sand_zone"}, f"{why}; glass is made from sand: a sand collection zone where the dwarves can fill bags")
        return
    if fuel < need:
        wood = _int(_d(s.get("stocks")).get("wood")) or 0
        if _has_shop(b, "WoodFurnace") and wood >= 20:
            ask({"type": "work_order", "recipe": "make_charcoal", "amount": 3},
                f"{why}; the glass furnace burns fuel and the fort has {fuel}: make charcoal ({wood} logs)", True)
        else:
            notes.append(f"glass waits for fuel ({fuel} coal; charcoal needs a wood furnace and 20 logs)")
        return
    if bags < cfg["glass_sand_bags"]:
        empty = _int(sup.get("empty_bags")) or 0
        if empty:
            n = min(cfg["glass_sand_bags"] - bags, empty)
            ask({"type": "work_order", "recipe": "collect_sand", "amount": n},
                f"{why}; glass is made from bags of sand ({bags} filled): fill {n} at the glass furnace", True)
        else:
            notes.append("glass waits for an empty bag to fill with sand")
        return
    # the sand and the fuel lie ready: the vials and the raw glass are ordered by the rules that count them; what is
    # left over their sand goes into windows, then crafts
    kept = sum(n for use, n, _w in want if use in ("vials", "raw"))
    for use, n, words in want:
        if use not in ("windows", "crafts"):
            continue
        n = min(n, bags - kept, 5 if magma else fuel, 5)
        if n > 0:
            recipe = "glass_window" if use == "windows" else "glass_crafts"
            ask({"type": "work_order", "recipe": recipe, "amount": n},
                f"{words}: make {n} {'windows' if use == 'windows' else 'crafts'} of green glass", True)
        return


def obsidian(s: dict, cfg: dict, proposals: list) -> None:
    """Obsidian in the piles: allowed to the crafters, then crafts to sell made of it."""
    if _d(cfg).get("obsidian_on", True) is not True or young_fort(s, cfg):
        return
    least = int(cfg.get("obsidian_min", 12))
    kept = _int(_d(_d(_d(s.get("stone_use")).get("economic")).get("OBSIDIAN")).get("n")) or 0
    if kept >= least:
        proposals.append(Proposal("obsidian", {"type": "allow_stone", "stone": "OBSIDIAN"},
                                  f"{kept} boulders of obsidian lie unused, kept by the game as \"economic\": let the "
                                  "crafters have it (worth three times other rock)", 6))
        return
    free = next((_int(x.get("count")) or 0 for x in _l(s.get("stone_types"))
                 if isinstance(x, dict) and x.get("token") == "INORGANIC:OBSIDIAN"), 0)
    if free < least or not goods_short(s) or not _has_shop(s.get("buildings") or {}, "Craftsdwarfs") \
            or queued(s, {"stone_crafts"}):
        return
    n = min(5, free - least + 1)
    proposals.append(Proposal("obsidian", {"type": "work_order", "recipe": "stone_crafts", "amount": n,
                                           "material": "INORGANIC:OBSIDIAN"},
                              f"{free} boulders of obsidian and few goods to sell: make {n} crafts of it", 6, True))
