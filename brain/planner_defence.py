"""(0.110 5.2-5.5) The defence's own works: a refuge that holds, a second line behind every way in, the archers'
room, a bolt thrower, and a wall opened from outside answered and closed.

The night of 24 Dec: 334 refusals of a shelter away from a great danger against 2 (no drink on any level far
from it), no second line anywhere, no ballista in 24 fort-years (no 5x5 of free floor behind an opening, and
nobody dug one). lua/ai-defence-works.lua finds the places and builds, one step a call; here is who gets what,
when, and what the refuge is used for.

  works_rule    in quiet times (planner_siege_lane.lane_quiet) the next step of each work; the mechanisms,
                engine parts they lack; the refuge's piles linked again when low, and each season
  refuge_pick   a great danger or a siege on the map and the refuge has its bridge, drink and meals for those
                who hide: the shelter is its hall (planner_shelter asks first); never past an intruder
  with_lead     a danger OUTSIDE has its way to the gate still before it: half of that counts for the
                civilians' walk (237 of the 334 said "none the civilians surely reach first", most of them
                with the beast far off on the map)
  breach_rule   a new hole in the fort while invaders are about (lua/ai-defence-breach.lua): the squads to its
                inner side; closed with a wall once they are gone; no gate is built into it meanwhile
"""
from __future__ import annotations

import planner_guard_first as guard_first
from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, can_post, queued, young_fort
from util import int_or_none as _int, is_int as _is_int

from planner_bolt_store import CONFIG as BOLT_STORE_CONFIG

__all__ = ["CONFIG", "section", "work", "line_at", "works_rule", "refuge_row", "refuge_holds", "refuge_pick", "with_lead",
           "breach_rule", "breach_filter", "switch_rule", "off", "traps_rule", "stays_words"]

CONFIG = {
    **BOLT_STORE_CONFIG,               # (0.119) the siege store of bolts
    "defence_on": True,
    "defence_audit_on": True,          # 3.8  what waits and why; a join counts only where a dwarf can walk
    "defence_audit_days": 60,
    "defence_refuge_on": False,         # 5.2
    "defence_refuge_min_citizens": 25,
    "defence_refuge_cooldown_ticks": 300,
    "defence_refill_cooldown_ticks": TICKS_PER_DAY,
    "defence_line_on": False,           # 5.3
    "defence_line_min_citizens": 15,
    "defence_line_cooldown_ticks": 300,
    "defence_siegeway_on": False,       # (0.114) in a siege one way open as far as its raised second line (lua/ai-siege-way.lua); needs defence_line_on
    "defence_archers_on": True,         # 5.4
    "defence_archers_min_citizens": 30,
    "defence_room_cooldown_ticks": 300,
    "defence_bolts_cooldown_ticks": 1200,
    "defence_parts_cooldown_ticks": TICKS_PER_DAY,
    "defence_breach_on": True,          # 5.5
    "defence_breach_cooldown_ticks": 100,
    "defence_mend_cooldown_ticks": 300,
    "defence_mend_fast_on": True,       # (0.113) a plain wall at once, before other work, looked at in the game until it stands
    "defence_cages_cooldown_ticks": TICKS_PER_DAY,
    "defence_sneaks_on": True,          # 5.6  a lone thief or were is no siege; a few cage traps inside each main gate
    "defence_loaded_on": True,          # (0.114 5.4) the AI's bolt thrower is set to be kept loaded (it is built "not in use")
    "defence_fire_on": True,            # Fire only at a seen invasion with the gates shut and the fort's people inside.
    "defence_feed_on": True,            # (0.118n2) one stack at a time that no squad may claim, till the bolt thrower holds 50; its loading first
    "defence_cages_a_gate": 3,
    "defence_cages_retry_days": 56,
    "defence_traps_on": True,           # (0.112 5.6) sprung traps loaded and cleaned: seen, and first after a week
    "defence_traps_days": 7,
    "defence_traps_cooldown_ticks": 3 * TICKS_PER_DAY,
}
SWITCHES = ("audit", "refuge", "line", "archers", "breach", "sneaks", "siegeway", "loaded", "fire", "feed")
SEASON = 84 * TICKS_PER_DAY
WAIT_ASK = TICKS_PER_DAY               # a step under way is looked at again once a day


