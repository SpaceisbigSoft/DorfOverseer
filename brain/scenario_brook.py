"""(0.118) The cistern fed by a brook one tile wide (merged into scenario_defs, as scenario_scenes is; the game's side:
lua/ai-scenario-brook.lua, which lays the brook: fort B's own runs 104 tiles off).

    cistern_brook   `water_brook_on` for this copy alone: the survey's plan takes the brook, the cistern is dug, linked, filled and
                    its gate shut again within 80 days, nobody in its water, none on the well's level

(0.119) --args edge=true[,x=63,y=127,z=167]: the bed one tile short of a map block's edge, the plug across it (the case of 28 Dec, 0/7 for
68 days). On fort B's save that bed gave plug x64. Filled with both in one block: void, the edge was not tried.

void: no rock for a bed, or the survey plans no cistern from it (the reason is told). What it can't show: the push of a river that
falls from higher up; that waits for an embark with a brook.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict, is_int

DAY = 1200
PLAN_DAYS = 12                  # the whole map surveyed and a cistern planned: no longer waited for
DEPTH = 3                       # of 7: a well draws
FAR_SIDE, FAR_UNDER = 20, 10    # tiles beside the work, levels under it: no water of its reaches so far unseen

SCENARIOS: dict[str, dict] = {
    "cistern_brook": {
        "about": "a brook one tile wide laid into the rock beside the fort: a cistern planned from it, dug, filled and shut within 80 days, "
                 "nobody in its water, no water on the well's level",
        "stage": ("brook", {}), "when": {"day": 1}, "days": 80, "ask": {"scenes": True},
        "config": {"water_brook_on": True},
        "rule": {"kind": "brook", "deaths_max": 0, "by_works": True}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def elsewhere(tr, d: dict) -> bool:
    """(0.119 n5) A death too far from this work to be its water's, with no water seen out of it: told, not counted. 29 Dec: the fort's
    messenger drowned in a cavern's lake at x66 y226 z123, 46 tiles beside and 43 levels under the room at z166, whose gate had been shut
    for 35 days: a FAIL. Where he lay or where the work is not known: counted."""
    s = as_dict(as_dict(tr.last.get("scene")).get("scene"))
    at, b = d.get("where"), as_dict(s.get("box"))
    if not at or s.get("leak") or is_int(s.get("high_at")) or not all(is_int(b.get(k)) for k in ("x1", "y1", "z1", "x2", "y2", "z2")):
        return False
    side = max(b["x1"] - at[0], at[0] - b["x2"], b["y1"] - at[1], at[1] - b["y2"])
    return side > FAR_SIDE or b["z1"] - at[2] > FAR_UNDER


def _brook(tr, rule, final, s):
    stages = s.get("stages") if isinstance(s.get("stages"), dict) else {}
    path = " > ".join(f"{k} {tr.day(v):.0f}" for k, v in sorted(stages.items(), key=lambda x: x[1]) if is_int(v))
    words = f"{s.get('rise')} level(s) under the brook, a tunnel of {s.get('tunnel')}: {path or 'no stage seen'}"
    if isinstance(s.get("plug"), dict):          # (0.119)
        def at(c):
            return f"x{c.get('x')} y{c.get('y')} z{c.get('z')}" if isinstance(c, dict) else "not read"
        words += f"; plug {at(s['plug'])}, water {at(s.get('water'))}, " + ("a map block's edge between" if s.get("across") is True else "in one map block" if s.get("across") is False else "blocks not read")
    drowned = [d for d in tr.deaths if str(d.get("cause")).startswith("DROWN")]
    far = [d for d in drowned if elsewhere(tr, d)]
    drowned = [d for d in drowned if d not in far]
    if far:
        words += f"; {len(far)} drowned in another water, far from it (" + ", ".join("x{} y{} z{}".format(*d["where"]) for d in far) + ")"
    if drowned:
        return "fail", [f"{len(drowned)} citizen(s) drowned: {words}"]
    if s.get("leak"):
        return "fail", [f"water got out of it at {s['leak']}: {words}"]
    if is_int(s.get("high_at")):
        return "fail", [f"water stood on the well's own level at {s.get('high')} {_on(tr, s['high_at'])}: {words}"]
    if (s.get("hurt") or 0) > 0:
        return "fail", [f"{s['hurt']} time(s) somebody stood in its deep water: {words}"]
    if s.get("none"):
        return "void", [str(s["none"])]
    if is_int(s.get("gone_at")):
        return "fail", [f"the AI gave it up {_on(tr, s['gone_at'])}: {words}"]
    if is_int(s.get("done_at")):
        if (s.get("most") or 0) < DEPTH:
            return "fail", [f"called done with {s.get('most')}/7 of water: {words}"]
        if s.get("gate") != "shut":
            return ("fail", [f"done, but its gate still stands {s.get('gate')} at the end: {words}"]) if final else None
        if (s.get("depth") or 0) < DEPTH:       # (it was full once: the AI may be about to fill it again)
            return ("fail", [f"done, but at the end it holds {s.get('depth')}/7: {words}"]) if final else None
        if s.get("edge") and s.get("across") is not True:
            return "void", [f"filled, but its plug lies in the water's own map block: the edge asked for was not tried: {words}"]
        return "pass", [f"filled to {s.get('most')}/7 from the brook, its gate shut, nobody in its water: {words}"]
    if s.get("phase") != "build" and tr.day() > PLAN_DAYS:
        return "void", [f"no cistern was planned in {tr.day():.0f} days (at the {s.get('phase')}): {s.get('why') or 'nothing said'}"]
    if not final:
        return None
    return "fail", [f"not finished in {tr.day():.0f} days, at '{s.get('stage')}', {s.get('depth')}/7 deep" + (f", held by: {s['held']}" if s.get("held") else "") + f": {words}"]


KINDS = {"brook": _judged(_brook)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    day = (t - zero) / DAY
    if play == "void":
        return {"op": "brook", "scene": {"phase": "survey", "none": "the survey plans no cistern from it: made up"}}
    stages = {k: zero + int(d * DAY) for k, d in (("digging", 4), ("building", 6), ("filling", 20), ("done", 30)) if day >= d and (play == "pass" or k != "done")}
    s = {"phase": "build" if stages else "survey", "source": "brook", "rise": 2, "tunnel": 14, "stage": list(stages)[-1] if stages else None, "stages": stages, "hurt": 0,
         "depth": 6 if day >= 30 else 0, "most": 6 if day >= 30 else 0, "gate": "shut", "done_at": stages.get("done")}
    return {"op": "brook", "scene": s}
