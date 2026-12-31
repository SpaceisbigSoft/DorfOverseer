"""Cover a recessed way in at ground level when the fort wants a low profile."""

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY
from planner_gatehouse_lid import flush_roof_wanted
from planner_siege_lane import lane_quiet

CONFIG = {"flush_roof_on": True, "flush_roof_cooldown_ticks": 3 * TICKS_PER_DAY}  # a guess for rechecking old ground


def offer(s, ctx, proposals, notes):
    if not flush_roof_wanted(ctx.traits, ctx.cfg) or ctx.rules.get("fortify_entrances") is False:
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    report = _d(s.get("flush_roof"))
    if report.get("supported") is not True or "flush_roof" in _d(s.get("_errors")):
        return
    completed = _d(report.get("done"))
    ready = _d(report.get("ready"))
    tried = ctx.memory.ext.setdefault("flush_roof", {})
    oldest = None
    picked = None
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if e.get("kind") != "surface" or not e.get("sealed") or e.get("deep_road"):
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        if spot in completed or ("ready" in report and spot not in ready):
            continue
        at = tried.get(spot)
        if type(at) is not int or at > ctx.now:
            at = -1
        if at >= 0 and ctx.now - at < ctx.cfg["flush_roof_cooldown_ticks"]:
            continue
        if oldest is None or at < oldest:
            oldest, picked = at, (spot, e["id"])
    if picked is not None:
        spot, entrance_id = picked
        tried[spot] = ctx.now
        proposals.append(Proposal("flush_roof", {"type": "flush_roof", "entrance_id": entrance_id},
                                  "a flat roof at ground level over the opening behind the gate", 7))