def section(s: dict) -> dict:
    d = s.get("defence")
    return d if isinstance(d, dict) and "error" not in d and "defence" not in _d(s.get("_errors")) else {}


def _works(s: dict) -> list:
    return [w for w in _l(section(s).get("works")) if isinstance(w, dict)]


def work(s: dict, kind: str) -> dict | None:
    return next((w for w in _works(s) if w.get("kind") == kind), None)


def _spot(e: dict) -> str:
    return f"{e.get('x')},{e.get('y')},{e.get('z')}"


def _near(a: dict, b: dict, far: int = 3) -> bool:
    try:
        return abs(a["z"] - b["z"]) <= 1 and max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) <= far
    except (KeyError, TypeError):
        return False


def _at_of(w: dict) -> dict:
    try:
        x, y, z = (int(v) for v in str(w.get("spot")).split(","))
        return {"x": x, "y": y, "z": z}
    except ValueError:
        return {}


def work_at(s: dict, kind: str, e: dict) -> dict | None:
    """This kind's work of the way in `e` (a wall built moves an entrance's first tile a little)."""
    return next((w for w in _works(s) if w.get("kind") == kind and _near(_at_of(w), e)), None)


def line_at(s: dict, e: dict) -> dict | None:
    return work_at(s, "line", e)


def _refused(s: dict, wid: str) -> str:
    no = _d(section(s).get("refused"))
    r = _d(no.get(wid))
    if not r and ":" in wid:              # (0.112) a way in whose first tile moved with its gate: the same ground
        kind, spot = wid.split(":", 1)
        r = next((_d(v) for k, v in no.items() if str(k).startswith(kind + ":") and _near(_at_of({"spot": str(k).split(":", 1)[1]}), _at_of({"spot": spot}))), {})
    return str(r.get("why") or "refused") if (_int(r.get("retry_days")) or 0) > 0 else ""


# --- the switches ------------------------------------------------------------------------------

def switch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = section(s)
    if not sec:
        return
    have = _d(sec.get("switches"))
    want = {k: bool(ctx.cfg.get(f"defence_{k}_on", True)) for k in SWITCHES}
    if any((have.get(k) is True) != v for k, v in want.items()):
        proposals.append(Proposal("defence_switch", {"type": "defence_switch", "switches": want},
                                  "the defence's switches as the settings have them", 6))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    """`defence_on` False: every package's switch off on the game's side too (its bridges are let down once)."""
    if any(v is True for v in _d(section(s).get("switches")).values()):
        proposals.append(Proposal("defence_switch", {"type": "defence_switch", "switches": {k: False for k in SWITCHES}},
                                  "the defence's works are switched off: their bridges are let down and left alone", 1))


def _live(s: dict, name: str) -> bool:
    """The game's side has this package on (its bridges are watched): nothing is built before."""
    return _d(section(s).get("switches")).get(name) is True


# --- the works -----------------------------------------------------------------------------------

def hiders(s: dict) -> int:
    """Those a refuge is for: everybody in no squad."""
    dw = _d(s.get("dwarves"))
    return max(0, (_int(dw.get("total")) or 0) - (_int(dw.get("in_squads")) or 0))


def _step(s, ctx, m, proposals, rule, w, act, what, prio) -> bool:
    """The next step asked for; one under way looked at once a day. True: something of it is going on."""
    now = ctx.now
    if w and w.get("wait"):
        asked = _d(m.get("asked")).get(rule)
        if _is_int(asked) and 0 <= now - asked < WAIT_ASK:
            return True
    m.setdefault("asked", {})[rule] = now
    proposals.append(Proposal(rule, {"type": "defence_work", **act}, what + (f" ({w['stage']})" if w and w.get("stage") else ""), prio))
    return True


def _parts(s: dict, proposals: list, recipe: str, n: int, why: str) -> None:
    if n > 0 and not queued(s, {recipe}) and not any(_d(p.action).get("recipe") == recipe for p in proposals):
        proposals.append(Proposal("defence_parts", {"type": "work_order", "recipe": recipe, "amount": n}, why, 5, True))


