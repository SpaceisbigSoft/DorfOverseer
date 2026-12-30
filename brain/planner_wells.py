"""planner_wells: wells, cisterns and the water near the fort (split out of
planner_building in 0.105.25, 13c): the well and its lid, cavern wells and
their danger, the well's and the cistern's parts, water zones and traffic,
the water summary. planner_building re-exports every name here."""

from __future__ import annotations

import math
from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from util import int_or_none as _int
from planner_slots import need_slots_free  # noqa: E402  (R2 h3) the small needs' pool
from planner_wells_caverns import *  # noqa: F401,F403  (r7 d4: split out by theme)
from planner_wells_water import *  # noqa: F401,F403  (r7 d4: split out by theme)
from planner_wells_winter import *  # noqa: F401,F403  (0.107.2: split out by theme)

__all__ = ["_well_rule", "_well_lid_rule", "SHAFT_LINK_LOST_MAX", "SHAFT_DANGER_TILES", "SHAFT_DANGER_OPEN", "SHAFT_DRY_REACH", "shaft_judged", "shaft_danger_words", "shaft_far_walker", "shaft_water_short", "cavern_danger", "_water_zone_rule", "cavern_points", "cavern_action", "cavern_well_need", "unfound_cavern", "cavern_well_safe", "WELL_PARTS_SHOPS", "CHAIN_SKIP", "chain_metal", "well_parts_plan", "_well_parts", "_water_traffic_rule", "cistern_pop", "WATER_WORDS", "magma_access", "water_summary", "_water_rules", "CISTERN_WORDS", "_cistern_parts", "_cistern_rule", "WELLS_CONFIG", "shut_wells", "usable_wells", "bad_wells", "water_zones_usable", "no_water_cancels", "cavern_open_danger", "ai_opens_cavern", "cavern_soldiers_ready", "cavern_open_words", "CISTERN_RETRY_SEALS", "CISTERN_RELINK_ROUNDS", "CISTERN_SHUT_RULE", "jailed", "cavern_failure_now", "drinkable_frost_wells", "frost_zone_case", "shut_columns", "winter_wells", "winter_water_need", "climate_freezes_now", "_winter_water_rule", "WELL_MIN_DEPTH", "filling_cisterns", "winter_cistern_action", "WINTER_CISTERN_WORDS"]


