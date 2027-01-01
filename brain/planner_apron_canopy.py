"""Offer one cut at a time within the fort's existing felling allowance."""

from digest import _d
from features.f_wood import quota_room
from planner_core import Proposal
from planner_tree import allowance, room, section

CONFIG = {"apron_canopy_on": True}


def offer(s, ctx, proposals, notes):
    canopy = _d(s.get("apron_canopy"))
    if not canopy.get("walls") or canopy.get("pending"):
        return
    after = canopy.get("next_at")
    if isinstance(after, int) and 0 < after - ctx.now <= 3600:
        return
    if _d(s.get("entrances")).get("armed") or _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") != 0:
        return
    if not ctx.cfg.get("wood_on", True) or not ctx.cfg.get("tree_irritation_on", True):
        return
    left = allowance(s, ctx.memory, ctx.cfg)
    wild = section(s)
    open_jobs = _d(s.get("wood")).get("open")
    if left is None or left < 1 or not isinstance(open_jobs, int):
        return
    if (wild.get("savagery") or 0) > 65 and (room(wild, open_jobs) or 0) < 1:
        return
    quota = quota_room(s, ctx.memory, ctx.cfg, {"open": open_jobs})
    if (quota is not None and quota < 1) or any(_d(p.action).get("type") == "fell_near" for p in proposals):
        return
    proposals.append(Proposal("apron_canopy", {"type": "apron_canopy", "count": 1},
                              "clear a tree whose canopy crosses a live gate wall", 7))


def off(s, ctx, proposals, notes):
    if _d(s.get("apron_canopy")).get("pending"):
        proposals.append(Proposal("apron_canopy_off", {"type": "apron_canopy", "stop": True},
                                  "lift the apron sweep's pending tree mark", 1))
