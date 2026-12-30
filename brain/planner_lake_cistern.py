"""(0.110 2.1) Water that stays: the reserve, a sealed cistern beside the cavern lake with a well of its own over it
(lua/ai-lake-cistern.lua: how it is built and why it is safe). Asked for as soon as the survey knows a fresh cavern
lake, so that it stands full before the first winter; the game's side digs it a step at a time. Here: whether it is
begun, its parts, its next step, leave to open the cavern (the Rules' switch, as for the cavern well), and the bucket
tank given up once the reserve holds water.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import LOOP_EXEMPT, Proposal, abs_tick, player_rules, queued, TICKS_PER_DAY

__all__ = ["CONFIG", "RULE", "reserve_rule", "reserve_off", "tank_rule", "reserve_holds", "reserve_coming", "reserve_stage"]

RULE = "water_reserve"
CONFIG = {
    "water_on": True,
    "water_well_truth_on": True,             # 1.13: "a well" is one that gives water
    "water_shaft_reach_on": True,            # 2.1: the shaft's hatch by whether a beast could be there in time
    "water_shaft_spell_on": False,           # (0.119 n4) one cavern well open two days over a great beast 65 tiles off for a thirsty patient; without it thirst opens nothing over one; on trial (switches_off.TRIAL)
    "water_reserve_on": True,                # 2.1: the sealed cistern beside the cavern lake; its four scenes passed by 29 Dec (docs/unseen.md); full, nobody watches its lake
    "water_said_once_on": True,              # a fact of the map said once
    "water_reserve_seal_on": True,           # (0.111) once full, its way to the lake is walled up from the inside (part of the reserve)
    "water_brook_on": False,                 # (0.111) the winter cistern fed by a brook one tile wide; on trial (switches_off.TRIAL)
    "water_pool_cistern_on": False,          # (0.118) the first winter's cistern let full from a small surface pool instead of by bucket; on trial (switches_off.TRIAL)
    "water_bucket_once_on": True,            # (0.118) a bucket cistern that never filled: no second one, and its haulers go back to work
    "water_swim_on": True,                   # (0.116) an ordinary cistern's floodgate shut while a danger swims near it (3 days at most)
    "water_swim_hold_on": False,             # (0.116) as long as it swims there, and its plug waits; on trial (switches_off.TRIAL)
    "water_well_parts_on": True,             # (0.111) a placed well's parts by buildingplan's own list
    "water_two_layers_on": True,             # 2.1: a second cavern well into another layer where no reserve can be
    "water_layers_alone_on": False,          # (0.118) ...and where the reserve is switched off; on trial (switches_off.TRIAL)
    "water_reserve_min_pop": 12,             # citizens before it is begun (7 founders have a fort to dig first)
    "water_reserve_stall_days": 28,          # the dig unmoved this long: said, with what is left
    "water_reserve_cooldown_ticks": 300,
    "water_reserve_parts_cooldown_ticks": 1200,
}
# (r3) its steps are many by nature (a level of the shaft each, up to 60) and one of them closes a way up from the
# cavern: never counted as a loop. One that changes nothing rests by the effect ledger (effect_ledger.HOLD).
LOOP_EXEMPT.add(RULE)
# (0.111) from its first filling on (`floor` tells a depth only then): its well stands and draws in each of them
FULL_STAGES = ("filling", "drain", "down", "wall", "unwall", "floor", "done")
HOLDS = 3                                    # sevenths a well draws from


def second_gate_parts(s: dict, status: dict, proposals: list, rule: str) -> None:
    short = status.get("second_need")
    if isinstance(short, int) and short > 0 and not queued(s, {"mechanisms"}):
        proposals.append(Proposal(rule, {"type": "work_order", "recipe": "mechanisms", "amount": short},
                                  "the second floodgate and its own lever need mechanisms", 3, is_order=True))
    if status.get("second_floodgate") and not queued(s, {"stone_floodgate"}):
        proposals.append(Proposal(rule, {"type": "work_order", "recipe": "stone_floodgate", "amount": 1},
                                  "the high water intake needs a second floodgate", 3, is_order=True))


def _on(cfg) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_reserve_on") is True and conf_soft(cfg, "water_on") is not False


def _row(s: dict) -> dict:
    return _d(s.get("lake_cistern"))


def reserve_stage(s: dict) -> str:
    return str(_row(s).get("stage") or "")


def reserve_holds(s: dict) -> bool:
    """It stands and a bucket finds water in it."""
    r = _row(s)
    return r.get("stage") in FULL_STAGES and isinstance(r.get("depth"), int) and r["depth"] >= HOLDS \
        and r.get("well_built") is not False


def reserve_coming(s: dict) -> bool:
    return (reserve_stage(s) not in ("", "done", "capping", "capped") and not reserve_holds(s)) or bool(_row(s).get("searching"))


def _lakes(s: dict) -> list:
    out = []
    for b in _l(_d(s.get("water")).get("waters")):
        b = _d(b)
        if b.get("kind") == "cavern" and not b.get("salt_share") and isinstance(b.get("tiles"), int) and b["tiles"] >= 200:
            out.append(b)
    return out


def _leave(s: dict, cfg: dict) -> tuple[bool, str]:
    """May its plug open the cavern now? A cavern the dwarves know: yes. One nobody has seen: as the Rules say; at
    "ai" yes too: what is opened is a hole under water behind a gate, no way for anybody to walk.
    Asked of the very lake it was planned at: the survey's nearest one may lie in another cavern."""
    if player_rules(s)["open_caverns"] != "never":
        return True, ""
    r = _row(s)
    layers = [x for x in _l(_d(s.get("map")).get("layers")) if isinstance(x, dict) and str(x.get("name") or "").startswith("Cavern")]
    if not reserve_stage(s):                       # not begun: some lake worth looking at
        lakes = [b for b in _lakes(s)]
        if any(_known(layers, b.get("cavern"), _d(b.get("nearest")).get("z")) for b in lakes):
            return True, ""
        return False, "its lake lies in a cavern no dwarf has seen, and the Rules tab says never to open one"
    if _known(layers, r.get("cavern"), r.get("lake_z")):
        return True, ""
    return False, (f"its lake lies in {r.get('cavern') or 'a cavern'}, which no dwarf has seen, and the Rules tab says "
                   "never to open one")