def _well_rule(s: dict, memory, traits: dict, cfg: dict, proposals: list, notes: list) -> None:
    """A well when there's none, placed by the AI itself; and what a new well
    is still waiting for."""
    # (0.105.33 B4) a cavern well with its shaft gate shut draws no water.
    # (0.105.36) But a shaft shut for a danger near it is shut for a while
    # only: still a well (no second shaft into the same cavern for a passing
    # cave spider), and no cavern well is begun while the danger is near
    pr = _d(s.get("projects"))
    lids = [x for x in _l(pr.get("well_lids")) if isinstance(x, dict) and x.get("gate")]
    shaft_danger = ""
    judged = shaft_judged(lids)
    if lids:
        # (group 2) by the bridge's own verdict when it gives one (a shut gate
        # whose hold runs is shut for a while only too); the report's threat
        # list only for an older bridge
        shaft_danger = "" if judged else cavern_danger(s, lids, SHAFT_DANGER_OPEN)
        if not shaft_danger:
            near = next((_d(x.get("watch_near")) for x in lids if _d(x.get("watch_near"))), None)
            if near:
                shaft_danger = str(near.get("name") or "a wild beast")
        if not shaft_danger and judged and any((x.get("shut_hold") or 0) > 0 for x in lids
                                               if x.get("gate") == "closed"):
            shaft_danger = "a danger lately"
    if shaft_danger:
        # (K48-K4) a dry well (nothing under it) is no well, shut shaft or not
        wells = max(0, int(_d(_d(s.get("buildings")).get("other")).get("Well", 0) or 0)
                    - bad_wells(s, ("dry",), ()))
        if shut_wells(s, ("closed",)) and not judged:
            notes.append(f"the cavern well's shaft is shut while {shaft_danger} is near: still counted as a well")
    else:
        # (K48-K4) frozen wells are left to the frost rule (planner_hazards places one inside)
        wells = usable_wells(s, ("closed",), drinkable=False)
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    building = [p for p in open_ if p.get("kind") == "well"]
    if building:
        _well_parts(s, memory, cfg, building, proposals, notes)
    # (r2 h2) a winter cistern being made is no well yet and is filled from
    # the fort's other water: the ordinary (shore) well goes on beside it
    if [p for p in building if not _d(p.get("summary")).get("filled")]:
        return
    # (0.105.3) Hammerstirred (2 Nov): the cavern well was refused once for
    # "no floor over cavern water" and never tried again, while the lake lay
    # beside the fort. Now it may dig a gallery out to it: tried once more.
    # (0.105.4 review) once, by a flag (record sets it when a cavern well with a
    # gallery comes back): the refusal's text is cut to 300 characters, so
    # "gallery" in it was no sure sign. plan() itself only reads it.
    cavern_failure = cavern_failure_now(s, memory, cfg)
    if (memory is not None and cfg["cavern_well_gallery"] > 0 and not memory.cavern_gallery_retried
            and cavern_failure.startswith("no floor inside the fort over cavern water")):
        cavern_failure = ""
    if wells:
        # (0.104.141, 12k) wells by the dwarves per well: Teacheroar's 209
        # dwarves (124 patients at the worst) shared one well
        cit = int(_d(s.get("dwarves")).get("total") or 0)
        per = cfg["dwarves_per_well"]
        if not per or wells >= math.ceil(cit / per):
            return
        # (r1 g3) the slot cap held every fort's building slots full (A3 B3),
        # so "a well for every 70" returned here without a word in all six
        # forts: another well takes g3_extra_well_slots over it
        slots = (pr.get("max_open") or 2) + int(cfg.get("g3_extra_well_slots", 1) or 0)
        # (R2 h3) or a place in the small needs' pool (the bridge's need_slots_free)
        if len(open_) >= slots and not need_slots_free(s):
            notes.append(f"{cit} dwarves share {wells} well(s) (one for every {per} wanted): another waits for a "
                         "free building slot")
            return
        # (the bridge takes a project over its cap only as urgent)
        over_cap = len(open_) >= (pr.get("max_open") or 2)
        last = memory.last_fired.get("extra_well") if memory is not None else None
        # (0.104.148) no ordinary spot because the only water below is a
        # cavern (Teacheroar, 1 Nov: 163 dwarves on one well, 4 dead of
        # thirst overnight, "another couldn't be placed ... in a cavern" every
        # season): the cavern well, as for a fort with none, when it's needed
        # and safe and none has failed before
        # (r1 g3) any refusal of an ordinary well, not only one naming the
        # cavern: E's "no open drop ...; no pond, brook or river within 40"
        # kept 90 dwarves on one cavern well for years, an ordinary well tried
        # again each season and the cavern never
        if (memory is not None and memory.extra_well_failure
                and not cavern_failure):
            patients = int(_d(s.get("dwarves")).get("needs_medical_care") or 0)
            need = cavern_well_need(s, cfg, patients) or f"{cit} dwarves share {wells} well(s)"
            safe = cavern_well_safe(s, cfg)
            if safe is True and shaft_danger:
                safe = f"{shaft_danger} is near the cavern well"
            if safe is True:
                urgent = bool(patients or int(_d(s.get("society")).get("parched") or 0))
                action = cavern_action(s, cfg, urgent or over_cap)       # (0.105.3)
                proposals.append(Proposal("well", action,
                                          f"{need} (one well for every {per} wanted), and another ordinary well "
                                          "can't be placed (the water below is in a cavern): dig a one-tile shaft "
                                          "through solid rock to the cavern lake, from a stair beside it (out to "
                                          "it along a short tunnel if no fort floor is over it), and "
                                          "build the well over it" + (" (urgent: dug first)" if urgent else "")
                                          + cavern_open_words(s, cfg),
                                          1 if urgent else 4))
                return
            notes.append(f"a cavern well would help ({need}) but not now: {safe}")
            if "cavern" in memory.extra_well_failure:
                return
        elif memory is not None and cavern_failure and memory.extra_well_failure:
            notes.append(f"{cit} dwarves share {wells} well(s); no cavern well either: "
                         f"{cavern_failure[:120]}")
            if "cavern" in memory.extra_well_failure:
                return
        if (memory is not None and memory.extra_well_failure and isinstance(last, int)
                and 0 <= abs_tick(s) - last < cfg["extra_well_retry_days"] * TICKS_PER_DAY):
            notes.append(f"{cit} dwarves share {wells} well(s); another couldn't be placed "
                         f"({memory.extra_well_failure[:100]}): tried again next season")
            return
        late = [r for r in _l(_d(s.get("built_watch")).get("list")) if _d(r).get("kind") == "Well" and _int(r.get("days")) is not None and _int(r.get("days")) < WELL_WAITS_DAYS]
        if late:
            notes.append(f"{cit} dwarves share {wells} well(s); one more stands ordered at x{late[0].get('x')} y{late[0].get('y')} and waits for its "
                         f"builder ({late[0].get('days')} days): no other until then")
            return
        action = {"type": "place_well", "extra": True}
        if over_cap:
            action["urgent"] = True
        if no_shore(s, memory, cfg):
            # (0.113) B y257: a shore well 97 days without a builder until the ice took it, a second and a third on the
            # tile beside it in autumn, each given up by ice_shore_well the same week
            action["inside_only"] = True
        proposals.append(Proposal("well", action,
                                  f"{cit} dwarves share {wells} well(s) (one for every {per} wanted): "
                                  "channel a hole over clean water inside the fort and build another", 5))
        return
    patients = _d(s.get("dwarves")).get("needs_medical_care", 0)
    parched = int(_d(s.get("society")).get("parched") or 0)
    # (item5) prisoners drink only what is carried from a well: a fort with
    # none and someone in chains is as urgent as one with the injured
    # (Hammerstirred: 9 dead of thirst in the jail, the well never built)
    prisoners = jailed(s)
    # (0.104.13) the one-tile shaft could never be dug past its first levels
    # (a miner channels from beside the tile, on its level): Enxah's was given
    # up after six years with 2 of 24 tiles. The shaft is now dug from a stair
    # beside it, so that give-up no longer stands: tried once more.
    if not memory.cavern_shaft_stairs:
        memory.cavern_shaft_stairs = True
        if memory.cavern_well_failure.startswith("the last cavern well's shaft was under half dug"):
            memory.cavern_well_failure = ""
            cavern_failure = ""
    # (0.105.24) C and F (3 Nov): "the game would not place the well over the
    # hole" stopped every well for good. The cause (quickfort wants a floor
    # beside the well; a gallery's shaft top had none) is fixed and the bridge
    # takes such a well up again (a floor dug beside it): the old refusal,
    # from before the bridge said what it saw ("tiles: ..."), cleared once.
    if not memory.well_floor_retried:
        memory.well_floor_retried = True
        if "would not place the well over the hole" in memory.well_failure and "tiles:" not in memory.well_failure:
            memory.well_failure = ""
    # (0.104.13) the injured or the parched waiting: the well takes one of the
    # urgent slots (as soap, tombs and the hospital do) and is dug first
    from planner_dryland import short as dry_short
    dry = dry_short(s, cfg)                  # (0.112) no open water on the land and the drink running down
    urgent = bool(patients or parched or prisoners or dry)
    limit = (pr.get("max_open") or 2) + (2 if urgent else 0)
    who = " and ".join(x for x in (f"{patients} injured" if patients else "",
                                    f"{parched} parched" if parched else "",
                                    f"{prisoners} jailed" if prisoners else "") if x)
    who = who or ("all the" if dry else "")
    def say_failure(cavern_coming: bool) -> None:
        if not memory.well_failure:
            return
        if cavern_coming:      # (0.104.13) the AI digs to the cavern itself: nothing for the player
            notes.append(f"no ordinary well could be placed ({memory.well_failure[:120]}): a well to the "
                         "cavern instead")
            return
        # (0.105.35) nothing waits for the player: the AI tries another spot
        # (or the cavern) itself, and the water zone gives the injured water meanwhile
        days = cfg.get("well_retry_days", WELLS_CONFIG["well_retry_days"])
        text = (f"no well could be placed: {memory.well_failure}. The AI tries another spot (or the cavern) "
                f"within {days} days")
        if patients:
            notes.append(f"{patients} injured dwarves need water and " + text
                         + "; a water source zone at open water gives them water meanwhile")
        else:
            notes.append(text + " (no one is hurt, so it can wait)")
    if "place the well" in memory.well_failure:
        # the game refused a well over a hole the AI dug: not another hole at
        # once. (0.105.33 B4) But not for ever either: a well_retry_days after
        # the last try the cavern well (below) or another spot is tried (the
        # bridge keeps off the refused hole's spot).
        last = memory.last_fired.get("well")
        days = cfg.get("well_retry_days", WELLS_CONFIG["well_retry_days"])
        if isinstance(last, int) and 0 <= abs_tick(s) - last < days * TICKS_PER_DAY:
            say_failure(False)
            return
        notes.append(f"the game refused the last well over its hole ({memory.well_failure[:100]}): "
                     f"tried again after {days} days, on another spot (or to the cavern)")
    # no ordinary spot: the AI decides whether a well into a cavern is worth it
    if memory.well_failure and not cavern_failure and (len(open_) < limit or need_slots_free(s)):
        need = cavern_well_need(s, cfg, patients) or (f"{parched} parched dwarves need water" if parched else "") or dry
        safe = cavern_well_safe(s, cfg, urgent)
        if safe is True and shaft_danger:
            safe = f"{shaft_danger} is near the cavern well"
        if need and safe is True:
            action = cavern_action(s, cfg, urgent)           # (0.105.3)
            proposals.append(Proposal("well", action,
                                      f"{need}, and no ordinary well can be placed ({memory.well_failure[:80]}): "
                                      "dig a one-tile shaft through solid rock to the cavern lake, from a stair "
                                      "beside it (out to it along a short tunnel if no fort floor is over it), "
                                      "and build the well over it"
                                      + (" (urgent: dug first)" if urgent else "") + cavern_open_words(s, cfg),
                                      1 if urgent else 4))
            say_failure(True)
            return
        if need:
            notes.append(f"a cavern well would help ({need}) but not now: {safe}")
    elif cavern_failure:
        notes.append(f"no cavern well either: {cavern_failure}")
    say_failure(False)
    if len(open_) >= limit and not need_slots_free(s):      # (0.118) as another well's: the needs' own place
        notes.append("no well yet: waiting for a free building slot")
        return
    action = {"type": "place_well"}
    if urgent:
        action["urgent"] = True
    # (0.105.3) Hammerstirred: the pond 51 tiles from the gate, past the 40 looked at
    if cfg["well_shore_reach"] != 40:
        action["shore_reach"] = int(cfg["well_shore_reach"])
    if "far_reach" in _far_args(cfg):   # (0.105.38) a far bank: up to this (-1: the map's width; 0: none)
        action["far_reach"] = _far_args(cfg)["far_reach"]
    if no_shore(s, memory, cfg):
        # (0.107.2 y2) nor at all where the water freezes: a shore well took each fort of 23 Dec
        # 60-120 days (its lone channel never dug, a mechanism) and the first ice took it down; the
        # winter cistern gets those parts, and a water zone at the pond gives water till then
        # (0.105.47) from the last half-month of autumn, or a surface near
        # freezing in any month (planner_ice.ice_season; was winter with ice
        # seen before: E's two drowned at the shore-well spot on winter's first day)
        # a well right over surface water is dismantled into its parts when
        # the water freezes (the DF wiki; region2's shore well went in winter
        # y51): in winter only inside the fort. From spring a shore well is
        # built again from the same parts; it serves three seasons of four.
        action["inside_only"] = True
        from refused_known import inside_well_rest           # (0.116c)
        rest = inside_well_rest(memory, abs_tick(s), cfg.get("well_retry_days", WELLS_CONFIG["well_retry_days"]))
        if rest:
            notes.append(f"no water lies under the fort's own floors for a well: looked at again in {rest} day(s)")
            return
    proposals.append(Proposal("well", action,
                              (f"{who} dwarves need water and there is no well" if urgent else "no well yet")
                              + ": channel a hole over clean water inside the fort and build one",
                              2 if urgent else 4))


