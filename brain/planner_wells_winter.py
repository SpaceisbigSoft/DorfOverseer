"""planner_wells_winter: water that works in winter, before the fort's first
winter (split out of planner_wells in 0.107.2; planner_wells re-exports every
name here). (y2, 23 Dec 2026) What it rests on: eleven forts on one map, a year
to five each. The winter cistern as it was (a 3x3 chamber filled by one dwarf's
bucket from a pond 41 tiles off, its well built first) never held water anybody
could drink: 0-2/7 after five years in five of the six long runs. Water spread
over nine tiles dries up as fast as one dwarf brings it (DF lets one dwarf at a
time fill a pond zone), and once it stands at 3/7 the nearest water to fill it
from is its own well. It was begun on 2 Limestone at the soonest, 60 days before
the ice. So now:

  * begun as soon as the climate shows (spring is 5 degrees over freezing, summer
    24: a surface under g3_winter_temp_margin in any season), not in autumn;
  * a chamber of `water_cistern_tiles` (2; 3 until 27 Dec) tiles, 6 buckets to a working well, 12 to 6/7;
  * filled first, the well over it only at 6/7, at 3/7 when somebody needs the
    water or the ice comes (the bridge's `filling`; `now` on furnish_project);
  * a water source zone at the pond while it is filled (kept until the surface is
    `water_fill_zone_margin` from freezing), so no shore well is needed: a shore
    well is taken down by the first ice, and cost each fort 60-120 days;
  * its parts and the mechanic's shop from the first day, dug at priority 2;
  * a 3x3 cistern of before that never filled: a small one beside it.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_slots import need_slots_free  # noqa: E402
from planner_wells_caverns import *  # noqa: F401,F403
from planner_wells_water import WATER_WORDS

__all__ = ["WINTER_WATER_RULE", "winter_wells", "_cistern_works", "_cistern_coming", "climate_freezes_now",
           "winter_water_need", "WINTER_CISTERN_WORDS", "filling_cisterns", "winter_cistern_action",
           "_winter_cistern_wait", "_fill_source", "_cistern_buckets", "_winter_water_rule"]

# --- (r1 g3) water in winter -------------------------------------------------
#
# B (R-B finding 1): the only well stood over a surface brook. It was dug
# every spring and frozen (or given up before the ice) every winter; in
# winter the well rule looked only for an open drop inside the fort, found
# none 78 times, and never dug a shaft. Every patient of every winter died of
# thirst (a patient gets only water). D's only wells were shore wells too
# (A1 5a). So a fort whose water freezes is given, before its first winter
# is out, a water source that works in winter: a cavern well (its shaft
# through solid rock, with its hatch, lever and watcher: the existing cavern
# well path and its safety; an unfound cavern only as the Rules switch
# allows), else the survey's cistern, filled while the water is liquid.

WINTER_WATER_RULE = "winter_water"
STEER_PROTECTED.add(WINTER_WATER_RULE)      # survival: the strategist never holds it
AGENDA_THEMES.setdefault(WINTER_WATER_RULE, "water that works in winter")


def winter_wells(s: dict) -> tuple[int, int] | None:
    """(winter, surface): the built wells whose water stays liquid in winter
    (water under them that isn't under the sky: a cavern or underground
    water; a cavern well shut for a while for a danger is still one), and
    the wells over surface water (under the sky) or drawing only ice now.
    None without the frost reading (an older bridge): nothing is said."""
    from planner_ice import _frost
    f = _frost(s)
    if not f or not isinstance(f.get("wells"), list):
        return None
    winter = surface = 0
    for w in _frost_wells(s):
        if w.get("water") == "water" and w.get("outside") is not True:
            winter += 1
        elif w.get("water") == "ice" or w.get("outside") is True:
            surface += 1
    return winter, surface


def _cistern_works(s: dict) -> bool:
    st = _d(s.get("water")).get("cistern_status")
    if not isinstance(st, dict) or st.get("stage") != "done" or st.get("retired") or st.get("leak"):
        return False
    # (0.107.4) too low to draw from, its floodgate shut and no lever on it: nothing refills it
    # (the cistern rule only says so), and it kept every other winter water away for good
    return not (st.get("lever_linked") is False and st.get("gate") != "open" and (st.get("depth") or 0) < WELL_MIN_DEPTH)


def _cistern_coming(s: dict) -> bool:
    st = _d(s.get("water")).get("cistern_status")
    return isinstance(st, dict) and st.get("stage") not in ("done", None) and not st.get("retired")


def climate_freezes_now(s: dict, memory, cfg: dict) -> str:
    """Why the fort's surface water freezes in winter ("" when nothing says
    so): ice seen here before, the ice season now (planner_ice), a well or
    water zone frozen, or an autumn surface within g3_winter_temp_margin of
    freezing (the first year's warning, before any ice is seen)."""
    from planner_ice import FREEZE, _frost, ice_season
    t0, book = _frost(s).get("surface_temp"), _book(memory)
    if (book is not None and isinstance(t0, (int, float)) and not isinstance(t0, bool)
            and t0 <= FREEZE + int(cfg.get("g3_winter_temp_margin", 40))):
        book["cold"] = True                        # (y2) remembered: nobody is outside to read it by all year
    if memory is not None and getattr(memory, "climate_freezes", False):
        return "ice was seen here before"
    on, why = ice_season(s, memory, cfg)
    if on:
        return why
    f = _frost(s)
    if any(isinstance(x, dict) and x.get("water") == "ice" for x in _l(f.get("wells")) + _l(f.get("zones"))):
        return "a well or water zone is frozen"
    temp = f.get("surface_temp")
    num = isinstance(temp, (int, float)) and not isinstance(temp, bool)
    season = _d(s.get("date")).get("season")
    margin = int(cfg.get("g3_winter_temp_margin", 40))
    if season == "autumn" and num and temp <= FREEZE + margin:
        return f"the autumn surface is {int(temp - FREEZE)} degree(s) over freezing"
    if not cfg.get("water_early_on", True):
        return ""
    # (y2) in any season: the map of 23 Dec read 5 over freezing in Granite, 24-26 in summer and
    # autumn, 1 on 2 Moonstone; the first year's cistern was begun only in autumn, too late to fill
    if num and temp <= FREEZE + margin:
        return f"the {season or 'surface'} is only {int(temp - FREEZE)} degree(s) over freezing"
    if book and book.get("cold"):
        return "the surface was seen near freezing here"
    return ""


def _book(memory) -> dict | None:
    """memory.ext["water"]: {"cold": the climate freezes, "slow": {well id: tick since it has not filled}}."""
    ext = getattr(memory, "ext", None)
    return ext.setdefault("water", {}) if isinstance(ext, dict) else None


def fill_water_liquid(s: dict, memory, cfg: dict) -> bool | None:
    """(y2) Is the surface water liquid, and safe to walk up to? By the temperature:
    `water_fill_zone_margin` over freezing (in spring, warming, 2 less). None:
    unknown (no reading). Winter: never. ice_season calls 15 degrees over
    freezing ice already: from 5 Sandstone, 58 days before the ice came."""
    from planner_ice import FREEZE, _frost
    f = _frost(s)
    temp = f.get("surface_temp")
    season = _d(s.get("date")).get("season")
    if f.get("freezing") is True or season == "winter" or any(
            isinstance(x, dict) and x.get("outside") is True and x.get("water") == "ice"
            for x in _l(f.get("wells")) + _l(f.get("zones"))):
        return False
    if not isinstance(temp, (int, float)) or isinstance(temp, bool):
        return None
    return temp >= FREEZE + int(cfg.get("water_fill_zone_margin", 6)) - (2 if season == "spring" else 0)


FILL_STALL_DAYS = 42        # (0.118y) a bucket cistern under 3/7 this long no longer keeps the other sources waiting
CISTERN_LOW_DAYS = 28       # (0.118y) a built cistern under 3/7 this long gives no winter water


def _cistern_low(s: dict, memory) -> bool:
    """(0.118y) The built cistern has stood under 3/7 for CISTERN_LOW_DAYS (its source gone or frozen): it counted as
    winter water for good, whatever was in it. (0.118z) One still filling too: at 1-2/7 it is neither dry nor full enough, and
    held every other source up until the stuck sweep's 84 days."""
    book, st, now = _book(memory), _d(_d(s.get("water")).get("cistern_status")), abs_tick(s)
    if book is None:
        return False
    depth = st.get("depth")
    if st.get("stage") not in ("filling", "done") or not isinstance(depth, int) or isinstance(depth, bool) or depth >= WELL_MIN_DEPTH:
        book.pop("low", None)
        return False
    if not isinstance(book.get("low"), int) or book["low"] > now:
        book["low"] = now
    return now - book["low"] >= CISTERN_LOW_DAYS * TICKS_PER_DAY


def filling_projects(s: dict) -> list:
    """(y2) The winter cisterns still open projects, filled before their well (the bridge's `filling`)."""
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict) and p.get("kind") == "well"
            and isinstance(p.get("filling"), dict)]