def _mechanisms(s: dict, proposals: list, w: dict, what: str) -> bool:
    """False: it waits for mechanisms (ordered)."""
    need = _int(w.get("mechanisms")) or 0
    free = _int(_d(s.get("entrances")).get("free_mechanisms"))
    if not need or free is None or free >= need:
        return True
    _parts(s, proposals, "mechanisms", need - free, f"{what} wants {need} mechanism(s) for its bridge's lever, {free} free")
    return free >= 1 and w.get("stage") != "link"


def _gated(e: dict) -> bool:
    return bool(e.get("sealed")) and e.get("kind") == "surface"


def _bridged(e: dict) -> bool:
    return any(isinstance(g, dict) and g.get("kind") == "bridge" for g in _l(e.get("equipment")) + _l(e.get("outer")))


def works_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_bolt_store import rule as store_rule
    from planner_siege_lane import _links_short, lane_quiet
    store_rule(s, ctx.cfg, proposals, ctx.memory, engines_only=True)
    sec, cfg = section(s), ctx.cfg
    if not sec or young_fort(s, cfg) or not lane_quiet(s, ctx.memory, ctx.traits, cfg):
        return
    if _d(getattr(ctx, "rules", None)).get("fortify_entrances") is False:
        return
    m = ctx.memory.ext.setdefault("defence", {})
    ways = [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and _is_int(e.get("x"))]
    short = _links_short(s)
    if cfg["defence_line_on"] and _live(s, "line") and ctx.citizens >= cfg["defence_line_min_citizens"] and not short:
        for e in ways:
            if not _gated(e) or _bridged(e) or e.get("deep_road") or e.get("gatehouse") in ("possible", "wagon"):
                continue                        # (a gatehouse to come is the gates' own rule's)
            w = line_at(s, e)
            if w and (w.get("state") == "ready" or w.get("given_up")):
                continue
            wid = f"line:{_spot(e)}"
            if not w and _refused(s, wid):
                continue
            where = f"the way in at x{e['x']} y{e['y']}"
            if w and not _mechanisms(s, proposals, w, f"the second line behind {where}"):
                break
            _step(s, ctx, m, proposals, "defence_line", w, {"kind": "line", "spot": (w or {}).get("spot") or _spot(e)},
                  f"a second line behind {where}: a drawbridge across the narrowest place inside, cage traps before it "
                  "(a beast that breaks the hatch gets no further)", 5)
            break
    _refuge(s, ctx, m, proposals, notes, short)
    _archers(s, ctx, m, proposals, notes, ways)
    _cages(s, ctx, m, proposals, ways)


def _cages(s, ctx, m, proposals, ways) -> None:
    """(5.6) A few cage traps inside each main gate that has its other traps already (24 Dec: eight cages free, not
    one cage trap in three of four forts). Only what lies in store: a trap a mechanism, a cage each."""
    from planner_gates import _near_spot
    from planner_siege_lane import lane_unfinished
    from culture import profile_from
    cfg, memory = ctx.cfg, ctx.memory
    if not cfg["defence_sneaks_on"] or any(_d(p.action).get("type") == "place_traps" for p in proposals):
        return
    if profile_from(ctx.traits, memory.culture)["traps"] in ("none", "cage"):      # (the fort's creed; the traps rule's own)
        return
    c, each = _d(_d(s.get("siege_lane")).get("cages")), int(cfg["defence_cages_a_gate"])
    have, empty, free = _int(c.get("traps")), _int(c.get("empty")), _int(c.get("free"))
    mech = _int(_d(s.get("entrances")).get("free_mechanisms"))
    if have is None or empty is None or free is None or mech is None:
        return
    reg = _d(_d(memory.atlas).get("registry"))
    near = {k.split(":", 1)[1]: v for k, v in reg.items() if k.startswith("traps:")
            or k.startswith("gate:") and _d(v).get("variant") == "gatehouse"}
    gates = [e for e in ways if _gated(e) and not e.get("deep_road") and _near_spot(e, near)][:2]
    asked = m.setdefault("cages", {})
    if have >= each * len(gates) or free - empty < each or mech < each + 2:        # (two left for a lever's link)
        return
    wait = int(cfg["defence_cages_retry_days"]) * TICKS_PER_DAY
    for e in gates:
        at = asked.get(_spot(e))
        if _is_int(at) and 0 <= ctx.now - at < wait:
            continue
        if lane_unfinished(s, cfg, e):      # (0.118y) its lane's traps come first and foyer_filter takes ours away: booked as asked for 56 days
            continue
        asked[_spot(e)] = ctx.now
        proposals.append(Proposal("defence_cages", {"type": "place_traps", "entrance_id": e["id"], "kind": "cage", "count": each},
                                  f"{each} cage traps just inside the gate at x{e['x']} y{e['y']}: {free} empty cages lie in store "
                                  "(a thief or a beast that gets in is caught alive)", 6))
        return


