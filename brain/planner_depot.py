"""(0.109) The trade depot inside, behind its own gate (lua/ai-feat-depot.lua does the work).

Every fort but one at Surface -80 or lower built its depot in the open: merchants, goods and haulers
stood outside the gates at each alarm. Now most forts get a second way in made for wagons: a 3-wide
ramp road down to a depot hall, a raising bridge across the road, and, once that bridge is seen to
work, a passage to the fort. The depot outside is there from the first summer and goes when the
wagons are proven to reach the new one.

  wanted(...)   who gets one: all but an open merchant fort (Trade and Outsiders high, no love of
                walls) and a hidden hold (it digs no second hole); a charter whose danger is "hides"
                or "holds" puts it inside whatever the sliders; `depot_where` overrules
  depot_rule    the next step, in quiet times only (`inner_depot`); mechanisms for its lever
  off           `depot_on` False: nothing more is dug or built. What stands is safe as it stands (the bridge
                keeps the passage shut until its gate works); a finished one whose gate the AI still holds up is
                let down once, in quiet times, or no wagon would ever reach it
  one_hole      the second way to the surface (planner_gates_stuck) waits while this one is dug: the
                wagon road is that second way
"""

from __future__ import annotations

import customs
from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, Proposal, queued, young_fort
from util import is_int as _int

__all__ = ["CONFIG", "wanted", "depot_rule", "one_hole", "off", "journal"]

CONFIG = {
    "depot_on": True,
    "depot_where": "auto",                  # "inside" | "outside" | "auto" (by character)
    "depot_min_citizens": 20,
    "depot_open_trade": 60,                 # Trade and Outsiders both this high...
    "depot_open_fortification": 40,         # ...and Fortification and Caution under this: outside
    "depot_hole_days": 84,                  # the second way waits this long for the wagon road at most
    "inner_depot_cooldown_ticks": 300,
}
MECHANISMS = 3                              # one in the lever, two for its link


def _t(traits, k: str) -> float:
    v = _d(traits).get(k, 0)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def wanted(traits: dict, memory, cfg: dict) -> tuple[bool, str]:
    """Is this fort's depot to stand inside? and why."""
    where = cfg.get("depot_where")
    if where in ("inside", "outside"):
        return where == "inside", "set so"
    if customs.has(traits, "hidden_hold"):
        return False, "a hidden hold digs no second way in"
    danger = _d(_d(getattr(memory, "culture", None)).get("charter")).get("danger")
    if danger in ("hides", "holds"):
        return True, f"its charter {danger} from danger"
    lim, low = cfg["depot_open_trade"], cfg["depot_open_fortification"]
    if (_t(traits, "trade") >= lim and _t(traits, "outsiders") >= lim
            and _t(traits, "fortification") < low and _t(traits, "caution") < low):
        return False, "an open merchant fort keeps its market outside"
    return True, "the merchants and their goods behind a gate"


def _section(s: dict) -> dict | None:
    d = s.get("inner_depot")
    if not isinstance(d, dict) or not isinstance(d.get("step"), str) or not d["step"] or "error" in d or "inner_depot" in _d(s.get("_errors")):
        return None
    return d


def _digging(d: dict) -> bool:
    return bool(d.get("inside") and d.get("joined") is None and d.get("step") not in ("plan", "none", "done"))


def _hurry(s: dict, ctx, step: str, proposals: list) -> None:
    """(0.117) Its road sooner by the days it has lain marked, as the Deep mine's since 0.116. The War-hold of 26 Dec: 111
    tiles marked on day 197 at the game's own level 4, dug on day 319; the levels before it were raised to 2 and 1, and
    the watch over stale digging leaves channels, its first tiles, alone."""
    from planner_industry import _deep_road_level
    dd = _d(_d(s.get("buildings")).get("deep_depot"))
    if step != "dig" or dd.get("stage") != "digging" or dd.get("stalled") or not (dd.get("tiles_left") or 0):
        return
    level = _deep_road_level(s, ctx.memory, dd)
    if level is not None:
        proposals.append(Proposal("inner_depot", {"type": "deep_depot", "pri": level},
                                  f"the depot inside: {dd['tiles_left']} tile(s) of its road and hall still to dig: dug sooner now (level {level})", 7))