def _known_caverns(s: dict) -> list:
    """The caverns of the lakes a dwarf has seen, for the search under "never" (r3: it took the lake of another cavern,
    and the whole work was dug to stand dry at its plug)."""
    layers = [x for x in _l(_d(s.get("map")).get("layers")) if isinstance(x, dict) and str(x.get("name") or "").startswith("Cavern")]
    return sorted({b["cavern"] for b in _lakes(s) if isinstance(b.get("cavern"), str)
                   and _known(layers, b["cavern"], _d(b.get("nearest")).get("z"))})


def _known(layers: list, name, z) -> bool:
    """That cavern was found by the dwarves. One the map's layers don't tell: no."""
    hit = next((x for x in layers if x.get("name") == name), None)
    if hit is None and isinstance(z, int):
        hit = next((x for x in layers if isinstance(x.get("z_bottom"), int) and isinstance(x.get("z_top"), int)
                    and x["z_bottom"] <= z <= x["z_top"]), None)
    return hit is not None and hit.get("discovered") is not False


FOUNDERS = 7


def _due_pop(s: dict, memory, cfg: dict) -> int:
    """The dwarves it waits for. From the first summer on the founders dig it themselves where the water freezes: about
    100 tiles, a gate, a lever and a well take a season, and it must stand full before the ice."""
    want = int(cfg.get("water_reserve_min_pop") or 0)
    if _d(s.get("date")).get("season") in ("summer", "autumn"):
        from planner_wells_winter import climate_freezes_now
        if climate_freezes_now(s, memory, cfg):
            return min(want, FOUNDERS)
    return want