def _refuge(s, ctx, m, proposals, notes, short) -> None:
    cfg = ctx.cfg
    if not cfg["defence_refuge_on"] or not _live(s, "refuge") or ctx.citizens < cfg["defence_refuge_min_citizens"]:
        return
    w, n = refuge_row(s), max(20, hiders(s) + 10)
    if w and w.get("given_up"):
        return
    if w and w.get("state") == "ready":
        low = (_int(w.get("drink")) or 0) < (_int(w.get("want_drink")) or 0) or (_int(w.get("meals")) or 0) < (_int(w.get("want_meals")) or 0)
        last = m.get("filled")
        if low or not _is_int(last) or not 0 <= ctx.now - last < SEASON:
            m["filled"] = ctx.now
            if low and w.get("empty"):
                notes.append(f"the refuge is not filled yet: {game_text(w['empty'], 240)}")
            proposals.append(Proposal("defence_refill", {"type": "defence_work", "kind": "refuge", "n": n},
                                      f"the refuge at elevation {_elev(s, w.get('level'))} holds {w.get('drink') or 0} of "
                                      f"{w.get('want_drink')} drink and {w.get('meals') or 0} of {w.get('want_meals')} meals: "
                                      "loads from the fort's fullest piles are ordered, a few at a time", 6))
        return
    if not w and _refused(s, "refuge"):
        notes.append(f"no place for a refuge: {game_text(_refused(s, 'refuge'), 120)}")
        return
    if w and (short or not _mechanisms(s, proposals, w, "the refuge")):
        return
    _step(s, ctx, m, proposals, "defence_refuge", w, {"kind": "refuge", "n": n},
          f"a refuge for {n}: a hall in deep rock behind one drawbridge, with its own drink, meals and beds", 5)


def _archers(s, ctx, m, proposals, notes, ways) -> None:
    from planner_siege import engines_wanted, siege_lean, siege_of, threat_seen
    cfg, st = ctx.cfg, _d(s.get("settings"))
    if not cfg["defence_archers_on"] or not _live(s, "archers") or ctx.citizens < cfg["defence_archers_min_citizens"] or not siege_of(s):
        return
    engines = st.get("siege_engines") is not False and engines_wanted(siege_lean(s), cfg) > 0
    if not engines and not (st.get("archer_posts") is not False and threat_seen(ctx.memory)):
        return
    from planner_gates_lockdown import main_gate
    main = main_gate(s, ctx.memory)
    order = sorted([e for e in ways if _gated(e)], key=lambda e: (not _bridged(e), main is not None and e.get("id") != main.get("id")))
    begun = False
    for e in order:                             # one room; the main gate first, another where it has no slope
        w = work_at(s, "room", e)
        if not w and _refused(s, f"room:{_spot(e)}"):
            continue
        if w and (w.get("state") == "ready" or w.get("given_up")):
            begun = w.get("state") == "ready"
            if begun:
                break
            continue
        if w and w.get("small") and w.get("wants") == "engine" and w.get("wait"):
            _thrower_part(s, proposals, cfg)
        _step(s, ctx, m, proposals, "defence_room", w, {"kind": "room", "spot": (w or {}).get("spot") or _spot(e)},
              f"an archers' room by the gate at x{e['x']} y{e['y']}: three openings in the slope, posts, bolts, and a "
              "ballista with free floor round it", 6)
        begun = True
        break
    if not engines:
        return
    sg = siege_of(s)
    rows = {(_d(e).get("id")): e for e in _l(sg.get("entrances")) if isinstance(e, dict)}
    for e in order:
        w, row = work_at(s, "bolts", e), rows.get(e.get("id")) or {}
        if w and w.get("state") == "ready":
            return                              # one works first
        if not w and (not row.get("posts") or _refused(s, f"bolts:{_spot(e)}")):
            continue
        if w and w.get("wants") == "engine" and w.get("wait") or not w and guard_first.on(cfg):      # (0.114) with its place, not after it
            _thrower_part(s, proposals, cfg)
        _step(s, ctx, m, proposals, "defence_bolts", w, {"kind": "bolts", "spot": (w or {}).get("spot") or _spot(e)},
              f"a bolt thrower behind an opening by the gate at x{e['x']} y{e['y']}: it takes one tile and the fort's own bolts", 6)
        return