WELL_WAITS_DAYS = 112       # so long a well ordered and not built keeps another from being asked for


def no_shore(s: dict, memory, cfg: dict) -> bool:
    """No well over surface water: it freezes now, or it does here and the winter cistern is there instead."""
    return bool(_ice_now(s, memory, cfg) or (cfg.get("water_no_shore_well", True) and cfg.get("h2_winter_cistern", True)
                                             and winter_wells(s) is not None        # (no frost reading, no cistern: as before)
                                             and climate_freezes_now(s, memory, cfg)))


WELL_PARTS_SHOPS = {"stone_blocks": "Masons", "wooden_bucket": "Carpenters", "mechanisms": "Mechanics",
                    "cloth_rope": "Clothiers", "weave_plant_cloth": "Loom", "weave_yarn_cloth": "Loom",
                    "weave_silk_cloth": "Loom", "yarn_rope": "Clothiers", "silk_rope": "Clothiers",
                    "process_plants": "Farmers", "shear_creature": "Farmers", "spin_thread": "Farmers"}


# (0.105.18) a well's chain: one bar of any metal but pig iron, the metals
# the military doesn't want first (A, 3 Nov: silver 12, copper 47)
CHAIN_SKIP = {"PIG_IRON"}


def chain_metal(s: dict, cfg: dict | None = None) -> str | None:
    """The metal for one chain at a forge with fuel, or None: a non-gear
    metal first, else the commonest gear metal. (fix41) Tin and bismuth are
    gear metal while the fort alloys bronze for its gear (planner_alloys
    gear_metals)."""
    g = _d(_d(s.get("military")).get("gear"))
    if not g.get("forges") or int(_d(s.get("supplies")).get("fuel") or 0) < 3:
        return None
    bars = {k: int(v) for k, v in _d(g.get("all_bars") or g.get("bars")).items()
            if isinstance(v, (int, float)) and v >= 1 and k not in CHAIN_SKIP}
    if not bars:
        return None
    from planner_alloys import gear_metals
    if cfg is None:
        from planner_config import PLANNER_CONFIG as cfg
    keep = gear_metals(s, cfg)
    other = [k for k in bars if k not in keep]
    pool = other or list(bars)
    return max(pool, key=lambda k: (bars[k], k))