def cistern_filling(s: dict) -> bool:
    return bool(filling_projects(s) or filling_cisterns(s))


def _cistern_zone(s: dict, z: dict) -> bool:
    """A water zone over a winter cistern itself (the injured's emergency): no other water."""
    at = [_d(p.get("filling")) for p in filling_projects(s)] + [w for w in _frost_wells(s) if w.get("pond")]
    return any(isinstance(a.get("x"), int) and isinstance(z.get("x"), int)
               and abs(a["x"] - z["x"]) <= 1 and abs(a["y"] - z["y"]) <= 1 for a in at)


def source_bodies(s: dict) -> list:
    """The survey's open fresh water outside the caverns, the nearest first, still water after flowing."""
    out = [b for b in _l(_d(s.get("water")).get("bodies")) if isinstance(b, dict) and b.get("kind") != "cavern"
           and (b.get("salt_share") or 0) < 50 and isinstance(_d(b.get("nearest")).get("d"), (int, float))]
    return sorted(out, key=lambda b: ((b.get("stagnant_share") or 0) >= 50, b["nearest"]["d"]))


def _source_zone(s: dict, memory, cfg: dict, proposals: list, notes: list, who: str) -> None:
    """(y2) The dwarves fill a pond from a well or a water source zone ("cancels Fill pond: No water
    source"): with neither, a zone at the pond while its water is liquid. b2, spring 251: a cistern
    at 2/7 with one Fill pond job stood still for 48 days, no well and no zone on the map."""
    liquid = fill_water_liquid(s, memory, cfg)
    # (0.118y) not known (nobody is outside, and the zone it was read by went before the ice): from spring to autumn's
    # start it is asked for, the bridge takes no frozen tile. 7ef3, spring 251: a dry tank, no zone, nothing said
    if liquid is None:
        liquid = _d(s.get("date")).get("season") in ("spring", "summer")
    if not cfg.get("water_fill_zone", True) or not liquid:
        return
    from planner_ice import _frost
    rows = [z for z in _l(_frost(s).get("zones")) if isinstance(z, dict) and z.get("water") == "water"]
    zone = water_zones_usable(s) and not (rows and all(_cistern_zone(s, z) for z in rows))
    if any(p.rule == "water_zone" for p in proposals) or usable_wells(s) or zone:
        return
    if int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0) > 0:
        notes.append(f"{who} waits for water to fill it from: a threat can reach the dwarves, no walk to open water now")
        return
    pts = [{k: b["nearest"].get(k) for k in ("x", "y", "z")} for b in source_bodies(s)
           if b["nearest"]["d"] <= cfg["water_zone_max_d"]][:4]
    pts = [p for p in pts if all(isinstance(v, int) for v in p.values())]
    if pts:
        proposals.append(Proposal("water_zone", {"type": "water_zone", "points": pts},
                                  f"{who} is filled by bucket and the fort has no other water: a water source zone "
                                  "at the nearest open water (taken down before the ice)", 3))


