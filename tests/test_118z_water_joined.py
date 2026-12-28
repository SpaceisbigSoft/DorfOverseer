"""(0.118z water) What the last reading of the joined water change found: a slow tunnel-fed cistern holds no other winter
water up for 84 days, the thirsty's zone keeps its haste, a rescue stair whose top order is lost is planned again, and the
look for a floodgate's tile ends at the first that holds; a far tunnel is led from the water's side.

    python tests/test_118z_water_joined.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_118y_corner_gate as C  # noqa: E402
import test_118y_wells_rescue as WR  # noqa: E402
import test_118y_wells_winter as WW  # noqa: E402

harness.RESULTS.clear()
R = WR.R


@test("a cistern still filling at 2/7 after four weeks no longer holds the other winter water up; sooner, or at 3/7, it does")
def _():
    with WW.cavern_ok():
        for depth, days, want in ((2, 29, True), (2, 20, False), (3, 29, False)):
            s, m = WW.fort("winter", "Moonstone", 290000, -5), WW.Memory()
            s["water"]["cistern_status"] = {"stage": "filling", "gate": "open", "lever_linked": True, "depth": depth}
            assert not WW.cavern(WW.winter(s, m)[0])
            s["date"]["tick"] += days * WW.TICKS_PER_DAY
            p, n = WW.winter(s, m)
            assert bool(WW.cavern(p)) is want, (depth, days, n)


@test("the zone asked for the thirsty goes before the ordinary asks, as the chamber's own zone did")
def _():
    s = WW.fort()
    s["projects"]["open"] = [WW.filling(2, 20)]
    s["buildings"]["zones"].pop("WaterSource", None)
    s["env_hazards"]["frost"]["zones"], s["env_hazards"]["frost"]["wells"] = [], []
    s["buildings"]["other"]["Well"] = 0
    before = [x for x in WW.winter(s)[0] if x.rule == "water_zone"][0].priority
    s["dwarves"]["needs_medical_care"] = 1
    z = [x for x in WW.winter(s)[0] if x.rule == "water_zone"]
    assert before > 1 and len(z) == 1 and z[0].priority == 1, (before, [x.priority for x in z])


@test("a rescue stair whose upper step lost its order is not waited for, though the steps under it are marked")
def _():
    WR.ground()
    assert R.WS.rescue(72, 58, 60, None, False).ok
    R.W.set(71, 58, 63, WR.T({"shape": "STAIR_UPDOWN", "designated": False}))
    for z, marked in ((62, False), (61, True), (60, True)):
        R.W.set(71, 58, z, WR.T({"shape": "WALL", "material": "STONE", "designated": marked}))
    R.LUA.execute("df.global.cur_year_tick = 100 + 4 * 1200")
    r = R.WS.rescue(72, 58, 60, None, True)
    assert not r.digging, r.error
    R.W.set(71, 58, 62, WR.T({"shape": "WALL", "material": "STONE", "designated": True}))
    assert R.WS.rescue(72, 58, 60, None, True).digging


@test("a tunnel of 190 tiles behind a gate that does not hold: the first tile that holds, and no look at all the others")
def _():
    lua, B = C.RH.BL, C.RH.B
    p = lua.eval("""(function()
        local path = {{x = 45, y = 56}, {x = 46, y = 56}}
        for i = 3, 190 do path[i] = {x = 44 + i, y = 56} end
        return {tunnel_path = path, floodgate = {x = 45, y = 56}, shaft = {x = 45, y = 57}, cistern = {x1 = 40, x2 = 44, y1 = 58, y2 = 62, z = 79}}
    end)()""")
    calls, old = [], B.cistern_gate_holds
    B.cistern_gate_holds = lambda q, i: (calls.append(i), old(q, i))[1]
    try:
        spot, other = B.cistern_gate_spot(p)
        assert (spot.x, spot.y) == (46, 56) and other is True and len(calls) <= 4, (spot and spot.x, other, len(calls))
        p.floodgate = lua.table_from({"x": 50, "y": 56})
        spot, other = B.cistern_gate_spot(p)
        assert spot.x == 50 and other is False, "one that holds stays where it is"
    finally:
        B.cistern_gate_holds = old


@test("a far tunnel led from the water's side: as short as the walk of the whole disc, on 12 made-up forts, in fewer steps")
def _():
    import test_117_speed_cistern as TC
    found = none = long = 0
    steps = [0, 0]
    was = TC.RH.B.CISTERN_LED_FROM
    try:
        for seed in range(12):
            lua, B = TC.fort(seed, 1 + seed % 6)
            got = []
            for i, led in enumerate((0, 1000)):
                B.CISTERN_LED_FROM = led
                rests = lua.eval("function() N = 0 return function() N = N + 1 return false end end")()
                a, _n = TC.ask(lua, B.plan_cistern, 60, breath=rests)
                steps[i] += lua.eval("N")
                got.append(a)
            (p, w), (q, v) = got
            assert (p is None) == (q is None), (seed, w, v)
            if p is None:
                none += 1
                assert w == v, (seed, w, v)
                continue
            found, long = found + 1, max(long, p["tunnel"])
            assert p["score"] == q["score"] and p["tunnel"] == q["tunnel"], (seed, p["score"], q["score"], p["tunnel"], q["tunnel"])
    finally:
        B.CISTERN_LED_FROM = was
    print("   plans", found, "none", none, "longest", long, "rests", steps)
    assert found > 4 and steps[0] < steps[1], (found, steps)


if __name__ == "__main__":
    finish()
