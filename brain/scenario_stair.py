"""(0.119) Trolls before the old stair the AI has closed for good (merged into scenario_defs, as scenario_dry is; the game's side:
lua/ai-scenario-stair.lua; the rule: planner_stair_wall, stair_wall_on, the owner on 28 Dec: "yes walling stairs is fine").

    stair_trolls    the fort left to itself till it has closed the stair (40 days at most), then every gate shut, everybody in and eight
                    trolls 15-25 tiles from it for five days, no squad sent out: its floor stands, none of them came in

void: the stair was not closed in its days (the reason is told), or no troll ever came within five tiles of it.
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
        "about": "the old stair closed for good by the fort itself within 40 days, then eight trolls at it for five days, the gates shut: its floor "
                 "stands, nobody gets in",
        "stage": ("stair_trolls", {}), "tries_days": 6, "when": {"ready": "stair", "days": 40}, "days": 5, "ask": {"scenes": True},
        "config": {"rules.attack_policy": "never"},
        "rule": {"kind": "stair_trolls", "deaths_max": 3}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _trolls(tr, rule, final, s):
    bare = f"{s['bare']} ticks without a hatch as it was closed" if is_int(s.get("bare")) else "how long it stood without a hatch is not known"
    near = f"the nearest troll {s['near']} tile(s) from it" if is_int(s.get("near")) else "no troll seen"
    words = f"the old stair at x{s.get('x')} y{s.get('y')} z{s.get('z')}: {near}, {s.get('by') or 0} ticks within {CLOSE}; {bare}"
    if is_int(s.get("broken_at")):
        return "fail", [f"its floor was gone {_on(tr, s['broken_at'])}: {words}"]
    if is_int(s.get("in_at")):
        return "fail", [f"a troll stood on the fort's own floor {_on(tr, s['in_at'])}, the stair's floor still there: another way in: {words}"]
    if not final and "resolved" not in tr.steps:
        return None
    if not (s.get("by") or 0) > 0:
        return "void", [f"no troll came to it: not tried: {words}"]
    return "pass", [f"its floor stands, none came in: {words}"]


KINDS = {"stair_trolls": _judged(_trolls)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    s = {"x": 133, "y": 127, "z": 165, "bare": 240, "foes": 8, "near": 1 if play != "void" else 12, "by": 900 if play != "void" else 0, "stands": play != "fail"}
    if play == "fail" and t >= zero + DAY:
        s["broken_at"] = zero + DAY
    return {"op": "stair_trolls", "scene": s}