def _filling_step(s: dict, memory, cfg: dict, proposals: list, notes: list, need: str, thirsty: str) -> None:
    """(y2) A winter cistern that fills before its well stands: water to fill it from; its well now
    (from 3/7) when somebody needs the water or the ice is coming; under 3/7 and somebody dying of
    thirst, the water taken straight out of the open chamber."""
    p = filling_projects(s)[0]
    f = p["filling"]
    depth, liquid = int(f.get("depth") or 0), fill_water_liquid(s, memory, cfg)
    notes.append(f"{need}: the winter cistern (project {p.get('id')}) is being filled by bucket ({depth}/7 after "
                 f"{f.get('days', 0)} days); its well goes over it at 6/7, at {WELL_MIN_DEPTH}/7 when needed"
                 + ("; the water it is filled from is frozen now" if liquid is False else ""))
    _cistern_buckets(s, proposals)
    _source_zone(s, memory, cfg, proposals, notes, "the winter cistern")
    if depth >= WELL_MIN_DEPTH and (thirsty or liquid is False):
        proposals.append(Proposal(WINTER_WATER_RULE, {"type": "furnish_project", "project_id": p["id"], "now": True},
                                  f"the winter cistern holds {depth}/7 and " + (f"{thirsty} need water" if thirsty else
                                  "the water it is filled from is freezing") + ": build its well now", 1 if thirsty else 3))
    elif (0 < depth < WELL_MIN_DEPTH and thirsty and not usable_wells(s) and not water_zones_usable(s)
          and all(isinstance(f.get(k), int) for k in ("x", "y", "z"))):
        # (0.118y) another zone is asked for already: the chamber is its last resort, for when the bridge finds no bank at the
        # others (that ask, refused every time, kept this one from ever being made)
        asked = [x for x in proposals if x.rule == "water_zone" and isinstance(x.action.get("points"), list)]
        if asked:
            asked[0].action["points"] = asked[0].action["points"][:5] + [{k: f[k] for k in ("x", "y", "z")}]
            asked[0].priority = min(asked[0].priority, 1)      # (0.118z) as urgent as the ask it stands for
            return
        proposals.append(Proposal("water_zone", {"type": "water_zone",
                                                 "points": [{k: f[k] for k in ("x", "y", "z")}]},
                                  f"{thirsty} need water and there is no other: a water source zone over the winter "
                                  f"cistern's open chamber ({depth}/7, too low for a well)", 1))


