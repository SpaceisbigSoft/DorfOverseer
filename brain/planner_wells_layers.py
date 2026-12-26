"""(0.110 2.1) A second cavern well into ANOTHER cavern layer. In the night of 24 Dec all five cavern wells of forts A and
B hung on one layer: one beast in it shut every one of them for months. The reserve (planner_lake_cistern) comes first:
this is for the fort where none can be dug, or whose reserve was lost.

A cavern the dwarves know may be tapped in peace; one nobody has seen only as the Rules say, at "ai" only with the
soldiers wanted for a first breach. The bridge (place_well other_layer) refuses a column over a cavern that has a well.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick, player_rules

__all__ = ["layers_rule", "layers_record", "well_layers"]

RULE = "wells_two_layers"
RETRY_DAYS = 112
MIN_POP = 25


def well_layers(s: dict) -> dict:
    """{cavern layer: its finished wells} by the shafts' lower ends."""
    from planner_shaft_guard import shaft_gates, shaft_layer
    out: dict = {}
    for x in shaft_gates(s):
        lay = "" if x.get("cancelled") or x.get("held") or x.get("digging") else shaft_layer(s, x)
        if lay:
            out[lay] = out.get(lay, 0) + 1
    return out


def layers_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_lake_cistern import _known, reserve_coming, reserve_holds, reserve_stage
    from util import conf_soft
    cfg, memory = ctx.cfg, ctx.memory
    ext = getattr(memory, "ext", None)
    if conf_soft(cfg, "water_two_layers_on") is not True or not isinstance(ext, dict):
        return
    have = well_layers(s)
    if len(have) != 1 or int(_d(s.get("dwarves")).get("total") or 0) < MIN_POP:
        return
    r = _d(s.get("lake_cistern"))
    # (0.118) "no reserve can be dug" is the reserve's own finding, and it is on trial, so switched off: nobody looks, `none`
    # never comes, and this rule waited for it in A, B and F for years, all their cavern wells on one layer
    alone = conf_soft(cfg, "water_layers_alone_on") is True and conf_soft(cfg, "water_reserve_on") is not True
    # the reserve is the better answer: only where it can't be, or is no more
    if reserve_holds(s) or reserve_coming(s) or (reserve_stage(s) != "capped" and not r.get("none") and not alone):
        return
    b, now = ext.setdefault("water", {}), abs_tick(s)
    at = b.get("layers_at")
    if isinstance(at, int) and 0 <= now - at < RETRY_DAYS * TICKS_PER_DAY:
        return
    pr = _d(s.get("projects"))
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    if any(p.get("kind") == "well" for p in open_) or len(open_) >= (pr.get("max_open") or 2):
        return
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return
    mine = next(iter(have))
    layers = [x for x in _l(_d(s.get("map")).get("layers")) if isinstance(x, dict)]
    rule = player_rules(s)["open_caverns"]
    pts, opens = [], False
    for w in _l(_d(s.get("water")).get("waters")):
        w = _d(w)
        n = _d(w.get("nearest"))
        if w.get("kind") != "cavern" or w.get("salt_share") or w.get("cavern") in (None, mine) \
                or not all(isinstance(n.get(k), int) for k in ("x", "y", "z")):
            continue
        if not _known(layers, w.get("cavern"), n["z"]):
            from planner_wells_caverns import cavern_soldiers_ready
            if rule == "never" or (rule != "always" and not cavern_soldiers_ready(s, cfg)[0]):
                continue
            opens = True
        pts.append({k: n[k] for k in ("x", "y", "z")})
    if not pts:
        return
    act = {"type": "place_well", "cavern": True, "other_layer": True, "gallery": int(cfg.get("cavern_well_gallery") or 0),
           "toward": pts[:3]}
    if opens:
        act["open_caverns"] = True
    proposals.append(Proposal(RULE, act, f"every cavern well draws from {mine}, and one beast in it shuts them all: a well "
                              "into another cavern layer, its shaft with a hatch of its own", 5))


def layers_record(action: dict, reply: dict, memory, now: int) -> None:
    """Asked once a season, whatever the answer (a search cut short by its time: in a week)."""
    if action.get("type") == "place_well" and action.get("other_layer") and isinstance(getattr(memory, "ext", None), dict):
        wait = 7 if _d(reply).get("timed_out") else RETRY_DAYS
        memory.ext.setdefault("water", {})["layers_at"] = now - (RETRY_DAYS - wait) * TICKS_PER_DAY