def _hurry(s: dict, memory, cfg: dict) -> bool:
    """Autumn or winter, the water freezes and nothing gives water in winter yet."""
    if _d(s.get("date")).get("season") not in ("autumn", "winter"):
        return False
    from planner_wells_winter import winter_water_need
    return bool(winter_water_need(s, memory, cfg))


WORDS = {"dig": "being dug", "gate": "its gate being built", "link": "its gate being linked", "try_open": "its gate being tried",
         "tunnel": "its tunnel being dug towards the lake behind its gate",
         "try_shut": "its gate being tried", "shaft": "its well shaft being dug", "top": "its stair being taken away",
         "floor": "its stair being floored over", "well": "its well being built", "plug": "dry, about to be let fill",
         "drain": "full, the landing under its stair falling dry", "down": "full, its stair opened for the masons",
         "wall": "full, its way to the lake being walled up", "unwall": "low, the wall towards the lake being taken down",
         "filling": "filling", "done": "full", "capping": "being closed", "capped": "closed"}


def reserve_off(s: dict, ctx, proposals: list, notes: list) -> None:
    """Switched off (the reserve alone, or the whole feature: its `off` hook): its gate shut, and kept so by the game's
    side. An open one, or one that may open again by itself."""
    r = _row(s)
    if r.get("stage") in ("filling", "drain", "done") and "error" not in r and r.get("gate") == "none" and r.get("sealed") is not True:
        proposals.append(Proposal(RULE, {"type": "lake_cistern", "close": True},      # (0.117) no gate, no wall: its shaft is a way up
                                  "the reserve beside the cavern lake is switched off and its gate is gone: its well is closed", 2))
    elif r.get("stage") and "error" not in r and (r.get("gate") == "open" or (r["stage"] == "filling" and not r.get("off"))):
        proposals.append(Proposal(RULE, {"type": "lake_cistern", "close": True},
                                  "the reserve beside the cavern lake is switched off: its gate is shut", 2))
    elif "error" not in r and (r.get("stage") in ("down", "wall", "unwall", "capping") or r.get("stage") == "floor" and isinstance(r.get("depth"), int)):
        proposals.append(Proposal(RULE, {"type": "lake_cistern", "close": True},
                                  "the reserve beside the cavern lake is switched off: its way down is closed first", 2))
    if r.get("tanks_off"):
        proposals.append(Proposal("water_tanks", {"type": "lake_cistern", "tanks": "on"},
                                  "the reserve is switched off: the bucket tanks are filled again", 3))