def _slow_cisterns(s: dict, memory, cfg: dict, filling: list) -> bool:
    """(y2) Every winter cistern has been under 3/7 for `water_cistern_slow_days` of liquid water: it
    won't fill (the 3x3 ones of before 0.107.2), and a small one is dug beside it (three in all)."""
    book = _book(memory)
    if book is None or not filling:
        return False
    if any(w.get("shut") is True and (w.get("depth") or 0) >= WELL_MIN_DEPTH for w in filling):
        return False                       # (buckets) past 3/7, its well shut till it is full: it does fill
    slow, now = book.setdefault("slow", {}), abs_tick(s)
    ids = {str(w.get("id")) for w in filling}
    for k in [k for k in slow if k not in ids]:
        del slow[k]
    for k in ids:
        if not isinstance(slow.get(k), int) or slow[k] > now or fill_water_liquid(s, memory, cfg) is False:
            slow[k] = now
    ponds = sum(1 for w in _frost_wells(s) if w.get("pond"))
    return ponds < 3 and all(now - slow[k] >= int(cfg.get("water_cistern_slow_days", 21)) * TICKS_PER_DAY for k in ids)


def winter_water_need(s: dict, memory, cfg: dict) -> str:
    """Why the fort needs a water source that works in winter ("" when it
    has one, or its water doesn't freeze, or the bridge has no frost reading)."""
    ww = winter_wells(s)
    if ww is None:
        return ""
    winter, surface = ww
    low = _cistern_low(s, memory)
    if winter > 0 or (_cistern_works(s) and not low):
        return ""
    from planner_lake_cistern import reserve_holds       # (0.110 2.1)
    if reserve_holds(s):
        return ""
    from planner_ice import _frost
    if any(isinstance(z, dict) and z.get("outside") is not True and z.get("water") == "water"
           and not _cistern_zone(s, z) for z in _l(_frost(s).get("zones"))):
        return ""                 # a water zone at underground water: patients get water from it
    freezes = climate_freezes_now(s, memory, cfg)
    if not freezes:
        return ""
    what = (f"the fort's {surface} well(s) stand over surface water, which freezes" if surface
            else "the fort has no well")
    return f"{what} ({freezes}) and no water source works in winter"


SMALL_CISTERN_WORDS = ("dig a chamber of {tiles} tiles in solid rock one level under a floor inside the fort (under a "
                       "roof, where water doesn't freeze; closed all round) with a pond zone over it: the dwarves "
                       "fill it by bucket from the {source} while it is liquid, then a well goes over it, and it "
                       "gives the injured water through the winter")
