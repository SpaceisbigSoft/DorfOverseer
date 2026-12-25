"""(0.110, 9.3) Crafts the fort never tried: porcelain, toys, dyed cloth.

run200 had 112 boulders of kaolinite and two kilns that stood idle for years, 42 plants that mill
to dye, and children without a toy. Small batches, one order a kind at a time, never beside a
shortage: porcelain only with fuel over what the smelters keep. Potash is in planner_potash, bees in
planner_bees. (0.111) crafts_hands_on: none of them while no hand is free, or while the luxury
orders wait for hands (planner_order_hands).

(0.112) Porcelain had nothing to be made of where it was first tried: short of building stone, three forts of
four let the masons have their kaolinite (24 Dec) and never took it back: 112 boulders, then one. Other spare
stone goes first now, and kaolinite is kept for the kiln again once there is stone enough (crafts_kaolin_on).

Switches: crafts_kaolin_on, crafts_porcelain_on, crafts_toys_on, crafts_dyes_on. State: memory.ext["crafts"] =
{kind: the tick last ordered}.
"""

from __future__ import annotations

from digest import _d
from planner_core import Proposal, RECIPE_SHOPS, TICKS_PER_DAY, WOOD_ELSEWHERE, _has_shop, abs_tick, queued, young_fort

RECIPE_SHOPS.update({"clay_statue": "Kiln", "clay_pot": "Kiln", "dye_cloth": "Dyers"})
WOOD_ELSEWHERE["wooden_toy"] = "Craftsdwarfs"

