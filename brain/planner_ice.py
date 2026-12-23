"""(0.105.47, I7d 2f) Ice: the surface water left alone before it freezes.

Why (E, 13 Nov): Tekkud and Erith drowned in the surface pond at 64,124 on the
first day of winter, at the AI's water zone (66,123, bank 67,123) and its
shore-well spot. At the same tick the AI noted "the water zones' water is
frozen" and tried a cavern water zone; the traffic over the frozen water was
restricted only the next day (planner_wells' water_traffic, once a month at
priority 6). The frost guard (planner_hazards, 0.105.41) acts only once the
water *is* ice.

`ice_season(s, memory, cfg)`: whether surface water counts as freezing now,
by the season and the biome's temperature (the env_hazards section's frost
part: surface_temp in Urist degrees, 10000 is the freezing point; freezing;
without that part, never: an older bridge keeps the old winter rules):
  * the surface freezing now, or within `ice_temp_margin` of it: yes, any month
    (a cold biome freezes in autumn, a glacier all year);
  * from `ice_late_autumn_tick` (the last half-month of autumn) through winter:
    yes, unless the surface is still `ice_warm_margin` over freezing and the AI
    never saw ice at this fort (memory.climate_freezes): a warm biome;
  * otherwise no.

While it is ice season (`_ice_rule`):
  * ice_zones: the AI's water source zones on surface water are taken down
    (bridge `retire_water_zones`, outside_only; lua/ai-ice.lua): the injured's
    water comes from a well or underground water (planner_wells'
    _water_zone_rule takes only underground or cavern water then; the frost
    guard's frost_water_zone did already);
  * ice_traffic: the tiles over the surface water get restricted traffic now,
    at priority 2 (the same restrict_water as planner_wells' water_traffic,
    whose monthly proposal is dropped in the same cycle);
  * ice_shore_well: a well project still being dug on a shore (its summary's
    `shore`) is cancelled; a new well goes inside only (planner_wells reads
    ice_season for its inside_only).
    (0.107.1) the ponds and streams farther out too (far_water), where the wood
    cutters go; `safety_ice_far_on` False: only within 60 tiles, as before;
Nothing here touches a zone the player made: only the AI's own (its site
record), and only those on outside tiles.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import LIMIT_EXEMPT, PLANNER_CONFIG, Proposal

LIMIT_EXEMPT.add("ice_traffic")          # (0.107.1) one call a week at most: it takes no soldier's or miner's slot

__all__ = ["FREEZE", "ice_season", "far_water", "_ice_rule"]

FAR_KINDS = ("pool", "pond", "lake", "brook", "river", "ice", "surface")      # never a cavern's or magma
FAR_RADIUS = 120          # the bridge's own limit (act_restrict_water)

FREEZE = 10000          # DF's freezing point (Urist degrees)


from util import num_or_none as _num  # noqa: E402  (r6 c2) was a copy here


def _frost(s: dict) -> dict:
    e = _d(s.get("env_hazards"))
    if e.get("error") or "env_hazards" in _d(s.get("_errors")):
        return {}
    f = _d(e.get("frost"))
    return {} if f.get("error") else f


def ice_season(s: dict, memory=None, cfg: dict | None = None) -> tuple[bool, str]:
    """(on, why): does surface water count as freezing now? (see the module)"""
    cfg = PLANNER_CONFIG if cfg is None else cfg
    f = _frost(s)
    if not f:
        return False, ""        # no frost reading (an older bridge, a failed section): nothing said here
    temp = _num(f.get("surface_temp"))
    if f.get("freezing") is True:
        return True, "the surface is freezing"
    if temp is not None and temp <= FREEZE + cfg.get("ice_temp_margin", 15):
        return True, f"the surface is {int(temp - FREEZE)} degree(s) over freezing"
    date = _d(s.get("date"))
    yt = _num(date.get("tick"))
    late = date.get("season") == "winter" or (yt is not None and yt >= cfg.get("ice_late_autumn_tick", 285600)
                                              and date.get("season") == "autumn")
    if not late:
        return False, ""
    freezes = bool(memory is not None and getattr(memory, "climate_freezes", False))
    if temp is not None and temp > FREEZE + cfg.get("ice_warm_margin", 40) and not freezes:
        return False, ""
    return True, ("winter" if date.get("season") == "winter" else "the last half-month of autumn")


def _water_zone_rows(f: dict) -> list:
    return [z for z in _l(f.get("zones")) if isinstance(z, dict) and z.get("outside") is True
            and z.get("water") != "gone"]


def far_water(s: dict, cfg: dict) -> dict | None:
    """(0.107.1) The ponds and streams under the sky past the fort's own water
    traffic (60 tiles round its middle): {x, y, levels, radius}, None when there is
    none (a water that begins nearer and may reach past them counts). B, 26 Obsidian y253: a woodcutter drowned in a pond 75 tiles from the gate
    as the ice went; the nearest water of that map is 63 tiles off, so no tile of any
    had ever been restricted there. The bridge takes a radius up to 120."""
    if not cfg.get("safety_ice_far_on", True):
        return None
    from planner_water_facts import WATER_TRAFFIC_RADIUS
    w = _d(s.get("water"))
    mid = _d(w.get("middle"))
    if not (_num(mid.get("x")) and _num(mid.get("y")) and _num(mid.get("z_high"))):
        return None
    levels = set()
    for b in _l(w.get("waters")):
        n = _d(_d(b).get("nearest"))
        if not isinstance(b, dict) or b.get("kind") not in FAR_KINDS or not isinstance(b.get("z2"), int):
            continue
        if not (isinstance(n.get("x"), int) and isinstance(n.get("y"), int)) or b["z2"] < mid["z_high"] - 12:
            continue
        # (0.107.4) or its nearest tile is within the 60 and it is long enough to reach past them (a brook
        # 40 tiles off runs on across the map; the survey gives no extent, only how many tiles)
        d, tiles = max(abs(n["x"] - mid["x"]), abs(n["y"] - mid["y"])), b.get("tiles")
        if d <= FAR_RADIUS and (d > WATER_TRAFFIC_RADIUS or not isinstance(tiles, int) or d + tiles > WATER_TRAFFIC_RADIUS):
            levels.add(b["z2"])
    return {"x": mid["x"], "y": mid["y"], "levels": sorted(levels, reverse=True), "radius": FAR_RADIUS} if levels else None


def _ice_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    on, why = ice_season(s, memory, cfg)
    if not on:
        return
    # the AI's water zones on surface water: taken down before the ice
    zones = _water_zone_rows(_frost(s))
    if zones:
        where = ", ".join(f"x{z.get('x')} y{z.get('y')}" for z in zones[:3])
        # (K48-K4) only when the water is ice already or another source gives
        # water now (a well a bucket reaches, a zone not on the surface): the
        # War-hold test took the only zone down while every cavern well was
        # shut (they "drew water" past their shut hatches)
        from planner_wells import usable_wells
        # (0.107.2 y2) kept while a winter cistern is filled from it and the water is still well over
        # freezing: at 15 degrees over (5 Sandstone) the zones went, 58 days before the ice came,
        # and the cistern stood at 1/7 all winter
        from planner_wells_winter import cistern_filling, fill_water_liquid
        if (cfg.get("water_fill_zone", True) and not any(z.get("water") == "ice" for z in zones)
                and cistern_filling(s) and fill_water_liquid(s, memory, cfg)):
            notes.append(f"{why}: the AI's water zone(s) on surface water ({where}) stay while the winter cistern "
                         "is filled from there; taken down before the ice")
            zones = []
        other = usable_wells(s) > 0 or any(isinstance(z, dict) and z.get("outside") is not True
                                           and z.get("water") == "water" for z in _l(_frost(s).get("zones")))
        # (0.107.2 y2) and the only one goes too while nobody needs it (drink in store, nobody hurt or
        # parched) once the water it filled the cistern with is near freezing: E's two drowned at a zone kept to the first ice
        citizens = int(_d(s.get("dwarves")).get("total") or 0)
        drink = _d(s.get("stocks")).get("drink")
        spare = (cfg.get("water_fill_zone", True) and cistern_filling(s) and fill_water_liquid(s, memory, cfg) is False
                 and _num(drink) is not None and drink >= 5 * max(1, citizens)
                 and not int(_d(s.get("dwarves")).get("needs_medical_care") or 0)
                 and not int(_d(s.get("society")).get("parched") or 0) and not _d(_d(s.get("justice")).get("punish")).get("prison"))
        if not zones:
            pass
        elif other or spare or any(z.get("water") == "ice" for z in zones):
            proposals.append(Proposal("ice_zones", {"type": "retire_water_zones", "outside_only": True},
                                      f"{why}: the AI's water zone(s) on surface water ({where}) are taken down "
                                      "before the ice (E: two drowned at one on the first day of winter)", 2))
        else:
            notes.append(f"{why}: the AI's water zone(s) on surface water ({where}) are kept while they are the only "
                         "water the dwarves can drink (no well draws now); taken down once a well draws or the water "
                         "is ice, and the traffic over the water is restricted")
    # the traffic over the surface water restricted now, not a month later
    from planner_wells import _water_traffic_rule
    tmp: list = []
    _water_traffic_rule(s, tmp)
    far = far_water(s, cfg)
    if tmp or far:
        act = dict(tmp[0].action) if tmp else {"type": "restrict_water", "levels": [], "x": far["x"], "y": far["y"]}
        if far:
            act["levels"] = sorted(set(act["levels"]) | set(far["levels"]), reverse=True)[:9]
            act["radius"] = far["radius"]
        proposals[:] = [p for p in proposals if p.rule != "water_traffic"]
        proposals.append(Proposal("ice_traffic", act,
                                  f"{why}: the water near the surface freezes soon: restrict traffic over it "
                                  "now, so the dwarves' paths go round the ice", 2))
    # a shore well still being dug: given up (a new one goes inside)
    for p in _l(_d(s.get("projects")).get("open")):
        if (isinstance(p, dict) and p.get("kind") == "well" and p.get("phase") == "dig"
                and _d(p.get("summary")).get("shore") and isinstance(p.get("id"), int)):
            proposals.append(Proposal("ice_shore_well", {"type": "cancel_project", "project_id": p["id"]},
                                      f"{why}: the well being dug on the shore (project {p['id']}) is given up "
                                      "before the water freezes; a well inside the fort instead", 3))
            break