WINTER_CISTERN_WORDS = ("dig a {side}x{side} chamber in solid rock one level under a floor inside the fort (under a "
                        "roof, where water doesn't freeze; closed all round), build a well over it and a pond zone "
                        "on the well: the dwarves fill it by bucket from the {source} while it is liquid (to 6/7 "
                        "at most; the well draws from 3/7), and it gives the injured water through the winter")


def filling_cisterns(s: dict) -> list:
    """(r2 h2) The winter cisterns (a well with a pond zone on it, over no
    sky) that don't give water yet: dry, or under 3/7 deep."""
    return [w for w in _frost_wells(s) if w.get("pond") and w.get("outside") is not True and w.get("water") != "water"]


def winter_cistern_action(cfg: dict, urgent: bool) -> dict:
    """(r2 h2) The winter cistern's place_well (lua/ai-builder-wells.lua find_filled_well_spot)."""
    act = {"type": "place_well", "filled": True}
    tiles = int(cfg.get("water_cistern_tiles", 3) or 0)
    if tiles:                                      # (y2) a chamber of a few tiles, filled before its well
        act["tiles"] = tiles
        if cfg.get("water_fill_first", True):
            act["fill_first"] = True
        if urgent:
            act["urgent"] = True
        return act
    half = int(cfg.get("h2_winter_cistern_half", 1) or 1)
    if half != 1:
        act["half"] = half
    if urgent:
        act["urgent"] = True
    return act


def _winter_cistern_wait(s: dict, memory, cfg: dict) -> str:
    """(r2 h2) Why no winter cistern is asked for now ("" when it may be)."""
    if not cfg.get("h2_winter_cistern", True):
        return "the winter cistern is off (h2_winter_cistern)"
    failure = str(getattr(memory, "filled_well_failure", "") or "") if memory is not None else ""
    at = getattr(memory, "filled_well_failure_at", None) if memory is not None else None
    days = int(cfg.get("h2_winter_cistern_retry_days", 28) or 28)
    if cfg.get("water_cistern_tiles", 3):          # (y2) a young fort's next level may hold it
        days = min(days, int(cfg.get("water_cistern_retry_days", 7) or 7))
    if failure and isinstance(at, int) and 0 <= abs_tick(s) - at < days * TICKS_PER_DAY:
        return f"the last winter cistern couldn't be placed ({failure[:100]}): tried again within {days} days"
    return ""


def _fill_source(s: dict) -> str:
    """(r2 h2) The water the dwarves fill the winter cistern from, in words."""
    bodies = [b for b in _l(_d(s.get("water")).get("bodies")) if isinstance(b, dict) and b.get("kind") != "cavern"
              and (b.get("salt_share") or 0) < 50]
    if bodies:
        b = min(bodies, key=lambda b: _d(b.get("nearest")).get("d") or 999)
        return WATER_WORDS.get(b.get("kind"), str(b.get("kind")))
    return "nearest water"


def _cistern_buckets(s: dict, proposals: list) -> None:
    """(r2 h2) A winter cistern is filled with empty buckets: two at least."""
    su, st = _d(s.get("supplies")), _d(s.get("stocks"))
    have = su.get("buckets")
    if not isinstance(have, int) or isinstance(have, bool) or have >= 2 or queued(s, {"wooden_bucket"}):
        return
    if not st.get("wood"):
        return
    proposals.append(Proposal("well_parts", {"type": "work_order", "recipe": "wooden_bucket", "amount": 2 - have},
                              f"the winter cistern is filled by bucket and the fort has {have} empty bucket(s): "
                              "make more", 3, True))


def _pool_on(cfg: dict) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_pool_cistern_on") is True


def _pool_plan(s: dict, memory, cfg: dict, rules_: dict, threat: bool) -> dict:
    """(0.118) The survey's cistern plan, wanted before the bucket cistern: let full through a tunnel
    and shut in. {} when switched off, none is planned, one stands already, or its water is ice.
    Seven new forts of 26 Dec: none of their ten bucket cisterns stayed over 3/7; most stood at 2/7 for months,
    beside a pool of 595 sevenths 20 tiles off."""
    w = _d(s.get("water"))
    plan = _d(w.get("cistern"))
    if (not _pool_on(cfg) or not plan or plan.get("none") or "cavern" in str(plan.get("source") or "").lower()
            or not rules_.get("water_works", True) or cfg.get("cistern_hold") or threat
            or isinstance(w.get("cistern_status"), dict) or not fill_water_liquid(s, memory, cfg)):
        return {}
    return plan