def well_parts_plan(s: dict, cfg: dict | None = None, lacks: dict | None = None) -> tuple[list, list, list]:
    """(0.111) lacks: the parts the placed wells want by buildingplan (planner_wells_parts.well_lacks); None: by stock.
    What a well still needs, from the fort's real stocks: (orders to give
    [(recipe, why)], workshops to build first, parts the AI can't make).
    A well takes a block, a bucket, a mechanism and a rope or chain. (fix41
    re-review) cfg: the plan's config, passed on to chain_metal."""
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    shops = _d(_d(s.get("buildings")).get("workshops"))
    orders, need_shops, stuck = [], [], []

    def want(recipe: str, why: str, extra: dict | None = None) -> None:
        if queued(s, {recipe}):
            return                                  # already on order
        shop = WELL_PARTS_SHOPS.get(recipe)
        if shop and not shops.get(shop):
            if shop not in need_shops:
                need_shops.append(shop)
            return
        orders.append((recipe, why, extra or {}))

    def short(part: str, in_stock) -> bool:
        return not in_stock and (lacks is None or part in lacks)

    if short("block", free_stock(s, "blocks")):
        want("stone_blocks", "a block")
    if short("bucket", su.get("buckets")):
        if st.get("wood"):
            want("wooden_bucket", "a bucket")
        else:
            stuck.append("a bucket (no wood: autochop is on the way)")
    # (0.111) those ahead of the well in buildingplan's queue take the first ones made
    n = (lacks or {}).get("mechanism", 1)
    if short("mechanism", free_stock(s, "mechanisms") >= n):
        want("mechanisms", "a mechanism" if n == 1 else f"a mechanism ({n - 1} building(s) ahead of it want one too)",
             {"amount": n} if n > 1 else None)
    rope_queued = queued(s, {"cloth_rope", "yarn_rope", "silk_rope", "weave_plant_cloth", "weave_yarn_cloth",
                             "weave_silk_cloth"})
    if short("chain", free_stock(s, "chains") or su.get("ropes")) and not queued(s, {"metal_chain"}):
        # (0.105.18) a chain at a forge, else the rope from the cloth the
        # fort has, else cloth woven from the thread it has. A waited from 06:51
        # to 08:41 (3 Nov) on plant cloth from 0 plant thread (13 yarn), with
        # 2 forges and 47 copper bars, while its patients died of thirst
        ck, tk = _d(su.get("cloth_kinds")), _d(su.get("thread_kinds"))
        kinds = bool(ck or tk)
        metal = chain_metal(s, cfg)
        if metal:
            # first: one bar at a forge never waits on cloth (B's rope order
            # stuck 89 days on 1 plant cloth it couldn't use)
            want("metal_chain", f"a chain (in {metal.lower().replace('_', ' ')})",
                 {"material": f"INORGANIC:{metal}"})
        elif rope_queued:
            pass                                    # a rope (or its cloth) already on order
        elif (int(ck.get("plant") or 0) if kinds else int(st.get("cloth") or 0)) > 0:
            want("cloth_rope", "a rope")
        elif kinds and int(ck.get("yarn") or 0) > 0:
            want("yarn_rope", "a rope (of yarn)")
        elif kinds and int(ck.get("silk") or 0) > 0:
            want("silk_rope", "a rope (of silk)")
        elif (int(tk.get("plant") or 0) if kinds else int(st.get("thread") or 0)) > 0:
            want("weave_plant_cloth", "cloth for a rope")
        elif kinds and int(tk.get("yarn") or 0) > 0:
            want("weave_yarn_cloth", "cloth for a rope (of yarn)")
        elif kinds and int(tk.get("silk") or 0) > 0:
            want("weave_silk_cloth", "cloth for a rope (of silk)")
        # (0.105.35) nothing waits for the player: thread made by the AI itself,
        # from fibre plants in store, else from shorn wool
        elif (int(su.get("thread_plants") or 0) if "thread_plants" in su else 0) > 0:
            want("process_plants", "thread for a rope (from the fibre plants in store)")
        elif wool_route(s):
            want("shear_creature", "wool for a rope's thread")
            want("spin_thread", "thread for a rope (of the wool)")
        else:
            stuck.append("a rope or chain (no cloth, thread, fibre plants or metal bars to make one from: the "
                         "AI's trade asks the next caravan for cloth and thread, and makes the rope then)")
    return orders, need_shops, stuck


