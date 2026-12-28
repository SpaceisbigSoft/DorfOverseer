"""(0.118y) Winter water: what kept every other source waiting, and the AI's own bucket tank read as the land's water.

    python tests/test_118y_wells_winter.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG, TICKS_PER_DAY, Memory  # noqa: E402
import planner_wells_winter as W2  # noqa: E402
import planner_wellsafe  # noqa: E402

CFG = PLANNER_CONFIG


def fort(season="summer", month="Galena", tick=170000, temp=24):
    s = json.loads((ROOT / "tests" / "fixtures" / "f1072" / "a_250_autumn.json").read_text(encoding="utf-8"))
    s["date"] = dict(s["date"], season=season, month=month, tick=tick)
    s["env_hazards"]["frost"]["surface_temp"] = 10000 + temp
    s["projects"]["open"] = []
    s["water"].pop("cistern", None)
    return s


def filling(depth, days):
    return {"id": 9, "kind": "well", "phase": "dig", "need": "well", "next": False, "summary": {"filled": True, "well": 1},
            "dig": {"total": 3, "dug": 3}, "filling": {"depth": depth, "days": days, "tiles": 3, "x": 108, "y": 157, "z": 167}}


def winter(s, m=None):
    p, n = [], []
    W2._winter_water_rule(s, m or Memory(), CFG, p, n, {})
    return p, n


class cavern_ok:
    """A cavern well that is allowed, into a layer nobody has found."""

    def __enter__(self):
        self.old = W2.cavern_well_safe, W2.unfound_cavern, W2.cavern_failure_now
        W2.cavern_well_safe, W2.unfound_cavern, W2.cavern_failure_now = lambda *a, **k: True, lambda s: "Cavern1", lambda *a: ""

    def __exit__(self, *a):
        W2.cavern_well_safe, W2.unfound_cavern, W2.cavern_failure_now = self.old


def cavern(p):
    return [x for x in p if x.action.get("type") == "place_well" and x.action.get("cavern")]


@test("a bucket cistern at 2/7 after six weeks of liquid water no longer keeps the other sources waiting; at 3/7, or sooner, it does")
def _():
    with cavern_ok():
        for depth, days, want in ((2, 50, True), (2, 20, False), (3, 50, False)):
            s = fort()
            s["projects"]["open"] = [filling(depth, days)]
            p, n = winter(s)
            assert bool(cavern(p)) is want, (depth, days, [x.action for x in p], n)


@test("frozen: an allowed cavern well is not put off for a bucket cistern nobody can fill before spring")
def _():
    with cavern_ok():
        s = fort("winter", "Moonstone", 310000, -5)
        assert cavern(winter(s)[0]), [x.action for x in winter(s)[0]]
        s = fort()                                   # liquid: the cistern that opens nothing first, as before
        assert not cavern(winter(s)[0])


@test("a built cistern under 3/7 for four weeks is no winter water; one that fills again is")
def _():
    s, m = fort(), Memory()
    s["water"]["cistern_status"] = {"stage": "done", "gate": "open", "lever_linked": True, "depth": 1}
    assert W2.winter_water_need(s, m, CFG) == ""
    s["date"]["tick"] += 20 * TICKS_PER_DAY
    assert W2.winter_water_need(s, m, CFG) == ""
    s["date"]["tick"] += 9 * TICKS_PER_DAY
    assert W2.winter_water_need(s, m, CFG)
    s["water"]["cistern_status"]["depth"] = 5
    assert W2.winter_water_need(s, m, CFG) == ""
    s["water"]["cistern_status"]["depth"] = 1
    assert W2.winter_water_need(s, m, CFG) == "", "counted afresh"


@test("somebody thirsty and the pond's zone asked for: the open chamber goes with it as the last place to try")
def _():
    s = fort()
    s["projects"]["open"] = [filling(2, 20)]
    s["buildings"]["zones"].pop("WaterSource", None)
    s["env_hazards"]["frost"]["zones"], s["env_hazards"]["frost"]["wells"] = [], []
    s["buildings"]["other"]["Well"] = 0
    z = [x for x in winter(s)[0] if x.rule == "water_zone"]
    assert len(z) == 1 and {"x": 108, "y": 157, "z": 167} not in z[0].action["points"], "nobody thirsty"
    s["dwarves"]["needs_medical_care"] = 1
    z = [x for x in winter(s)[0] if x.rule == "water_zone"]
    pts = z[0].action["points"]
    assert len(z) == 1 and len(pts) >= 2 and pts[-1] == {"x": 108, "y": 157, "z": 167} and len(pts) <= 6, pts


@test("nobody outside to read the cold by: from spring on the zone is asked for, in autumn and winter not")
def _():
    for season, month, tick, want in (("spring", "Slate", 40000, True), ("autumn", "Timber", 290000, False),
                                      ("winter", "Opal", 340000, False)):
        s, m = fort(season, month, tick), Memory()
        m.climate_freezes = True
        s["projects"]["open"] = [filling(0, 20)]
        s["buildings"]["zones"].pop("WaterSource", None)
        s["buildings"]["other"]["Well"] = 0
        s["env_hazards"]["frost"].update(zones=[], wells=[], surface_temp=None)
        assert bool([x for x in winter(s, m)[0] if x.rule == "water_zone"]) is want, season


@test("no way to a stranded dwarf is asked again after a week, not only when they move")
def _():
    from planner_water_facts import RESCUE_BOOK, _book, rescue_key
    s, m = fort(), Memory()
    w = {"project_id": 7, "phase": "done", "x": 70, "y": 58, "z": 70, "hz": 63}
    s["well_safety"] = {"watching": True, "wells": [w], "todo": [], "log": [], "book": {"active": []}}
    r = {"id": 31, "name": "Nomal", "x": 72, "y": 59, "z": 60, "cause": "no_path", "in_cavern": True, "out_ticks": 2400}
    s["entrances"] = {"stranded": [r]}
    for days, want in ((3, False), (8, True)):
        _book(m, RESCUE_BOOK)[rescue_key(r, w)] = {"tick": W2.abs_tick(s) - days * TICKS_PER_DAY, "why": "no rock"}
        p, n = [], []
        planner_wellsafe._well_safety_rule(s, CFG, p, n, m)
        assert bool([x for x in p if x.rule == "well_rescue"]) is want, (days, n)


@test("the survey leaves the AI's own bucket tank out: the pool behind it is the nearest")
def _():
    need_lua()
    import test_water as T
    env = T.LUA.execute(T.FAKE, T.SRC)
    env.WATER(50, 51, 99, T.fields(flow_size=2))                    # the tank, under the floor at 100
    env.WATER(70, 51, 99, T.fields(flow_size=7))                    # a real pool
    assert next(iter(env.survey().bodies.values())).nearest.x == 50
    env.reqscript = T.LUA.eval("""function(n) assert(n == 'ai-builder')
        return {filled_chambers = function() return {{x1 = 46, y1 = 47, x2 = 54, y2 = 55, z = 100}} end} end""")
    b = [x for x in env.survey().bodies.values()]
    assert len(b) == 1 and b[0].kind == "pool" and b[0].tiles == 1 and b[0].nearest.x == 70, [dict(x) for x in b]


if __name__ == "__main__":
    finish()