def _bucket_failed(memory, cfg: dict, slow: bool) -> bool:
    """(0.118) The small bucket cistern (one that filled as a project) has had its weeks of liquid water and
    stayed under 3/7: a second does no better (three forts of 26 Dec dug one: 2/7, 0/7, 3/7 then 2/7)."""
    from util import conf_soft
    book = _book(memory)
    return bool(slow and book and book.get("small") and conf_soft(cfg, "water_bucket_once_on") is not False)


def _survey_cistern(s: dict, cfg: dict, proposals: list, plan: dict, why: str, pri: int) -> None:
    """The survey's cistern asked for as the winter's water, in place of the cistern rule's own step."""
    dangers = [x for x in _l(_d(s.get("deep")).get("dangers")) if isinstance(x, dict) and not x.get("caged")]
    step = {"type": "cistern_step", "prefs": {"freezes": True, "cavern_danger": any(
        "cavern" in str(x.get("layer") or "").lower() for x in dangers)}}
    if cfg.get("water_drain_on") is False:
        step["drain"] = False
    if cfg.get("water_second_gate_on") is False:
        step["second_gate"] = False
    if cfg["cistern_tunnel_max"] != 30:
        step["tunnel"] = int(cfg["cistern_tunnel_max"])
    if "far_reach" in _far_args(cfg):
        step["far_reach"] = _far_args(cfg)["far_reach"]
    from planner_wells_caverns import brook_arg
    step.update(brook_arg(cfg))
    proposals[:] = [p for p in proposals if not (p.rule == "cistern" and _d(p.action).get("type") == "cistern_step"
                                                 and not any(k in p.action for k in ("shut", "retire", "relink")))]
    proposals.append(Proposal(WINTER_WATER_RULE, step,
                              f"{why}: dig a 5x5 cistern at elevation {plan.get('elevation')}, "
                              f"filled from the {plan.get('source')} while it is liquid, through a "
                              f"{plan.get('tunnel')}-tile tunnel and a floodgate, a well over it", pri))


