"""(0.119) Trolls before the old stair the AI has closed for good (merged into scenario_defs, as scenario_dry is; the game's side:
lua/ai-scenario-stair.lua; the rule: planner_stair_wall, stair_wall_on, the owner on 28 Dec: "yes walling stairs is fine").

    stair_trolls    the fort left to itself till it has closed the stair (75 days at most: on 28 Dec it was built on day 39, 40 and 53, once
                    the wagon road's gate was the second), then every gate shut, everybody in and eight
                    trolls 15-25 tiles from it for five days, no squad sent out: what closes it from the inside (a constructed
                    down stair, or a floor, under the hatch) stands, none of them came in. The hatch over it may be broken

void: the stair was not closed in its days (the reason is told; "nobody built it within three days" is a fact about DF, no fault of the AI:
three games of 28 Dec built it within a day), or no troll ever came within five tiles of it.
(stair_wall_on is on as shipped; `--switches-off stair_wall_on`: void, never closed.)
In the armies game of 28 Dec that stair's hatch was broken and two breaches came through it.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import is_int

DAY = 1200
CLOSE = 5

SCENARIOS: dict[str, dict] = {
    "stair_trolls": {
        "about": "the old stair closed for good by the fort itself within 75 days, then eight trolls at it for five days, the gates shut: it stays "
                 "closed, nobody gets in",
        "stage": ("stair_trolls", {}), "tries_days": 6, "when": {"ready": "stair", "days": 75}, "days": 5, "ask": {"scenes": True},
        "config": {"rules.attack_policy": "never"},
        "rule": {"kind": "stair_trolls", "deaths_max": 3}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _trolls(tr, rule, final, s):
    hatch = f"its hatch broken or gone {_on(tr, s['hatch_gone_at'])}" if is_int(s.get("hatch_gone_at")) else "its hatch still there"
    near = f"the nearest troll {s['near']} tile(s) from it" if is_int(s.get("near")) else "no troll seen"
    words = f"the old stair at x{s.get('x')} y{s.get('y')} z{s.get('z')}: {near}, {s.get('by') or 0} ticks within {CLOSE}; {hatch}"
    if is_int(s.get("broken_at")):
        return "fail", [f"what closed it from the inside was gone {_on(tr, s['broken_at'])}: {words}"]
    if is_int(s.get("in_at")):
        return "fail", [f"a troll stood on the fort's own floor {_on(tr, s['in_at'])}, the stair still closed: another way in: {words}"]
    if not final and "resolved" not in tr.steps:
        return None
    if not (s.get("by") or 0) > 0:
        return "void", [f"no troll came to it: not tried: {words}"]
    return "pass", [f"it stays closed, none came in: {words}"]


KINDS = {"stair_trolls": _judged(_trolls)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    s = {"x": 133, "y": 127, "z": 165, "fz": 164, "form": "DownStair", "foes": 8, "near": 1 if play != "void" else 12, "by": 900 if play != "void" else 0, "stands": play != "fail"}
    if play == "fail" and t >= zero + DAY:
        s["broken_at"] = zero + DAY
    return {"op": "stair_trolls", "scene": s}
