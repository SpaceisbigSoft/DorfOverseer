"""(0.109) Where the first staircase goes: what this fort wants of a site.

The owner, 23 Dec: "the dwarves always dig the stair in the exact same spot". The six forts of
5 Dec, one save, all began at x108 y149: the search took the first tile with rock beside the
wagon. lua/ai-builder-stairsite.lua now looks the whole embark over and scores each place 0 to
100 with the weights made here, then the fort's own seed draws one of the good ones.

    near   few steps from the wagon (everything is carried from there in the first weeks)
    water  a river, brook or pool near (never salt)      soil   soil below or about, for farms
    trees  wood near                                     rock   the first rock close to the surface
    deep   dry rock far down: no aquifer or cavern soon  ore    ore in the open rock
    room   flat ground round the stair                   hill   a slope or cliff at its back
    hold   few ways lead to it                           road   a short, open wagon way to the edge
    hide   far from the map's edges                      fire   magma open to the sky, not on its rim

Weights are 0 to 4. The attitude (a hold hides, a merchant sits by the road) comes from the sliders,
the fort's quirks and the ruler's charter. Pure: no game access.
"""

from __future__ import annotations

import fort_seed
from util import as_dict as _d

__all__ = ["CONFIG", "WANT", "want", "ask_filter"]

CONFIG = {
    "stairsite_shaft_on": True,      # (0.120) rock for a second staircase is kept from the founding day
    "stairsite_on": True,       # False: the first fit beside the wagon, as before
    "stairsite_seed": 0,        # 0: the fort's own seed (brain/fort_seed.py); else forts with the same number choose alike
    "stairsite_rough": True,    # hillsides and woods judged as they are (0.109 u4); False: any slope or tree counts against
    "stairsite_nature": True,   # the volcano, river or cliff near the stair becomes part of the fort (brain/nature.py)
    "stairsite_shallow_on": True,   # (0.112) an aquifer under the whole embark: a stair of 1-3 levels in the dry soil over it
    "stairsite_ice_on": True,       # (0.112) the ice of a glacier is ground (it never melts there); False: no fort on one
}
# as lua/ai-builder-stairsite.lua SITE_WANT
WANT = {"near": 1.5, "water": 1.0, "soil": 0.8, "trees": 0.5, "rock": 0.5, "deep": 1.2, "ore": 0.3, "room": 0.8,
        "hill": 0.8, "hold": 0.8, "road": 0.5, "hide": 0.3, "fire": 0.3}
MOST = 4.0
# slider: what +100 adds (-100 takes away)
SLIDERS = {
    "caution": {"hold": 0.6, "hide": 0.5, "near": 0.3, "road": -0.2},
    "fortification": {"hold": 0.8, "hill": 0.6},
    "outsiders": {"road": 0.6, "hide": -0.5},
    "trade": {"road": 1.6, "room": 0.6, "hide": -0.8, "hill": -0.3},
    "greed": {"ore": 0.4, "road": 0.2},
    "surface": {"room": 1.0, "trees": 0.6, "hill": -0.8, "soil": 0.3},
    "verticality": {"deep": 1.0, "rock": 0.4},
    "mining": {"ore": 0.9, "rock": 0.5, "deep": 0.3},
    "engineering": {"water": 0.8, "fire": 0.5},
    "agriculture": {"soil": 1.0, "water": 0.3},
    "husbandry": {"soil": 0.4, "room": 0.4},
    "grandeur": {"room": 0.4, "hill": 0.3},
    "militarism": {"room": 0.3, "hold": 0.2},
    "spacing": {"room": 0.4},
}
QUIRKS = {
    "riverfolk": {"water": 1.5}, "thirst_scarred": {"water": 1.2}, "frozen_hold": {"water": 0.5, "deep": 0.4},
    "merchant_princes": {"road": 1.5, "hide": -0.3}, "hermit_kingdom": {"hide": 1.5, "road": -0.5, "hold": 0.4},
    "sealed_halls": {"hold": 0.8, "hill": 0.5}, "grudge_keepers": {"hold": 0.5}, "goblin_haunted": {"hold": 0.6},
    "last_stand": {"hold": 0.8}, "stonebound": {"rock": 0.8}, "one_stone": {"rock": 0.4},
    "great_shaft": {"deep": 1.0}, "deep_ambition": {"deep": 0.8}, "hundred_stairs": {"deep": 0.6},
    "sky_reachers": {"room": 0.8}, "forge_born": {"ore": 0.8, "fire": 1.5}, "gem_mad": {"ore": 0.5},
    "living_walls": {"trees": 0.6, "soil": 0.4}, "beast_friends": {"soil": 0.4, "room": 0.4},
    "warren": {"hill": 0.4},
}
# the ruler's attitude to danger (ruler_charter.DANGERS)
DANGER = {
    "hides": {"hide": 1.5, "hold": 0.6, "hill": 0.8, "road": -0.5},
    "holds": {"hold": 1.2, "hill": 0.6},
    "baits": {"room": 0.6, "road": 0.4, "hold": 0.4, "hide": -0.3},
    "duels": {"room": 1.0, "road": 0.6, "hold": -0.5, "hide": -0.3},
}
SPACING = {"close": {"hill": 0.2}, "wide": {"room": 0.5}}


def _n(v) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e6 else 0.0


def want(traits=None, quirks=(), charter=None) -> dict:
    """The weights: {key: 0 to 4}."""
    out = dict(WANT)

    def add(part, by=1.0):
        for k, v in part.items():
            out[k] += v * by
    for t, part in SLIDERS.items():
        add(part, max(-1.0, min(1.0, _n(_d(traits).get(t)) / 100)))
    for q in quirks or ():
        add(QUIRKS.get(q, {}))
    c = _d(charter)
    add(DANGER.get(c.get("danger"), {}))
    add(SPACING.get(_d(c.get("grammar")).get("spacing"), {}))
    return {k: round(max(0.0, min(MOST, v)), 2) for k, v in out.items()}


def ask_filter(s, ctx, proposals, notes) -> None:
    """The founding's stair asked for with what this fort wants."""
    for p in proposals:
        if p.action.get("type") != "found_fort" or p.action.get("dry_run") or "site" in p.action:
            continue
        import ruler_charter
        memory, cfg = ctx.memory, _d(ctx.cfg)
        quirks = list(_d(_d(getattr(memory, "culture", None)).get("quirks")))
        ask = {"want": want(ctx.traits, quirks, ruler_charter.current(memory, cfg))}
        if cfg.get("stairsite_seed"):
            ask["seed"] = cfg["stairsite_seed"]
        elif _d(getattr(memory, "culture", None)).get("seed"):
            ask["seed"] = str(memory.culture["seed"])       # (a founding lost to a crash digs there again)
            share = fort_seed.share(ask["seed"])
            if share:
                ask["share"] = share            # sisters begun together on one embark: none digs where another may
        for key in ("rough", "nature"):
            if cfg.get("stairsite_" + key, True) is False:
                ask[key] = False
        if cfg.get("stairsite_shallow_on", True):
            ask["shallow"] = True
        if cfg.get("stairsite_ice_on", True) is False:
            ask["ice"] = False
        p.action = dict(p.action, site=ask)
        p.reason += "; the place is chosen from the whole embark, by what this fort wants most"