def _winter_water_rule(s: dict, memory, cfg: dict, proposals: list, notes: list, rules_: dict | None = None) -> None:
    """(r1 g3) A water source that works in winter, before the first winter
    ends (see winter_wells): a cavern well first, else the survey's cistern.
    (r2 h2) Else (and before a shaft that would open a cavern nobody has
    found) the winter cistern: a small chamber in solid rock under a floor
    inside the fort, a well over it, filled by bucket while the surface water
    is liquid (B: no drop inside the fort, Cavern1 unfound and no soldiers,
    no site for the survey's cistern; every winter patient died of thirst)."""
    need = winter_water_need(s, memory, cfg)
    if not need:
        return
    from planner_ice import _frost
    from planner_way_out import shut_in_by_enemies
    if (memory is not None and not getattr(memory, "climate_freezes", False)
            and any(isinstance(x, dict) and x.get("water") == "ice"
                    for x in _l(_frost(s).get("wells")) + _l(_frost(s).get("zones")))):
        memory.climate_freezes = True     # ice seen: the climate freezes (the cistern's prefs read it)
    pr = _d(s.get("projects"))
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    fills = filling_projects(s)
    open_ = [p for p in open_ if p not in fills]      # (0.107.4) one that only fills holds no slot (the bridge's is_parked)
    coming = [p for p in open_ if p.get("kind") == "well" and not _d(p.get("summary")).get("shore")]
    patients = int(_d(s.get("dwarves")).get("needs_medical_care") or 0)
    parched = int(_d(s.get("society")).get("parched") or 0)
    threat = bool(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"))
    pool = _pool_plan(s, memory, cfg, rules_ or {}, threat)      # (0.118)
    book = _book(memory)
    if fills and book is not None:
        book["small"] = True
    if fills:
        thirsty = " and ".join(x for x in (f"{patients} injured" if patients else "", f"{parched} parched" if parched else "",
                                           f"{jailed(s)} jailed" if jailed(s) else "") if x)
        _filling_step(s, memory, cfg, proposals, notes, need, thirsty)
        # (0.107.4) the ice came with it under 3/7: no water from it before spring, so the other
        # sources below are looked at too (was: nothing else until the bridge's 112 days were up)
        # (0.118y) nor after FILL_STALL_DAYS under 3/7: those of 26 and 27 Dec stood at 2-3/7 on the first day of summer
        if not pool and (any(int(p["filling"].get("depth") or 0) >= WELL_MIN_DEPTH for p in fills)
                or fill_water_liquid(s, memory, cfg) is not False
                and any(int(p["filling"].get("days") or 0) < FILL_STALL_DAYS for p in fills)):
            return
    if coming:
        what = "the winter cistern" if _d(coming[0].get("summary")).get("filled") else "a well off the surface water"
        notes.append(f"{need}: {what} is being made (project {coming[0].get('id')})")
        return
    if _cistern_coming(s) and not _cistern_low(s, memory):
        notes.append(f"{need}: the cistern is being made")
        return
    from planner_ice import ice_season
    ice_on = ice_season(s, memory, cfg)[0]
    season = ice_on or _d(s.get("date")).get("season") == "winter"
    if cfg.get("water_early_on", True) and fill_water_liquid(s, memory, cfg):
        season = False            # (y2) within 15 degrees of freezing, not ice: it still fills
    filling = filling_cisterns(s)
    slow = bool(cfg.get("water_cistern_tiles", 3)) and _slow_cisterns(s, memory, cfg, filling)
    if filling:
        c = filling[0]
        _cistern_buckets(s, proposals)
        depth = c.get("depth")
        notes.append(f"{need}: the winter cistern under the well at x{c.get('x')} y{c.get('y')} is being filled by "
                     f"bucket ({depth if isinstance(depth, int) else 0}/7; the well draws from {WELL_MIN_DEPTH}/7)"
                     + ("; the water it is filled from is frozen now" if season else ""))
        _source_zone(s, memory, cfg, proposals, notes, "the winter cistern")
        if not season and not slow and not pool:
            return
    if pool:
        _survey_cistern(s, cfg, proposals, pool, need, 2 if patients or parched or jailed(s) else 3)
        return
    water = _d(s.get("water"))
    if (_pool_on(cfg) and water and not _d(water.get("cistern")) and "error" not in water
            and (rules_ or {}).get("water_works", True) and not cfg.get("cistern_hold")
            and not (patients or parched or jailed(s))          # (nobody who needs water now waits for a survey)
            and _d(s.get("date")).get("season") == "spring"):
        notes.append(f"{need}: the water survey first, for a cistern let full from a pool beats one filled by bucket")
        return
    pressing = bool(patients or parched or jailed(s) or season)
    max_open = pr.get("max_open") or 2
    extra = int(cfg.get("g3_winter_well_slots", 2) if pressing else cfg.get("g3_extra_well_slots", 1))
    if len(open_) >= max_open + extra and not need_slots_free(s):      # (R2 h3) the needs' pool
        notes.append(f"{need}: a winter water source waits for a free building slot")
        return
    over_cap = len(open_) >= max_open
    pri = 2 if pressing else 3
    rules_ = rules_ or {}
    # (r2 h2) the winter cistern may be asked for: switched on, water works
    # allowed, none filling already, no recent refusal, no threat abroad
    from planner_dryland import dry_land                # (0.118) a glacier's fort dug one after another, and nothing to fill them from
    dry = "" if usable_wells(s) or source_bodies(s) or cfg.get("dryland_on") is False else dry_land(s)
    cistern_wait = (f"nothing to fill it from ({dry})" if dry else "one is being filled" if fills or (filling and not slow) else _winter_cistern_wait(s, memory, cfg)
                    or ("" if rules_.get("water_works", True) else "water works are off in the Rules tab")
                    or ("enemies can reach the dwarves" if threat else ""))
    if not cistern_wait and _bucket_failed(memory, cfg, slow):
        cistern_wait = "one never filled, a second would not either"
    # (y2) a small fort (or one whose cavern nobody has found): the winter cistern first, before
    # any shaft into a cavern or a cistern with a tunnel and a floodgate: 4 tiles to dig, and
    # nothing has to come true together (soldiers, a lever, a hatch, 3 mechanisms)
    pop = int(_d(s.get("dwarves")).get("total") or 0)
    bodies = source_bodies(s)
    if (cfg.get("water_cistern_tiles", 3) and not cistern_wait and not season and (bodies or usable_wells(s))
            and (slow or pop < int(cfg.get("water_filled_first_pop", 40)))):
        action = winter_cistern_action(cfg, bool(patients or parched or jailed(s)) or over_cap)
        if slow:
            action["replace"] = True
        proposals.append(Proposal(WINTER_WATER_RULE, action, f"{need}: "
                                  + ("the winter cistern has not filled in weeks (too wide for one dwarf's bucket): "
                                     if slow else "")
                                  + SMALL_CISTERN_WORDS.format(tiles=action["tiles"], source=_fill_source(s))
                                  + (" (urgent: dug first)" if action.get("urgent") else ""), pri))
        return
    cavern_failure = cavern_failure_now(s, memory, cfg)
    # the cavern well: its own safety (one at a time, no danger near, the
    # Rules switch for an unfound cavern; the "ai" setting counts the winter
    # need as a shortage, soldiers still wanted); a small or young fort too
    safe = cavern_well_safe(s, cfg, urgent=True, winter=need) if not cavern_failure else None
    layer = unfound_cavern(s)
    # (0.118y) nor one nobody can fill before spring: four forts of 26 Dec had their second one at 0-2/7 in winter
    if safe is True and layer and not cistern_wait and (fill_water_liquid(s, memory, cfg) is not False or usable_wells(s)):
        # (r2 h2) the first breach of a cavern brings its creatures and the
        # forgotten beasts: not while a cistern that opens nothing can be dug
        safe = (f"it would open {layer} for the first time, and a winter cistern that opens nothing is "
                "tried first")
    if safe is True:
        action = cavern_action(s, cfg, pressing or over_cap, winter=need)
        proposals[:] = [p for p in proposals if not (p.rule in ("well", "frost_well")
                                                     and _d(p.action).get("type") == "place_well"
                                                     and not _d(p.action).get("cavern"))]
        proposals.append(Proposal("winter_water", action,
                                  f"{need}: dig a one-tile shaft through solid rock to the cavern lake, from a stair "
                                  "beside it (out to it along a short tunnel if no fort floor is over it), and build "
                                  "the well over it, its hatch and lever shut while a danger is near"
                                  + (" (urgent: dug first)" if action.get("urgent") else "")
                                  + cavern_open_words(s, cfg, need), pri))
        return
    why_not = f"no cavern well: {cavern_failure[:120]}" if cavern_failure else f"no cavern well now: {safe}"
    # the cistern, filled while the water is liquid (the survey's plan); the
    # cistern rule's own gates (fort size, age) don't hold this one back
    w = _d(s.get("water"))
    plan = _d(w.get("cistern"))
    if (plan and not plan.get("none") and rules_.get("water_works", True) and not cfg.get("cistern_hold")
            and not isinstance(w.get("cistern_status"), dict) and not threat
            # (0.107.4) a tunnel to cavern water is a way into the caverns too
            and not ("cavern" in str(plan.get("source") or "").lower() and shut_in_by_enemies(s, cfg, memory))):
        _survey_cistern(s, cfg, proposals, plan, f"{need}, and {why_not}", pri)
        return
    cw = (f"no cistern site: {plan.get('why')}" if plan.get("none") else
          "no cistern plan yet (the water survey)" if not plan else "the cistern waits (water works off, a threat near, or one already planned)")
    if not cistern_wait:
        # (r2 h2) the winter cistern: dug now, filled while the water is liquid.
        # Beside it, not instead: the ordinary (shore) well of this cycle stays
        # (it is the water the cistern is filled from)
        action = winter_cistern_action(cfg, pressing or over_cap)
        side = 2 * int(action.get("half", 1)) + 1
        words = (SMALL_CISTERN_WORDS.format(tiles=action["tiles"], source=_fill_source(s)) if action.get("tiles")
                 else WINTER_CISTERN_WORDS.format(side=side, source=_fill_source(s)))
        proposals.append(Proposal("winter_water", action,
                                  f"{need}, {why_not} and {cw}: "
                                  + words
                                  + (" (urgent: dug first)" if action.get("urgent") else ""), pri))
        return
    notes.append(f"{need}; {why_not}; {cw}; no winter cistern now: {cistern_wait}. "
                 "The injured get water from a water zone at underground water, if any")