def _well_parts(s: dict, memory, cfg: dict, building: list, proposals: list, notes: list) -> None:
    """A well being made: order the parts it lacks, build the workshops that
    make them, and say what the AI can't make."""
    from planner_wells_parts import well_lacks
    orders, need_shops, stuck = well_parts_plan(s, cfg, well_lacks(s, building, cfg))
    for recipe, why, extra in orders:
        proposals.append(Proposal("well_parts", {"type": "work_order", "recipe": recipe, "amount": 1, **extra},
                                  f"the new well needs {why}: make one", 3, True))
    pr = _d(s.get("projects"))
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    if need_shops and not _workshops_busy(open_):
        proposals.append(Proposal("well_parts", {"type": "start_project", "kind": "workshops", "shops": need_shops,
                                                  "urgent": True},
                                  f"the new well's parts are made at a {', '.join(need_shops)} workshop the fort "
                                  "lacks: dig and build it", 3))
    days = max((_d(p.get("furnish")).get("days") or 0) for p in building)
    if stuck and days >= cfg["well_parts_days"]:
        notes.append(f"the new well has waited {days} days: it needs " + "; ".join(stuck))   # (0.105.35)


CISTERN_RETRY_SEALS = 3         # (0.105.35) the game refused a wall/floor closing the cistern this often: retired
CISTERN_RELINK_ROUNDS = 2       # (0.105.35) rounds of 3 lost lever links asked afresh before the cistern is retired


# (0.105.36 X1) the cistern's "shut it now" (open, not closed all round): a
# rule of its own, outside the cooldown and the action limit. (0.105.36 fix)
# Not EMERGENCY: a refusal (no lever linked, the pull failed) backs off as
# any refusal does, instead of being asked every cycle for ever
CISTERN_SHUT_RULE = "cistern_shut"
NO_COOLDOWN.add(CISTERN_SHUT_RULE)
LIMIT_EXEMPT.add(CISTERN_SHUT_RULE)
LOOP_EXEMPT.add(CISTERN_SHUT_RULE)
STEER_PROTECTED.add(CISTERN_SHUT_RULE)
CISTERN_WORDS = {"digging": "being dug", "building": "its floodgate and lever being built",
                 "linking": "its lever being linked", "opening": "its floodgate opening",
                 "plug": "its plug being dug", "filling": "filling", "hole": "its well's hole being dug",
                 "well": "its well being built"}


def _cistern_parts(s: dict, st: dict, proposals: list, notes: list | None = None) -> None:
    """(0.92.1) The parts the cistern's floodgate and lever wait for: DF builds
    them only from a floodgate and a mechanism the fort has, and linking the
    lever takes 2 more mechanisms. region2's floodgate waited two years for a
    floodgate nobody made. Ordered when none is free or on its way to the job
    and none is queued (the bridge counts them only in these two stages)."""
    stage = st.get("stage")
    notes = notes if notes is not None else []
    if stage == "well":
        # (0.99.2) the well over the cistern takes a block, a bucket and a rope
        # or chain like any well: region2's waited a game year for a rope
        # nobody made (ropes 0, chains 0, cloth 33)
        orders, need_shops, stuck = well_parts_plan(s)
        for recipe, why, extra in orders:
            proposals.append(Proposal("cistern_parts", {"type": "work_order", "recipe": recipe, "amount": 1, **extra},
                                      f"the cistern's well needs {why}: make one", 4, is_order=True))
        # (0.105.35) nothing waits for the player: the workshop dug and built by the AI
        open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
        if need_shops and not _workshops_busy(open_):
            proposals.append(Proposal("cistern_parts", {"type": "start_project", "kind": "workshops",
                                                        "shops": need_shops, "urgent": True},
                                      f"the cistern's well's parts are made at a {', '.join(need_shops)} workshop "
                                      "the fort lacks: dig and build it", 4))
        elif need_shops:
            notes.append(f"the cistern's well needs parts made at a {', '.join(need_shops)} workshop: built "
                         "once the workshops being dug are done")
        if stuck:
            notes.append("the cistern's well waits for " + "; ".join(stuck))
        return
    fg_free, fg_res = st.get("floodgates_free"), st.get("floodgates_reserved")
    # (0.118y) while it is dug already: it is wanted for certain, and a mason may take a month
    if ((stage == "digging" or stage == "building" and st.get("gate") == "planned") and isinstance(fg_free, int)
            and fg_free + int(fg_res or 0) == 0 and not queued(s, {"stone_floodgate"})):
        proposals.append(Proposal("cistern_parts", {"type": "work_order", "recipe": "stone_floodgate", "amount": 1},
                                  "the cistern's floodgate waits for a floodgate the fort doesn't have: "
                                  "a mason makes one", 4, is_order=True))
    mf = st.get("mechanisms_free")
    if not isinstance(mf, int) or stage not in ("building", "linking"):
        return
    # the lever, then its link ((0.109.2) or a built cistern's lost lever)
    need = 3 if st.get("lever") != "built" and (stage == "building" and st.get("lever") == "planned"
                                                or st.get("lever_linked") is False) else 2
    held = _d(st.get("mechanisms_held"))
    held_words = ", ".join(f"{n} {why}" for why, n in sorted(held.items())) if held else ""
    if mf < need and not queued(s, {"mechanisms"}):
        n = need - mf
        proposals.append(Proposal("cistern_parts", {"type": "work_order", "recipe": "mechanisms", "amount": n},
                                  f"the cistern's lever needs mechanisms ({mf} free"
                                  + (f"; {held_words}" if held_words else "") + f"): a mechanic makes {n}",
                                  4, is_order=True))




