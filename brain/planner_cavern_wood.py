"""(0.110 5.8) Cavern wood fetched while the way stands open for silk.

The forestry rule marks cavern trees only when wood is short and the surface has next to none left; the way was
opened for the logs then, or for silk with nobody sent for the trees beside the same path. While the gate is open
for silk and all is quiet, a few cavern trees near its door are marked; the marks are lifted when the gate has shut.

  * only while the way's own rules would let it open (no danger near, no great beast below, seen or not, no alarm);
  * wood under `caverns_wood_enough` times what the fort wants, and room in the elves' quota (cavern trees count);
  * in the first part of an opening only, so that they are felled and hauled before the gate's three days are over:
    the opening is no longer for it (way_jobs holds the gate for standing marks, its own limit stands).
"""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, Proposal, player_rules
from util import is_int as _is_int

__all__ = ["fetch"]


def fetch(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_cavern_way import cavern_way, way_danger
    from planner_cavern_ways import switched
    cfg, w, f = ctx.cfg, cavern_way(s), _d(s.get("forestry"))
    if not w or not f or "error" in f or any(p.action.get("type") == "cavern_logging" for p in proposals):
        return
    m = ctx.memory.ext.setdefault("caverns", {})
    cave, marked = _d(f.get("cavern")), f.get("ai_marked")
    marked = marked if _is_int(marked) else 0
    if m.get("wood") and w.get("gate") == "closed":
        # (whatever the switch says: marks nobody can walk to are not left behind)
        if marked <= 0 or (cave.get("reachable") or 0) > 0:
            m.pop("wood", None)
            return
        proposals.append(Proposal("caverns_wood_stop", {"type": "cavern_logging", "stop": True},
                                  f"the cavern way is shut again: the {marked} tree(s) still marked beyond it are let stand", 5))
        return
    if not switched(cfg, "caverns_wood_on") or player_rules(s).get("cavern_logging") is False:
        return
    door, opened = _d(w.get("door")), w.get("opened_tick")
    if (w.get("state") != "ready" or w.get("gate") != "open" or w.get("open_for") != "silk" or marked > 0
            or not _is_int(opened) or not 0 <= ctx.now - opened < cfg["caverns_wood_days"] * TICKS_PER_DAY
            or not all(_is_int(door.get(k)) for k in "xyz") or (cave.get("reachable") or 0) <= 0):
        return
    from features.f_wood import calm
    from planner_forestry import caverns_watched
    from planner_labor import trees_this_year, wood_need
    from planner_unseen import unseen_great
    if not calm(s) or unseen_great(s) or way_danger(s, cfg, w, "logging")[0] or not caverns_watched(s)[0]:
        return
    wood, floor = wood_need(s, max(1, ctx.citizens or 0), cfg)
    if wood >= cfg["caverns_wood_enough"] * floor:
        return
    n = min(cfg["caverns_wood_trees"], cave["reachable"])
    felled, cap = trees_this_year(s, ctx.memory)
    if cap:
        n = min(n, int(cap * cfg["tree_quota_share"]) - felled)
    if n <= 0:
        return
    m["wood"] = ctx.now
    proposals.append(Proposal("caverns_wood", {"type": "cavern_logging", "limit": n, "near": {k: door[k] for k in "xyz"}},
                              f"the cavern way is open for silk and all is quiet: {n} cavern tree(s) near its door felled on "
                              f"the same errand ({wood} logs, {floor} wanted)", 5))
