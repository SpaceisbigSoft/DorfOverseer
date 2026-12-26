"""(0.107.2) A siege of twenty, seen from a fort of 11 to 40: the trapped way in.

Walked day by day over the reports of 23 Dec (six forts, spring of their second
year; tests/test_1072_siege.py). The alarm, the gates and the squads' stay-in held,
the stores were 10 drinks a head and more, but:

  * no fort had a trap: ten planned, none built, and seven of them round the foot
    of a stair that goes on down, where nobody who comes in ever treads;
  * the corridor behind the drawbridge is 3-4 tiles, plain in most forts;
  * a cage trap holds what it catches whatever the squad is worth, but nothing
    ordered a cage until one trap was already full: the first never had any.

So, in quiet times, once a gatehouse stands and its drawbridge has its lever
(lua/ai-feat-siege.lua, the report's `siege_lane`):
  walls   the corridor goes on outside the bridge, one tile wide, 3-6 tiles
  free    the idle traps by the stair are taken off: their mechanisms are for
  traps   cage traps on every floor tile of corridor and lane, as mechanisms come
  cages   an empty cage for each built cage trap that has none (any in the fort)
Never with an enemy in reach or held off, the alarm up, a crisis, or a lever link
short of mechanisms. Nothing of it can shut anyone in or out.

The alarm in a siege: planner_alarm.siege_party (its three-day cap let 20
goblins camp at the map's edge with the dwarves sent out to work).

State, memory.ext["siege"]: {"no": {entrance spot: [tick, times]}} refusals of the
walls, {"asked": spot} the walls sent now.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick, held_off_threats, queued, reachable_threats
from util import is_int

__all__ = ["CONFIG", "lane_rows", "lane_unfinished", "lane_quiet", "lane_rule", "cage_rule",
           "foyer_filter", "record"]

CONFIG = {
    "siege_on": True,
    "siege_lane_on": True,          # the lane and its traps
    "siege_cages_on": True,         # cages for the cage traps that have none
    "siege_lane_citizens": 9,       # dwarves before the lane is begun
    "siege_lane_traps_step": 4,     # cage traps placed at once at most
    "siege_lane_mechanisms": 6,     # mechanisms ordered at once at most
    "siege_lane_retry_days": 14,    # after a refusal (doubled each time, 112 at most)
    "siege_wood_keep": 20,          # logs the cages leave
}


def _sec(s: dict) -> dict:
    v = s.get("siege_lane")
    ok = isinstance(v, dict) and v.get("scanned") is True and not v.get("error") \
        and "siege_lane" not in _d(s.get("_errors"))
    return v if ok else {}


def lane_rows(s: dict) -> list:
    return [r for r in _l(_sec(s).get("lanes")) if isinstance(r, dict) and is_int(r.get("id"))]


def lane_unfinished(s: dict, cfg: dict, e: dict) -> bool:
    """This entrance's corridor and lane still want traps: they come before any on
    the floor under its stair."""
    if not cfg.get("siege_on") or not cfg.get("siege_lane_on"):
        return False
    return any(r["id"] == e.get("id") and is_int(r.get("free")) and (r["free"] > 0 or r.get("state") == "possible")
               for r in lane_rows(s))


def lane_quiet(s: dict, memory, traits: dict, cfg: dict) -> bool:
    """Nothing about that a mason outside the bridge would meet."""
    if s.get("civ_alert") is not False or s.get("halted") is True:
        return False
    o = s.get("others_on_map")
    if not isinstance(o, dict) or "others_on_map" in _d(s.get("_errors")) or not isinstance(o.get("threats"), list):
        return False
    if o.get("threats_that_can_reach_dwarves") or reachable_threats(s, traits, cfg) or held_off_threats(s):
        return False
    if _d(s.get("entrances")).get("armed") or _d(getattr(memory, "crisis", None)).get("why"):
        return False
    return not any(isinstance(t, dict) and t.get("invader") for t in o["threats"])


def _bridge_works(s: dict, row: dict) -> bool:
    e = next((e for e in _l(_d(s.get("entrances")).get("entrances")) if _d(e).get("id") == row["id"]), None)
    return bool(e and e.get("sealed") and not _l(e.get("bridges_unworked")))


def _spot(r: dict) -> str:
    return f"{r.get('x')},{r.get('y')},{r.get('z')}"


def _links_short(s: dict) -> int:
    from planner_built import _links_short as short
    return short(s)


def lane_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, memory = ctx.cfg, ctx.memory
    rows = lane_rows(s)
    if not cfg.get("siege_lane_on") or not rows or not lane_quiet(s, memory, ctx.traits, cfg):
        return
    rules = _d(getattr(ctx, "rules", None))
    if rules.get("fortify_entrances") is False or ctx.citizens < cfg["siege_lane_citizens"]:
        return
    ext = memory.ext.setdefault("siege", {})
    now = abs_tick(s)
    free = _d(s.get("entrances")).get("free_mechanisms")
    for r in rows:
        if not _bridge_works(s, r):
            continue                                    # its lever first (the gate rules)
        where = f"the gatehouse at x{r.get('x')} y{r.get('y')}"
        no = _l(_d(ext.get("no")).get(_spot(r)))
        wait = min(8, 2 ** max(0, int(no[1]) - 1)) * cfg["siege_lane_retry_days"] * TICKS_PER_DAY if len(no) == 2 else 0
        if r.get("state") in ("possible", "broken") and not (wait and 0 <= now - no[0] < wait):
            n = max(0, int(_d(r.get("walls")).get("planned") or 0) - int(_d(r.get("walls")).get("built") or 0))
            proposals.append(Proposal("siege_lane", {"type": "siege_lane", "entrance_id": r["id"], "step": "walls"},
                                      f"{where}: its way in goes on {r.get('length')} tiles outside the drawbridge, "
                                      f"one tile wide between {n} walls, for traps before the first siege comes", 5))
            ext["asked"] = _spot(r)
            return
        want = r.get("free")
        if not is_int(want) or want <= 0 or not is_int(free):
            continue
        short = _links_short(s)
        if short:
            notes.append(f"the traps of {where} wait: the gates' lever links are {short} mechanism(s) short")
            return
        n = min(want, free, cfg["siege_lane_traps_step"])
        if n > 0:
            proposals.append(Proposal("siege_traps", {"type": "siege_lane", "entrance_id": r["id"], "step": "traps",
                                                      "n": n},
                                      f"{where}: {want} of the {r.get('floor')} floor tiles every enemy must walk have no "
                                      f"trap: {n} cage trap(s) (each holds one, however weak the squads)", 5))
            return
        idle = int(r.get("idle") or 0)
        if idle:
            proposals.append(Proposal("siege_traps", {"type": "siege_lane", "entrance_id": r["id"], "step": "free",
                                                      "n": min(idle, want)},
                                      f"{where}: {idle} trap(s) never built stand beside a stair that goes on down, where no "
                                      "enemy treads: taken off, their mechanisms go to the way in", 5))
            return
        if not queued(s, {"mechanisms"}):
            k = min(want, cfg["siege_lane_mechanisms"])
            proposals.append(Proposal("mechanisms", {"type": "work_order", "recipe": "mechanisms", "amount": k},
                                      f"{k} mechanism(s) for the cage traps of {where} ({want} tiles without one)", 5,
                                      is_order=True))
        return


def cage_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """A cage trap is built from a mechanism alone and catches nothing until an empty cage is loaded."""
    cfg = ctx.cfg
    c = _d(_sec(s).get("cages"))
    if not cfg.get("siege_cages_on") or not is_int(c.get("empty")) or not is_int(c.get("free")):
        return
    from planner_guard_first import coming_cages
    # the traps still to be built want one too, so it is ready when they are
    coming = sum(max(0, int(_d(r.get("traps")).get("planned") or 0) - int(_d(r.get("traps")).get("built") or 0))
                 for r in lane_rows(s) if r.get("state") in ("standing", "building"))
    # (0.118) and those behind a gate that has no lane: "1 built, 0 more on their way" the day three were ordered, a cage at a time
    coming = max(coming, coming_cages(s))
    lack = c["empty"] + coming - c["free"]
    if lack <= 0 or queued(s, {"wooden_cage"}) or any(_d(p.action).get("recipe") == "wooden_cage" for p in proposals):
        return
    from planner_core import _has_shop
    from planner_moods import reach_wood
    logs = min(int(_d(s.get("stocks")).get("wood") or 0), reach_wood(s)) - cfg["siege_wood_keep"]
    if logs < 1 or not _has_shop(_d(s.get("buildings")), "Carpenters"):
        notes.append(f"{c['empty'] + coming} cage trap(s) built or on their way have no cage and catch nothing: "
                     + ("no logs to spare" if logs < 1 else "no carpenter's workshop"))
        return
    n = min(lack, logs, 10)
    proposals.append(Proposal("siege_cages", {"type": "work_order", "recipe": "wooden_cage", "amount": n},
                              f"{c['empty']} built cage trap(s) have no cage in them and catch nothing, {coming} more "
                              f"on their way, {c['free']} empty cage(s) in store: {n} made", 5, is_order=True))


def foyer_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """No traps on the floor under a gatehouse's stair (planner_gates._trap_rule) while the way in wants some."""
    proposals[:] = [p for p in proposals if _d(p.action).get("type") != "place_traps"
                    or not lane_unfinished(s, ctx.cfg, {"id": p.action.get("entrance_id")})]


def record(action: dict, reply: dict, memory, now: int) -> None:
    a = _d(action)
    if a.get("type") != "siege_lane" or a.get("step") != "walls" or a.get("dry_run"):
        return
    ext = memory.ext.setdefault("siege", {})
    spot = ext.pop("asked", None)
    if not spot:
        return
    no = ext.setdefault("no", {})
    if _d(reply).get("ok") is True:
        no.pop(spot, None)
    elif _d(reply).get("ok") is False:
        old = _l(no.get(spot))
        no[spot] = [now, min(9, int(old[1]) + 1 if len(old) == 2 else 1)]