def _cistern_rule(s: dict, memory, cfg: dict, proposals: list, notes: list, rules_: dict) -> None:
    """Water step W2: the cistern (lua/ai-builder.lua cistern_step), built a
    step at a time once the AI decides the fort needs one, then kept filled
    (the floodgate opened under 3/7, shut at 6/7)."""
    w = _d(s.get("water"))
    st = w.get("cistern_status")
    # (0.104.145) what the brain knows that weighs the source the bridge picks:
    # the climate freezes (a surface pond is dry half the year), a danger in
    # the caverns (no tunnel to a cavern lake then)
    dangers = [x for x in _l(_d(s.get("deep")).get("dangers")) if isinstance(x, dict) and not x.get("caged")]
    prefs = {"freezes": bool(memory is not None and memory.climate_freezes),
             "cavern_danger": any("cavern" in str(x.get("layer") or "").lower() for x in dangers)}
    step = {"type": "cistern_step", "prefs": prefs}
    if cfg.get("water_drain_on") is False:
        step["drain"] = False
    if cfg.get("water_second_gate_on") is False:
        step["second_gate"] = False
    if cfg["cistern_tunnel_max"] != 30:              # (0.105.3) the reach the survey planned it with
        step["tunnel"] = int(cfg["cistern_tunnel_max"])
    if "far_reach" in _far_args(cfg):  # (0.105.38) a far pool's tunnel: up to this (-1: the map's width; 0: none)
        step["far_reach"] = _far_args(cfg)["far_reach"]
    from planner_wells_caverns import brook_arg
    step.update(brook_arg(cfg))
    # (fix148) the step's waits and the retire cap (a module of their own: planner_wells' size)
    from planner_cistern_wait import cistern_stalled, cistern_waits, cistern_retire as _cistern_retire
    if cfg["cistern_hold"]:
        # (0.104.144) the player: as built, the cistern doesn't work and would
        # flood the fort if it did. No step (the bridge holds it too) until it
        # is designed again
        if isinstance(st, dict):
            notes.append(f"the cistern is on hold for a new design (stage {st.get('stage')}, floodgate "
                         f"{st.get('gate') or '?'}): the AI leaves its floodgate shut")
            if st.get("gate") == "open":
                # the bridge's held step shuts it (31 Oct 20:54: opened and the
                # plug dug minutes before the hold)
                proposals.append(Proposal("cistern", dict(step),
                                          "the cistern is on hold and its floodgate is open: shut it", 1))
        return
    if isinstance(st, dict):
        if cfg.get("water_second_gate_on") is not False or st.get("second_gate") == "building":
            from planner_lake_cistern import second_gate_parts
            second_gate_parts(s, st, proposals, "cistern_parts")
        # (0.104.145) open and no longer closed all round (a dig beside the
        # shaft or tunnel): shut at once
        # (0.105.36 X1) its own rule, CISTERN_SHUT_RULE: never waits out the
        # cistern rule's cooldown after a routine step (priority 0: before
        # any other cistern step this cycle)
        # (0.109.2) or with water over it (the report's `leak_now`)
        from planner_cistern_wait import cistern_relink, cistern_shut_now
        shut_why = cistern_shut_now(st)
        if shut_why:
            proposals.append(Proposal(CISTERN_SHUT_RULE, {"type": "cistern_step", "shut": True}, shut_why, 0))
        cistern_relink(s, st, cfg, proposals, notes, Proposal)      # (0.109.2) a lost lever or link made again
        from planner_cistern_swim import swim_held, swim_word
        swim_word(s, st, cfg, proposals, Proposal)                  # (0.116) what swims where it is filled from
        if st.get("lever_linked") is False:
            _cistern_parts(s, dict(st, stage="linking"), proposals, notes)
        # (0.104.145) the leak guard shut it, or it isn't closed where the water goes
        # (0.105.35) nothing waits for the player: a cistern that leaked twice
        # (the bridge lets water in again once after the first, when dry and
        # closed all round) is retired by the AI, its floodgate shut, and the
        # next one planned elsewhere
        if st.get("leak"):
            gap_refused = (st.get("unsealed_why")
                           and int(st.get("unsealed_refusals") or 0) >= CISTERN_RETRY_SEALS)
            if int(st.get("leaks") or 1) >= 2:
                _cistern_retire(st, proposals, notes, Proposal("cistern", {"type": "cistern_step", "retire": True,
                                                      "why": f"leaked twice (at {st['leak']})"},
                                          f"water got out of the cistern again (over it at {st['leak']}): retire it, "
                                          "its floodgate shut for good; another cistern is planned elsewhere", 2))
            elif gap_refused:
                # (0.105.36 D3) it leaked through a gap the game won't let the
                # AI close: retired (the bridge walls a gap up after a leak)
                _cistern_retire(st, proposals, notes, Proposal("cistern", {"type": "cistern_step", "retire": True,
                                                      "why": f"leaked, could not be closed ({st['unsealed_why']})"[:120]},
                                          f"water got out of the cistern (over it at {st['leak']}) and the game won't "
                                          f"let the AI close it where it leaks ({st['unsealed_why']}; "
                                          f"{st.get('unsealed_refusals')} tries): retire it, its floodgate shut; "
                                          "another is planned elsewhere", 3))
            else:
                # (v35 fix) the step the bridge clears the leak in (the water
                # gone and closed all round) and carries on from: asked for,
                # every 2 days while the water still stands over it
                notes.append(f"water got out of the cistern (over it at {st['leak']}): its floodgate was shut. The AI "
                             "lets water in again once the water over it is gone and it is closed all round"
                             + (f" (it walls up the gap at {st['unsealed']} itself)" if st.get("unsealed") else "")
                             + "; a second leak retires it")
                proposals.append(Proposal("cistern", dict(step),
                                          f"the cistern leaked once (over it at {st['leak']}): its next step, once the "
                                          "water over it is gone and it is closed all round", 4))
            return
        if st.get("unsealed"):
            # (0.104.168) the AI walls the gaps up itself (cistern_step); the
            # player is asked only for a gap it can't close (water, a stair,
            # a wall that would cut a way), with the bridge's why
            # (0.105.35) a gap the game won't let it close: tried again, then
            # the cistern retired (no water ever let in) and another planned
            if st.get("unsealed_why") and int(st.get("unsealed_refusals") or 0) >= CISTERN_RETRY_SEALS:
                _cistern_retire(st, proposals, notes, Proposal("cistern", {"type": "cistern_step", "retire": True,
                                                      "why": f"could not be closed ({st['unsealed_why']})"[:120]},
                                          f"the cistern isn't closed where its water would go and the game won't let "
                                          f"the AI close it ({st['unsealed_why']}; {st.get('unsealed_refusals')} "
                                          "tries): retire it before any water comes in; another is planned elsewhere", 3))
                return
            if st.get("unsealed_why"):
                notes.append(f"the cistern isn't closed where its water would go ({st['unsealed_why']}): the AI tries "
                             f"again ({int(st.get('unsealed_refusals') or 1)} of {CISTERN_RETRY_SEALS}), then retires it "
                             "and plans another; no water comes in until then")
            else:
                notes.append(f"the cistern isn't closed where its water would go ({st['unsealed']}): the AI builds "
                             "a wall or floor there itself"
                             + (f" ({st['sealing']} placed, being built)" if st.get("sealing") else "")
                             + " and lets no water in until it is")
        if int(st.get("v") or 1) < 2:
            proposals.append(Proposal("cistern", dict(step),
                                      "the cistern is of the first design (its water could reach the fort under "
                                      "pressure): shut its floodgate and retire it; a new one is planned", 2))
            return
        # (0.104.141) the bridge gave up relinking (3 links lost): not a refused
        # step every few minutes. (0.105.35) nothing waits for the player: the
        # AI asks for the link afresh (another 3 tries), CISTERN_RELINK_ROUNDS
        # times, then retires the cistern (no water was ever let in) and plans another
        if (st.get("stage") == "linking" and int(st.get("relinks") or 0) >= 3 and not st.get("linked")
                and not st.get("link_pending")):
            why = f": {st.get('link_why')}" if st.get("link_why") else ""
            rounds = int(st.get("relink_rounds") or 0)
            if rounds < CISTERN_RELINK_ROUNDS:
                proposals.append(Proposal("cistern", {"type": "cistern_step", "relink": True},
                                          f"the cistern's lever link to its floodgate was lost 3 times{why}: ask for "
                                          f"it afresh (round {rounds + 1} of {CISTERN_RELINK_ROUNDS})", 4))
            else:
                _cistern_retire(st, proposals, notes, Proposal("cistern", {"type": "cistern_step", "retire": True,
                                                      "why": "its lever would not stay linked"},
                                          f"the cistern's lever won't stay linked to its floodgate{why} "
                                          f"({CISTERN_RELINK_ROUNDS} rounds of 3 links lost): retire it before any "
                                          "water comes in; another is planned elsewhere", 4))
            return
        # (fix148 W3) its source gone beside the plug before any water came in:
        # waited (the bridge counts the days), then retired as for a leak
        # (the bridge refused "the source is gone" every cycle for ever)
        if isinstance(st.get("source_gone"), int) and not isinstance(st.get("source_gone"), bool):
            if st.get("source_dead"):
                _cistern_retire(st, proposals, notes, Proposal(
                    "cistern", {"type": "cistern_step", "retire": True,
                                "why": f"its source is gone ({st.get('source_gone')} days)"},
                    f"the cistern's source ({st.get('source') or '?'}) is gone beside its plug for "
                    f"{st.get('source_gone')} days, before any water came in: retire it; another is planned "
                    "elsewhere", 4))
            else:
                notes.append(f"the cistern's source ({st.get('source') or '?'}) is gone beside its plug "
                             f"({st.get('source_gone')} day(s) so far): the AI waits for it, then retires the "
                             "cistern and plans another")
            return
        # (0.118y) its plug is what dig-now never digs (a tree's root), and a miner would drown there: another place
        fail = _d(st.get("plug_fail"))
        if st.get("stage") == "opening" and fail.get("dead") is True:
            _cistern_retire(st, proposals, notes, Proposal(
                "cistern", {"type": "cistern_step", "retire": True, "why": f"its plug can't be dug ({fail.get('why')})"[:110]},
                f"the cistern's plug can't be dug ({fail.get('why')}), before any water came in: retire it; another is "
                "planned elsewhere", 4))
            return
        if cistern_stalled(st, proposals, notes, Proposal):         # (0.119) open to its water, and none comes in
            return
        if swim_held(st):
            notes.append(f"the cistern ({st.get('depth') or 0}/7 deep): {swim_held(st)}; its watch opens it again")
            return
        if st.get("stage") != "done" and cistern_waits(st):
            # (fix148 W1) its step only waits (dug, built, linked, its well's
            # hole, its well): not asked every cycle (C: 163 times in 7 h); the
            # stuck sweep asks it past its timeout and gives it up (a dig at "69
            # tiles left" for 2 h on F)
            notes.append(f"the cistern: {CISTERN_WORDS.get(st.get('stage'), st.get('stage'))} "
                         f"({cistern_waits(st)}): the AI waits for the dwarves")
            _cistern_parts(s, st, proposals, notes)
        elif st.get("stage") != "done":
            notes.append(f"the cistern: {CISTERN_WORDS.get(st.get('stage'), st.get('stage'))}"
                         + (f", {st.get('depth')}/7 deep" if st.get("depth") else "")
                         + (f"; its water from the {st.get('source')}"
                            + (f" {st['intake_elevation'] - st['elevation']} level(s) up, down a shaft through a diagonal step"
                               if st.get("shaft") and isinstance(st.get("intake_elevation"), int)
                               and isinstance(st.get("elevation"), int) else "")
                            if st.get("source") else ""))
            proposals.append(Proposal("cistern", dict(step),
                                      f"the cistern: {CISTERN_WORDS.get(st.get('stage'), 'next step')}: the next step", 4))
            _cistern_parts(s, st, proposals, notes)
        elif (st.get("feed_blocked") and st.get("gate") == "open" and st.get("lever_linked") is not False
              and (st.get("depth") or 0) < 3):
            proposals.append(Proposal("cistern", dict(step), "finish opening both cistern gates to refill it", 4))
        elif st.get("lever_linked") is False and ((st.get("gate") == "shut" and (st.get("depth") or 0) < 3)
                                                 or (st.get("gate") == "open" and (st.get("depth") or 0) >= 6)):
            # (fix148 W3) the bridge pulls only a lever linked to the floodgate
            # (it said "built and full enough" and the brain asked for ever)
            notes.append(f"the cistern is {st.get('depth') or 0}/7 deep, its floodgate {st.get('gate')}, and no lever "
                         "is linked to it: the AI can't " + ("refill it" if st.get("gate") == "shut" else "shut it"))
        elif (st.get("gate") == "shut" and (st.get("depth") or 0) < 3) or (st.get("gate") == "open" and (st.get("depth") or 0) >= 6):
            # (r33b) paced (planner_cistern_pull); stuck after 3 asks with the
            # floodgate as it was: pulled at once (shut: cistern_shut, the
            # dwarves' pulls taken away first; open: the done step's instant pull)
            from planner_cistern_pull import cistern_pull_plan
            how = cistern_pull_plan(s, st, memory, notes)
            if how == "wait":
                return
            if how == "instant" and st.get("gate") == "open":
                proposals.append(Proposal("cistern", {"type": "cistern_step", "shut": True},
                                          f"the cistern is {st.get('depth')}/7 deep and no dwarf pulled its lever: "
                                          "shut the floodgate at once", 4))
                return
            if how == "instant":
                step["instant"] = True
            proposals.append(Proposal("cistern", dict(step),
                                      f"the cistern is {st.get('depth')}/7 deep: "
                                      + ("open the floodgate to refill it" if st.get("gate") == "shut" else "shut the floodgate")
                                      + (" at once (no dwarf pulled its lever)" if how == "instant" else ""), 4))
        elif (st.get("drain_pending") and st.get("gate") == "shut" and not st.get("pull_pending")
              and cfg.get("water_drain_on") is not False):
            proposals.append(Proposal("cistern", dict(step), "the filled cistern's overflow can be dug with its gate shut", 5))
        return
    plan = _d(w.get("cistern"))
    if not plan or plan.get("none") or not rules_.get("water_works", True):
        return
    citizens = int(_d(s.get("dwarves")).get("total") or 0)
    open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
    cpop = cistern_pop(_traits(s) if isinstance(s.get("settings"), dict) else {}, cfg)   # (0.96) Engineering
    if young_fort(s, cfg) or cpop is None or citizens < cpop or len(open_) >= (_d(s.get("projects")).get("max_open") or 2):
        return
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return
    from planner_well_truth import wells_giving        # (0.110 1.13) one that gives water, not only built
    wells = wells_giving(s, cfg)
    bodies = [b for b in _l(w.get("bodies")) if isinstance(b, dict)]
    near = [b for b in bodies if b.get("kind") in ("surface", "pool", "river")]
    all_stagnant = bool(near) and all((b.get("stagnant_share") or 0) >= 90 for b in near)
    why = ("the fort has no well that gives water" if not wells
           else "surface water freezes in winter" if memory is not None and memory.climate_freezes
           else "the water near the fort is stagnant" if all_stagnant and not plan.get("stagnant") else "")
    if not why:
        return
    # (0.104.145) the source the bridge chose, and what it weighed
    seen = _d(plan.get("considered"))
    others = ", ".join(f"{k} {v}" for k, v in sorted(seen.items(), key=lambda kv: kv[1]) if k != plan.get("source"))
    via = (f" {plan['intake_elevation'] - plan['elevation']} level(s) up, down a shaft through a diagonal step"
           if plan.get("shaft") and isinstance(plan.get("intake_elevation"), int) and isinstance(plan.get("elevation"), int)
           else "")
    proposals.append(Proposal("cistern", dict(step),
                              f"{why}: dig a 5x5 cistern at elevation {plan.get('elevation')}, filled from the "
                              f"{plan.get('source')}{via} through a {plan.get('tunnel')}-tile tunnel and a floodgate, "
                              "a well over it"
                              + (f" (chosen over: {others}; lower is better)" if others else "")
                              + (f" ({plan['source_why']})" if plan.get("source_why") else ""), 5))