def _thrower_part(s: dict, proposals: list, cfg: dict) -> None:
    from planner_siege import siege_of
    if guard_first.on(cfg) and guard_first.engine_has_parts(s):      # (0.114) game 4 made a second one while the first lay in the engine
        return
    sg = _d(siege_of(s))
    if (_int(_d(sg.get("ammo")).get("bolt_parts")) or 0) < 1 and _has_siege_shop(s, sg):
        _parts(s, proposals, "bolt_thrower_parts", 1, "the bolt thrower behind the opening waits for its part")


def _has_siege_shop(s: dict, sg: dict) -> bool:
    from planner_core import _has_shop
    return _has_shop(_d(s.get("buildings")), "Siege") or int(sg.get("shops") or 0) > 0


def _elev(s: dict, z):
    off = _int(_d(s.get("map")).get("elevation_offset")) or 0
    return z + off if _is_int(z) else "?"


def traps_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """(0.112 5.6) A trap that fell, jammed or caught somebody strikes nobody until a mechanic was there. DF makes the
    job; here one that nobody took in a week goes first, and one with no job after two weeks is said."""
    from planner_siege_lane import lane_quiet
    t, cfg = _d(section(s).get("traps")), ctx.cfg
    waits = [w for w in _l(t.get("waits")) if isinstance(w, dict) and _is_int(w.get("days"))]
    if not cfg.get("defence_traps_on") or not waits or not lane_quiet(s, ctx.memory, ctx.traits, cfg):
        return
    least = int(cfg["defence_traps_days"])
    late = [w for w in waits if w["days"] >= least and w.get("job") is True and not w.get("taken")]
    if late:
        proposals.append(Proposal("defence_traps", {"type": "defence_traps", "days": least},
                                  f"{len(late)} trap(s) wait {late[0]['days']} days for a mechanic and strike nobody: loaded or cleaned first", 6))
    dead = [w for w in waits if w["days"] >= 2 * least and w.get("job") is not True]
    if dead:
        w = dead[0]
        why = ("a part of it is forbidden" if w.get("forbidden") else
               {"cage": "no empty cage is free for it", "stone": "no stone is free for it"}.get(w.get("kind"), "the game made no job for it"))
        notes.append(f"{len(dead)} trap(s) strike nobody and nobody is asked to mend them (the oldest, a {w.get('kind')} trap at "
                     f"x{w.get('x')} y{w.get('y')}, {w['days']} days): {why}")


# --- the refuge in use --------------------------------------------------------------------------

def refuge_row(s: dict) -> dict | None:
    return work(s, "refuge")


def refuge_holds(s: dict) -> tuple[bool, str]:
    """Can those who hide live in it now? and what it lacks. (Two drinks and a meal each: the door may open again
    in days; building goes on meanwhile.)"""
    w = refuge_row(s)
    if not w:
        return False, "there is no refuge"
    n = _int(w.get("hiders")) or hiders(s)
    drink, meals = _int(w.get("drink")), _int(w.get("meals"))
    if w.get("up") is None or w.get("linked") is not True or w.get("given_up") or drink is None or meals is None:
        return False, "it is still being built" if not w.get("given_up") else "it was given up"
    why = f" ({game_text(w['empty'], 200)})" if w.get("empty") else ""
    if drink < 2 * n:
        return False, f"it holds {drink} drink for {n}{why}"
    if meals < n:
        return False, f"it holds {meals} meal(s) for {n}{why}"
    return True, ""