def depot_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from masterplan import underground_only
    from planner_siege_lane import _links_short, lane_quiet
    d = _section(s)
    if d is None:
        return
    cfg, step, why = ctx.cfg, d["step"], game_text(d.get("why"), 160)
    if d.get("gate_up") and d.get("merchants_in"):
        notes.append(f"{d['merchants_in']} of the caravan's wait out the danger in the depot hall, its gate up")
    if step in ("done", "none") and d.get("waiting"):
        if step == "none" and why:
            notes.append(f"the depot inside: {why}; the one outside stays, looked at again later")
        return
    if not d.get("inside"):
        yes, because = wanted(ctx.traits, ctx.memory, cfg)
        if not yes:
            return
        if underground_only(ctx.traits) and step in ("plan", "dig", "depot"):
            return                          # the Deep mine's own rule digs it from the start (planner_industry)
        if (ctx.citizens or 0) < int(cfg["depot_min_citizens"]) or young_fort(s, cfg):
            return
    else:
        because = "the merchants and their goods behind a gate"
    if step == "plan" and isinstance(getattr(ctx.memory, "ext", None), dict):
        ctx.memory.ext.pop("deep_road", None)
    if d.get("waiting"):
        notes.append(f"the depot inside ({step}): {why or 'under way'}")
        _hurry(s, ctx, step, proposals)
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, cfg):
        return
    if step in ("lever", "link"):
        free = _d(s.get("entrances")).get("free_mechanisms")
        need = MECHANISMS if step == "lever" else 2
        if _int(free) and free < need:
            if not queued(s, {"mechanisms"}):
                proposals.append(Proposal("depot_parts", {"type": "work_order", "recipe": "mechanisms", "amount": need - free},
                                          f"the depot's gate wants {need} mechanism(s) for its lever, {free} free", 6, True))
            return
        if step == "lever" and _links_short(s):
            return                          # a gate that is up already has them first
    text = {"plan": "dig a depot inside: a wagon road 3 wide with ramps, down to a hall by the way in",
            "dig": "the depot's wagon road: tiles that lost their digging are marked again, or the depot placed",
            "depot": "its hall is dug: place the depot in it",
            "bridge": "a raising bridge across the depot's wagon road, before the hall",
            "lever": "the lever of the depot's gate, where the dwarves are",
            "link": "link the lever to the depot's gate",
            "raise": "raise the depot's gate: it must be seen to shut before the hall is joined to the fort",
            "passage": "its gate is up: dig the passage from the depot hall to the fort",
            "door": "a door in the depot's passage, before it is opened to the hall",
            "open": "the gate is up and the door stands: dig the last tile between the hall and the passage",
            "scan": "map the ways in: the depot's road is one now, closed by its bridge",
            "lower": "all quiet: lower the depot's gate for the caravans",
            "move": "the depot inside: " + (why or "")}.get(step, step)
    if step == "move" and why.startswith("proven"):
        text = f"the wagons reach the depot inside ({why}): take down the one outside"
    proposals.append(Proposal("inner_depot", {"type": "inner_depot"},
                              text + (f" ({because})" if step == "plan" else ""), 7))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_siege_lane import lane_quiet
    d = _section(s)
    if d is not None and d.get("joined") is not None and d["step"] == "lower" and not d.get("waiting") \
            and lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        proposals.append(Proposal("inner_depot", {"type": "inner_depot"}, "the depot inside is switched off with its gate "
                                  "still held up: lowered for the caravans, then left as it is", 7))


def one_hole(s: dict, ctx, proposals: list, notes: list) -> None:
    """The second way to the surface waits while the wagon road is dug: that is one."""
    d = _section(s)
    m = ctx.memory.ext.setdefault("depot", {})
    if d is None:
        return                              # not read this time: the wait goes on counting
    if not _digging(d):
        m.pop("since", None)
        return
    since = m["since"] = min(m.get("since", ctx.now), ctx.now)      # (an older save loaded: from then)
    if not ctx.now - since < int(ctx.cfg["depot_hole_days"]) * TICKS_PER_DAY:
        return
    if _d(getattr(ctx.memory, "second_way", None)).get("stranded_ever"):
        return                              # dwarves were cut off here once: they get theirs now
    if any(p.rule == "second_way" for p in proposals):
        proposals[:] = [p for p in proposals if p.rule != "second_way"]
        notes.append("the second way to the surface: the depot's wagon road, being dug, will be it")


def journal(s: dict, memory) -> list[dict]:
    """A line when the step changes."""
    d = _section(s)
    m = memory.ext.setdefault("depot", {})
    if d is None or m.get("told") == d["step"] or (m.get("told") is None and d["step"] == "plan"):
        return []
    m["told"] = d["step"]
    return [{"kind": "inner_depot", **{k: d[k] for k in ("step", "why", "joined", "gate_up", "old", "moved", "proven_by")
                                       if d.get(k) is not None}}]