def tank_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The bucket tanks (a pond zone under a well, filled by one hauler's trips for years) given up once the reserve is
    full, and filled again when it gives no water for a week: thirst wins."""
    r, ext = _row(s), getattr(ctx.memory, "ext", None)
    if not r.get("stage") or not isinstance(ext, dict) or not _on(ctx.cfg):
        return
    b, now = ext.setdefault("water", {}), abs_tick(s)
    if not reserve_holds(s):
        b.setdefault("dry_since", now)
    else:
        b.pop("dry_since", None)
    dry = b.get("dry_since")
    if r.get("tanks_off") and isinstance(dry, int) and (now - dry >= 7 * TICKS_PER_DAY or now < dry):
        proposals.append(Proposal("water_tanks", {"type": "lake_cistern", "tanks": "on"},
                                  "the reserve gives no water: the bucket tanks are filled again", 3))
    elif (r["stage"] == "done" and reserve_holds(s) and r["depth"] >= (5 if r.get("seal") else 6) and isinstance(r.get("tanks"), int)
          and r["tanks"] > 0):
        proposals.append(Proposal("water_tanks", {"type": "lake_cistern", "tanks": "off"},
                                  f"the reserve is full: {r['tanks']} bucket tank(s) are no longer filled, the haulers go "
                                  "back to work", 5))


def reserve_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_water_said import say_fact
    from util import conf_soft
    cfg, memory = ctx.cfg, ctx.memory
    if not _on(cfg):
        reserve_off(s, ctx, proposals, notes)
        return
    if not isinstance(s.get("lake_cistern"), dict) or "error" in _row(s):
        return
    r, stage = _row(s), reserve_stage(s)
    if stage == "capped":
        say_fact(s, memory, notes, "reserve_capped", "the reserve beside the cavern lake lost its gate: its well is "
                 "taken down and floored over", cfg=cfg)
        return
    step = {"type": "lake_cistern"}
    if cfg.get("water_second_gate_on") is False:
        step["second_gate"] = False
    if "second_gate" not in step or r.get("second_gate") == "building":
        second_gate_parts(s, r, proposals, "water_reserve_parts")
    seal = conf_soft(cfg, "water_reserve_seal_on") is not False
    if seal:
        step["seal"] = True
    if not stage:
        if r.get("none"):
            say_fact(s, memory, notes, "reserve_none", f"no reserve beside a cavern lake: {str(r['none'])[:260]}", cfg=cfg)
            if 0 <= abs_tick(s) - int(r.get("none_at") or 0) < 112 * TICKS_PER_DAY:
                return
        if not player_rules(s).get("water_works", True) or not _lakes(s):
            return
        pop = _d(s.get("dwarves")).get("total") or 0
        if not isinstance(pop, int) or pop < _due_pop(s, memory, cfg):
            return
        if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
            return
        ok, why = _leave(s, cfg)
        if not ok:
            say_fact(s, memory, notes, "reserve_leave", f"no reserve beside the cavern lake: {why}", cfg=cfg)
            return
        if player_rules(s)["open_caverns"] == "never" and _known_caverns(s):
            step["caverns"] = _known_caverns(s)
        if r.get("searching"):
            say_fact(s, memory, notes, "reserve_search", "the reserve beside the cavern lake: a place is looked for, a "
                     "slice a call", days=28, cfg=cfg)
        proposals.append(Proposal(RULE, step, "water that stays: a sealed cistern beside the cavern lake, filled once "
                                  "through a gate, with a well of its own: a beast in the cavern or the ice takes "
                                  "nothing from it", 4))
        return
    # the parts, ahead of the dig's end: a floodgate, 3 mechanisms (lever and link), a block, bucket and chain (the well rule's)
    if stage in ("dig", "gate"):
        st = _d(s.get("stocks"))
        if stage == "gate" and r.get("gate") in ("none", "planned") and r.get("floodgates_free") == 0 \
                and not r.get("floodgates_reserved") and not queued(s, {"stone_floodgate"}):
            proposals.append(Proposal("water_reserve_parts", {"type": "work_order", "recipe": "stone_floodgate", "amount": 1},
                                      "the reserve waits for a floodgate and the fort has none", 3, is_order=True))
        mech = st.get("mechanisms")
        if isinstance(mech, int) and mech < 3 and not queued(s, {"mechanisms"}):
            proposals.append(Proposal("water_reserve_parts", {"type": "work_order", "recipe": "mechanisms", "amount": 3 - mech},
                                      "the reserve's lever and its link want 3 mechanisms", 3, is_order=True))
    # (0.111) its well's parts: nobody ordered them (the well rule looks at well levels alone)
    if stage in ("shaft", "top", "floor", "well") and not isinstance(r.get("depth"), int) and r.get("well_built") is not True:
        _reserve_well_parts(s, cfg, r, proposals, notes)
    words = WORDS.get(stage, stage)
    if isinstance(r.get("depth"), int):
        words += f", {r['depth']}/7"
    if r.get("held") and stage == "filling":
        words += f"; its gate is shut: {str(r['held'])[:80]}"
    say_fact(s, memory, notes, "reserve", f"the reserve beside the cavern lake: {words}"
             + (f" ({r['left']} tiles left)" if isinstance(r.get("left"), int) else ""), days=28, sig=f"{stage} {r.get('held') or ''}",
             cfg=cfg)
    if r.get("seal") and r.get("wet"):
        words += f" ({r['wet']}/7 still)"
    walled = r.get("sealed") is True
    if stage == "done" and walled and r.get("gate") == "none" and reserve_holds(s) and not r.get("below"):
        return                                 # never filled again, and it still gives
    unproved = r.get("seal") is True and not walled and seal          # full, and only a gate between it and the lake
    if stage == "done" and (r.get("gate") == "shut" or walled) and not unproved and not r.get("below") and r.get("well_built") is not False and (r.get("depth") if isinstance(r.get("depth"), int) else 7) >= 4:
        return
    if stage in ("dig", "tunnel") and isinstance(r.get("left"), int) and r["left"] > 0 and not _stalled(s, memory, r, cfg, notes):
        return
    if stage in ("plug", "filling", "done", "drain"):
        ok, why = _leave(s, cfg)
        if ok:
            step["open_caverns"] = True
        elif stage == "plug" or stage == "done" and not (walled and r.get("gate") == "none") and not unproved and not r.get("below") and (walled or r.get("gate") == "shut") \
                and r.get("well_built") is not False:
            say_fact(s, memory, notes, "reserve_leave", f"the reserve stands {'dry' if stage == 'plug' else 'low'}: {why}", cfg=cfg)
            return
    # the stair about to be taken away, a gate that stands open: every cycle counts
    if stage == "capping":
        step["shut"] = True                     # a way up from the cavern being closed: no hold is for it
    pri = 2 if stage in ("filling", "capping", "drain", "down", "wall", "unwall") or isinstance(r.get("depth"), int) and (stage == "floor" or r.get("below")) \
        or r.get("gate") == "open" or stage == "done" and r.get("gate") == "none" and not walled else 3 if _hurry(s, memory, cfg) else 4
    proposals.append(Proposal(RULE, step, f"the reserve beside the cavern lake: {words}: the next step", pri))


def _reserve_well_parts(s: dict, cfg: dict, r: dict, proposals: list, notes: list) -> None:
    from planner_wells import well_parts_plan
    from planner_wells_parts import well_lacks
    lacks = well_lacks(s, [{"phase": "furnish", "furnish": {"placed": 1}}], cfg) if r.get("well_placed") else None
    orders, _shops, stuck = well_parts_plan(s, cfg, lacks)
    for recipe, why, extra in orders:
        proposals.append(Proposal("water_reserve_parts", {"type": "work_order", "recipe": recipe, "amount": 1, **extra},
                                  f"the reserve's well needs {why}: make one", 3, is_order=True))
    if stuck:
        notes.append("the reserve's well waits: it needs " + "; ".join(stuck))


def _stalled(s: dict, memory, r: dict, cfg: dict, notes: list) -> bool:
    """The dig looked at again (marks the game dropped are set again) once a week; unmoved for long: said."""
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return True
    b, now = ext.setdefault("water", {}).setdefault("reserve", {}), abs_tick(s)
    if r["stage"] == "tunnel" and b.get("stage") != "tunnel":      # (r3) its gate has just opened: marked now, not in a week
        b["stage"], b["left"], b["at"], b["asked"] = "tunnel", r["left"], now, now
        return True
    b["stage"] = r["stage"]
    if b.get("left") != r["left"]:
        b["left"], b["at"], b["asked"] = r["left"], now, now
    days = (now - int(b.get("at") or now)) // TICKS_PER_DAY
    if days >= int(cfg.get("water_reserve_stall_days") or 28):
        from planner_water_said import say_fact
        say_fact(s, memory, notes, "reserve_stalled", f"the reserve's dig has not moved for {days} days, {r['left']} "
                 "tiles left: no miner comes to it", days=28, cfg=cfg)
    if now - int(b.get("asked") or 0) >= 7 * TICKS_PER_DAY:
        b["asked"] = now
        return True
    return False