STAYS = {"patient": "in a sickbed", "mood": "in a strange mood", "held": "in a chain or cage", "cut_off": "cut off", "baby": "carried by their mothers"}


def stays_words(w: dict | None) -> str:
    """(0.112) Those the refuge does not wait for, as its row counts them: "" for none."""
    st = _d(_d(w).get("stays"))
    said = [f"{st[k]} {v}" for k, v in STAYS.items() if (_int(st.get(k)) or 0) > 0]
    return "; not waited for: " + ", ".join(said) if said else ""


def _way(plan: dict, wid):
    return next((e for e in _l(plan.get("ways_in")) if isinstance(e, dict) and e.get("id") == wid), None)


def with_lead(plan: dict, cfg: dict) -> dict:
    """The plan with the threat's walk to each level from where it IS: half its straight way to the entrance added
    (half: it may be fast, and fly). Each way in by the danger nearest to it; an intruder's own walk as it is."""
    if not cfg.get("defence_refuge_on"):
        return plan
    lead: dict = {}
    for t in _l(plan.get("dangers")):
        if not isinstance(t, dict) or t.get("inside") or any(_int(t.get(k)) is None for k in "xyz"):
            continue
        for wid in [t.get("way_in")] + _l(t.get("door_ways")):
            e = _way(plan, wid)
            if not e or any(_int(e.get(k)) is None for k in "xyz"):
                continue
            d = (max(abs(t["x"] - e["x"]), abs(t["y"] - e["y"])) + 3 * abs(t["z"] - e["z"])) // 2
            lead[wid] = min(d, lead.get(wid, d))
    if not lead or max(lead.values()) <= 0:
        return plan
    # (a level's d_threat is the nearest way's: the least lead of all ways, so no other way is made shorter than it is)
    least = min(lead.get(_d(e).get("id"), 0) for e in _l(plan.get("ways_in"))) if _l(plan.get("ways_in")) else 0
    if least <= 0:
        return plan

    def far(c):
        if not isinstance(c, dict) or _int(c.get("d_threat")) is None or _d(c.get("way_in")).get("kind") == "intruder":
            return c
        return {**c, "d_threat": c["d_threat"] + least}
    out = {**plan, "candidates": [far(c) for c in _l(plan.get("candidates"))]}
    if isinstance(plan.get("current_walk"), dict):
        out["current_walk"] = far(plan["current_walk"])
    return out


def _in(box: dict, p: dict) -> bool:
    try:
        return p["z"] == box["z"] and box["x1"] <= p["x"] <= box["x2"] and box["y1"] <= p["y"] <= box["y2"]
    except (KeyError, TypeError):
        return False


def _elsewhere(s: dict, cfg: dict, plan: dict, w: dict) -> bool:
    """Is there another level that holds the civilians and that all of them, those in the refuge too, reach before the danger?"""
    from planner_shelter import _choose_away, _citizens
    c = _choose_away(with_lead(plan, cfg), cfg, {w.get("level")}, s, _citizens(s))
    return bool(c and c["safe"] and c["livable"] and c["drink"])


