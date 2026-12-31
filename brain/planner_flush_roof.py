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
    tried = ctx.memory.ext.setdefault("flush_roof", {})
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if e.get("kind") != "surface" or not e.get("sealed") or e.get("deep_road"):
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        if spot in completed:
            continue
        at = tried.get(spot)
        if type(at) is int and 0 <= ctx.now - at < ctx.cfg["flush_roof_cooldown_ticks"]:
            continue
        tried[spot] = ctx.now
        proposals.append(Proposal("flush_roof", {"type": "flush_roof", "entrance_id": e["id"]},
                                  "a flat roof at ground level over the opening behind the gate", 7))
        return