CONFIG = {
    "crafts_hands_on": True,           # (0.111) only with a grown dwarf idle and no luxury held back
    "crafts_porcelain_on": True,
    "crafts_porcelain_fuel": 25,       # fuel in store before the kiln fires for show
    "crafts_porcelain_batch": 3,
    "crafts_porcelain_days": 28,
    "crafts_porcelain_max": 20,        # pieces of porcelain in the fort, then no more
    "crafts_kaolin_on": True,
    "crafts_kaolin_stone": 3,          # times "stone_low" of other building stone before kaolinite is kept again
    "crafts_toys_on": True,
    "crafts_toys_days": 84,
    "crafts_dyes_on": True,
    "crafts_dyes_days": 28,
    "crafts_dyes_bags": 5,             # under this many empty bags ...
    "crafts_dyes_soon": 7,             # ... dye every week: run200 had 29 of 50 bags full of powders, and no flour milled
}
KIND_OF = {"clay_statue": "porcelain", "clay_pot": "porcelain", "wooden_toy": "toys", "dye_cloth": "dyes"}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _n(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def _due(memory, kind: str, now: int, days) -> bool:
    t = _d(_d(getattr(memory, "ext", None)).get("crafts")).get(kind)
    return not isinstance(t, int) or not 0 <= now - t < days * TICKS_PER_DAY


def hands_free(s: dict, cfg: dict) -> bool:
    """A free hand for a craft nobody needs (True when the report doesn't say, or the switch is off)."""
    if not conf(cfg, "crafts_hands_on"):
        return True
    idle = _d(s.get("dwarves")).get("idle_free")
    return _d(s.get("order_hands")).get("luxury_waits") is not True and (not isinstance(idle, int) or idle >= 1)


def last_to_the_masons(free: list, cfg: dict) -> list:
    """The spare stones the masons may be given ((boulders, name), the most first): kaolinite when no other is left."""
    if not conf(cfg, "crafts_kaolin_on") or not conf(cfg, "crafts_porcelain_on"):
        return free
    return sorted(free, key=lambda x: x[1] == "KAOLINITE")


def kaolin_back(s: dict, cfg: dict, w: dict, proposals: list) -> None:
    """Kaolinite the masons were given goes back to being kept, with stone enough without it."""
    if (not conf(cfg, "crafts_kaolin_on") or not conf(cfg, "crafts_porcelain_on") or not _has_shop(_d(s.get("buildings")), "Kiln")
            or _n(w.get("porcelain")) >= conf(cfg, "crafts_porcelain_max") or any(_d(p.action).get("type") == "allow_stone" for p in proposals)):
        return
    use = _d(s.get("stone_use"))
    if "KAOLINITE" in _d(use.get("economic")) or not isinstance(use.get("usable"), int):
        return
    n = sum(_n(_d(t).get("count")) for t in (s.get("stone_types") if isinstance(s.get("stone_types"), list) else [])
            if _d(t).get("token") == "INORGANIC:KAOLINITE")
    if n and use["usable"] - n >= conf(cfg, "crafts_kaolin_stone") * cfg["stone_low"]:
        proposals.append(Proposal("crafts_kaolin", {"type": "allow_stone", "stone": "KAOLINITE", "keep": True},
                                  f"{use['usable'] - n} boulders of other stone for the masons: kaolinite is kept for the kiln again (porcelain)", 8))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, w = ctx.cfg, _d(s.get("crafts_watch"))
    if not w or w.get("error") or young_fort(s, cfg) or s.get("civ_alert") is True \
            or {"stocks", "supplies", "orders", "buildings"} & set(_d(s.get("_errors"))) \
            or _d(getattr(ctx.memory, "crisis", None)).get("since") or not hands_free(s, cfg):
        return
    now, b, su = abs_tick(s), _d(s.get("buildings")), _d(s.get("supplies"))
    wood = _n(_d(s.get("stocks")).get("wood")) - ctx.citizens * cfg["wood_per_dwarf"]

    def order(kind, recipe, n, why, days=None):
        if n > 0 and not queued(s, {recipe}) and _due(ctx.memory, kind, now, days or conf(cfg, f"crafts_{kind}_days")):
            proposals.append(Proposal(f"crafts_{kind}", {"type": "work_order", "recipe": recipe, "amount": n}, why, 8, True))

    kaolin_back(s, cfg, w, proposals)
    clay = _n(_d(_d(_d(s.get("stone_use")).get("economic")).get("KAOLINITE")).get("n"))
    kiln = _d(w.get("kiln"))
    if (conf(cfg, "crafts_porcelain_on") and clay >= 5 and _has_shop(b, "Kiln") and (kiln.get("statue") or kiln.get("pot"))
            and _n(su.get("fuel")) >= conf(cfg, "crafts_porcelain_fuel")
            and _n(w.get("porcelain")) < conf(cfg, "crafts_porcelain_max")):
        pots = kiln.get("pot") and (not kiln.get("statue") or _n(su.get("empty_barrels")) + _n(su.get("empty_pots")) < 10)
        order("porcelain", "clay_pot" if pots else "clay_statue", min(int(conf(cfg, "crafts_porcelain_batch")), clay),
              f"{clay} boulders of kaolinite lie unused beside a kiln: fire them to porcelain "
              + ("pots" if pots else "statues for the halls"))
    kids = _n(_d(s.get("dwarves")).get("children"))
    if conf(cfg, "crafts_toys_on") and kids and _n(w.get("toys")) < kids and wood >= 10 and _has_shop(b, "Craftsdwarfs"):
        order("toys", "wooden_toy", min(3, kids - _n(w.get("toys"))), f"{kids} children and {_n(w.get('toys'))} toys: carve some")
    if conf(cfg, "crafts_dyes_on") and _n(w.get("undyed")) >= 10 and _n(w.get("dye")) >= 3:
        if _has_shop(b, "Dyers"):
            order("dyes", "dye_cloth", min(5, _n(w.get("dye")), _n(w.get("undyed"))),
                  f"{w['dye']} dye and {w['undyed']} plain cloth in store: dye some (finer clothes, dearer goods, "
                  "and the bag is free again)",
                  conf(cfg, "crafts_dyes_soon") if _n(su.get("empty_bags")) < conf(cfg, "crafts_dyes_bags") else None)
        elif wood >= 10 and _due(ctx.memory, "dyers", now, 112):
            from planner_moods import _shop_coming, shop_placed
            if not _shop_coming(s, "Dyers") and not shop_placed(s, ctx.memory, "Dyers"):
                proposals.append(Proposal("crafts_dyers", {"type": "place_mood_shop", "kind": "Dyers"},
                                          f"{w['dye']} dye in store and nowhere to use it: a dyer's on free floor", 8))


def record(action: dict, reply: dict, memory, now: int) -> None:
    kind = KIND_OF.get(action.get("recipe")) if action.get("type") == "work_order" else \
        "dyers" if action.get("type") == "place_mood_shop" and action.get("kind") == "Dyers" else None
    # (0.111) only what was taken: a refused order rested the craft for a month or three (a refused
    # dyer's shop does wait: no floor for it today is none tomorrow)
    took = _d(reply).get("ok") is True or kind == "dyers" and _d(reply).get("ok") is False
    if kind and took and not action.get("dry_run") and not reply.get("dry_run"):
        if not isinstance(memory.ext.get("crafts"), dict):
            memory.ext["crafts"] = {}
        memory.ext["crafts"][kind] = now