def refuge_pick(s: dict, cfg: dict, plan: dict, proposals: list, notes: list) -> bool:
    """planner_shelter's first question while a great danger or a siege is on the map. True: the refuge is the
    shelter (in use, or asked for now) and nothing else is picked."""
    if not cfg.get("defence_refuge_on"):
        return False
    w = refuge_row(s)
    if not w:
        return False
    used = _d(plan.get("current")).get("refuge") is True
    holds, lacks = refuge_holds(s)
    dangers = [t for t in _l(plan.get("dangers")) if isinstance(t, dict)]
    if any(_in(_d(w.get("box")), t) for t in dangers):
        if used:
            notes.append("a danger is in the refuge itself: the civilians leave it")
        return False
    if used:
        n = _int(w.get("hiders")) or hiders(s)
        if (_int(w.get("drink")) or 0) < max(1, n // 2) or (_int(w.get("meals")) or 0) < 1:
            notes.append(f"the refuge runs out ({w.get('drink') or 0} drink and {w.get('meals') or 0} meals for {n}): "
                         "another shelter is looked for")
            return False
        if w.get("up") is None or w.get("linked") is not True:
            notes.append("the refuge's drawbridge works no more: another shelter is looked for")
            return False
        walk = _d(plan.get("current_walk"))
        late, home = _int(walk.get("civ_exposed")) or 0, _int(w.get("inside")) or 0
        if w.get("up") is not True and any(t.get("inside") for t in dangers) and late > 0:
            # (0.116, game 7: four on their way past the minotaur, and the shelter was drawn over the whole fort, the beast in
            # it.) Kept for those who are in while they are the more; once let go it is picked anew only with nobody exposed.
            # As many or fewer in: let go for a level all reach without passing it. With none, whoever leaves meets the
            # beast in the whole fort: kept all the same, but for a handful (fewer than half as many as those outside)
            if home <= late and (2 * home < late or home == 0 or _elsewhere(s, cfg, plan, w)):
                notes.append("a danger is inside the fort between the refuge and those still on their way to it")
                return False
            notes.append(f"a danger is inside the fort between the refuge and {late} still on their way to it: kept for the {home} who are in")
        return True                             # held for the whole of the danger, its bridge up when one is inside
    if not holds:
        notes.append(f"a great danger or siege on the map: the refuge can't be used: {lacks}")
        return False
    if w.get("up") is True:
        notes.append("the refuge's bridge is up: nobody is sent to it before it is down")
        return False
    c = next((c for c in _l(plan.get("candidates")) if isinstance(c, dict) and c.get("z") == w.get("level")), None)
    inside = [t for t in dangers if t.get("inside")]
    if (_int(_d(c).get("civ_exposed")) or 0) > 0 or (inside and c is None):
        notes.append("a danger is inside the fort on the way to the refuge: the civilians are not sent past it")
        return False
    if inside:
        d = min([x for x in (_int(c.get("d_threat")), _int(c.get("d_inside"))) if x is not None], default=None)
        if d is not None and d - (_int(c.get("civ_p90")) or 0) < int(cfg.get("shelter_pick_margin", 5)):
            notes.append("a danger inside the fort would reach the refuge with the civilians: they stay where they are")
            return False
    names = ", ".join(str(t.get("name") or "a danger") for t in dangers[:2])
    proposals.append(Proposal("shelter_pick", {"type": "shelter_pick", "levels": [w["level"]], "refuge": True,
                                               "why": f"the refuge: {w.get('drink')} drink, {w.get('meals')} meals, one drawbridge"},
                              f"{game_text(names, 80)}: the civilians go to the refuge at elevation {_elev(s, w.get('level'))} "
                              f"({w.get('drink')} drink and {w.get('meals')} meals for {_int(w.get('hiders')) or hiders(s)}; its bridge "
                              f"is raised if anything gets in, and comes down after{stays_words(w)})", 0))
    return True


# --- a wall opened from outside -----------------------------------------------------------------

def _hole(s: dict) -> dict | None:
    o = _d(section(s).get("breach")).get("open")
    return o if isinstance(o, dict) and _is_int(o.get("x")) else None


def breach_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    o = _hole(s) if ctx.cfg["defence_breach_on"] else None
    if not o:
        return
    from planner_siege_watch import invaders
    where = f"x{o['x']} y{o['y']} z{o['z']}"
    inv = invaders(s)
    m = ctx.memory.ext.setdefault("defence", {})
    if m.get("hole") != o.get("tick"):
        m["hole"] = o.get("tick")
        m["say"] = (_l(m.get("say")) + [{"kind": "siege", "what": "hole", "x": o["x"], "y": o["y"], "z": o["z"], "tick": o.get("tick"),
                                         "text": f"BREACH: a new way into the fort at {where}, dug or broken by those outside; "
                                                 f"{len(inv)} invader(s) on the map"}])[-6:]
    if not inv:
        if o.get("fast"):
            # (0.113) the game's side sees to it by itself; asked again it would only answer "being built"
            days = max(0, ctx.now - (_int(o.get("placed")) or ctx.now)) / TICKS_PER_DAY + (_int(o.get("late")) or 0)
            if days >= 1:
                notes.append(f"the hole at {where} is not walled up yet: {o.get('why') or 'not read'}"
                             + (f", placed anew {o['late']} time(s)" if o.get("late") else ""))
            return
        fast = bool(ctx.cfg.get("defence_mend_fast_on"))
        # (a stray beast about for weeks is one reason more to close it; with the alarm up nobody could come)
        if not _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or fast and not s.get("civ_alert"):
            proposals.append(Proposal("defence_mend", {"type": "defence_mend", **({"fast": True} if fast else {})},
                                      f"the invaders are gone: the hole they opened at {where} is walled up", 1 if fast else 2))
        return
    if not s.get("civ_alert"):
        notes.append(f"a hole into the fort at {where} and invaders about: the alarm is the threat rules'")
    man_the_hole(s, ctx, proposals, o, f"a hole into the fort at {where} and {len(inv)} invader(s) about")


def man_the_hole(s: dict, ctx, proposals: list, o: dict, why: str) -> None:
    """The free squads at the inner side of a hole that is there or (0.112, planner_siegecraft) being cut."""
    from planner_core import player_rules
    if not player_rules(s).get("train_squads", True):
        return
    # the free squads to the hole's inner side (after the military's rules: a squad ordered this cycle, or one with
    # a kill order, keeps it)
    busy = {q for p in proposals if p.rule != "gate_guard" for q in _l(_d(p.action).get("squads")) + [_d(p.action).get("squad_id")]
            if _is_int(q)}
    able = [q["id"] for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None
            and q["id"] not in busy and can_post(q, ctx.cfg) and not q.get("kill_ids")
            and (int(q.get("orders") or 0) == 0 or bool(q.get("guarding")))]
    # (0.112) those already sent to this very place (posted, below), and guarding, are not sent again each cycle
    m = ctx.memory.ext.setdefault("defence", {})
    spot, was = f"{o['x']},{o['y']},{o['z']}", _d(m.get("manned"))
    if ctx.cfg.get("defence_craft_on", True):
        there = set(_l(was.get("squads"))) if was.get("spot") == spot and 0 <= ctx.now - (was.get("t") or 0) < TICKS_PER_DAY else set()
        stay = {q["id"] for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") in there and q.get("guarding")}
        new = [i for i in able if i not in stay]
        if able and not new:
            proposals[:] = [p for p in proposals if p.rule != "gate_guard"]
        able = new
    if able:
        proposals[:] = [p for p in proposals if p.rule != "gate_guard"]
        proposals.append(Proposal("defence_breach", {"type": "guard_gate", "x": o["x"], "y": o["y"], "z": o["z"], "squads": able},
                                  f"{why}: {len(able)} free squad(s) hold it from inside", 0))


def posted(action: dict, reply: dict, memory, now: int) -> None:
    """(0.112 review) Who the game took to which place, once it did: written as asked, a guard order that was not carried
    out left squads that guard some other gate counted as standing at the hole for a day. All guard one burrow
    (ai-society), so an order for another place takes everybody there."""
    if action.get("type") != "guard_gate" or reply.get("ok") is not True or reply.get("dry_run"):
        return
    m = memory.ext.setdefault("defence", {})
    spot, was = f"{action.get('x')},{action.get('y')},{action.get('z')}", _d(m.get("manned"))
    sent = reply["squads"] if isinstance(reply.get("squads"), list) else _l(action.get("squads"))
    same = was.get("spot") == spot and 0 <= now - (was.get("t") or 0) < TICKS_PER_DAY
    m["manned"] = {"spot": spot, "t": was["t"] if same else now, "squads": sorted({*(_l(was.get("squads")) if same else ()), *sent})}


def breach_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """No gate, trap or lever goes into the hole: it is walled up."""
    o = _hole(s) if ctx.cfg["defence_breach_on"] else None
    if not o:
        return
    ids = {e.get("id") for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and _near(e, o, 5)}
    build = {"fortify_entrance", "build_gate_doors", "place_traps", "build_gatehouse", "place_gate_lever", "cut_entrance"}
    proposals[:] = [p for p in proposals if _d(p.action).get("type") not in build or p.action.get("entrance_id") not in ids]
