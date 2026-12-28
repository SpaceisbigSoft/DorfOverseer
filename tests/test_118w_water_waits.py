"""(0.118w water) What waited for ever or was given up for nothing: a floodgate the water went round, a far pool a puddle hid,
a power work retired for want of two mechanisms, a cavern well's lever link asked for no more, an old shaft that hid the next.

    python tests/test_118w_water_waits.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import planner_wells_water as WW  # noqa: E402
import test_112_power_pump as PP  # noqa: E402
import test_117_speed_cistern as TC  # noqa: E402
import test_planner as TP  # noqa: E402

harness.RESULTS.clear()
RH = TC.RH


@test("cistern: a puddle or a salt pool near by does not keep the search from the far pool; a real one does, and one of unknown size")
def _():        # (first: TC.fort loads the search of 0.116 over this one)
    RH.river_fort()
    RH.BL.execute("""function NEAR(b)
      FAKEW = {ok = true, map = {w = 288}, bodies = {b}, waters = {{kind = 'pool', flow = 'stagnant', salt_share = 0, d = 130, reach = 140,
               nearest = {x = 1, y = 2, z = 3, d = 130}}}}
      return true end""")

    def far(**kw):
        RH.BL.globals().NEAR(RH.BL.table_from({"kind": "pool", "nearest": RH.BL.table_from({"x": 1, "y": 2, "z": 3, "d": 20}), **kw}))
        return RH.B.cistern_far_len(30)
    want = 140 + RH.B.CISTERN_HALF + 4
    assert far(tiles=10, salt_share=0) == want and far(tiles=400, salt_share=100) == want
    assert far(tiles=20, salt_share=0) is None and far(tiles=400, salt_share=40) is None and far() is None


def past_the_gate(p):
    """A tile of the way behind the gate that touches the room (or the shaft), a corner too: water needs no gate there."""
    c = p["shaft"] and dict(x1=p["shaft"]["x"], x2=p["shaft"]["x"], y1=p["shaft"]["y"], y2=p["shaft"]["y"]) or p["cistern"]
    return [q for q in p["tunnel_path"][1:] if c["x1"] - 1 <= q["x"] <= c["x2"] + 1 and c["y1"] - 1 <= q["y"] <= c["y2"] + 1]


@test("cistern: on 48 made-up forts no tunnel touches the room or the shaft behind its floodgate; as many plans as before")
def _():
    plans = was = bad = 0
    try:
        for seed in range(48):
            lua, B = TC.fort(seed, seed % 9, seed % 3 == 0)
            B.CISTERN_GATE_HOLDS = False
            old = TC.ask(lua, B.PLAN_NOW, 30)[0][0]
            B.CISTERN_GATE_HOLDS = True
            new = TC.ask(lua, B.PLAN_NOW, 30)[0][0]
            was += old is not None
            bad += old is not None and bool(past_the_gate({"shaft": None, **old}))
            if new is not None:
                plans += 1
                assert not past_the_gate({"shaft": None, **new}), (seed, new["shaft"] if "shaft" in new else None, new["tunnel_path"])
    finally:
        RH.B.CISTERN_GATE_HOLDS = False
    print("   plans", was, "->", plans, "; of the old ones round their gate:", bad)
    assert bad > 0 and plans >= was - 1, (was, plans, bad)


@test("pump power: no mechanism free is no link lost; a link lost three times still gives the work up")
def _():
    g, seen, r = PP.built()
    seen, r = g.run("power", days=90, until=("linking",), source="wheel")
    assert seen[-1] == "linking", (seen, dict(r))
    g.lua.execute("""local env, W = ...
      W.links, W.asked, W.none = {}, 0, true
      env.is_linked = function() return false end
      env.link_pending = function() return false end
      env.link = function()
        W.asked = W.asked + 1
        if W.none then return {ok = false, error = 'a link needs 2 free mechanisms (0 free)', mechanisms_needed = 2} end
        return {ok = true}
      end""", g.env, g.W)
    for _i in range(8):
        r = g.step("power")
        assert "mechanisms" in r.error and g.wk("power").stage == "linking", dict(r)
    g.W.none = False
    for _i in range(3):
        assert "asked for again" in g.step("power").error
    r = g.step("power")
    assert g.wk("power").stage == "held" and "lost 3 times" in r.error and g.W.asked == 11, (dict(r), g.W.asked)


@test("cavern well: a link lost three times is asked for again with other mechanisms, or after four weeks with the same")
def _():
    B, lua = RH.B, RH.BL
    was = B.now_tick
    B.now_tick = lua.eval("function() return NOW end")
    try:
        lua.execute("NOW = 100000")
        sg = lua.table_from({"link_lost": 3, "link_mechs": "11,12", "link_lost_at": 100000})
        assert B.shaft_link_again(sg, "11,12") is False and B.shaft_link_again(sg, "11,14") is True
        lua.execute("NOW = 100000 + 27 * 1200")
        assert B.shaft_link_again(sg, "11,12") is False
        lua.execute("NOW = 100000 + 28 * 1200")
        assert B.shaft_link_again(sg, "11,12") is True
        sg.link_lost = 2
        assert B.shaft_link_again(sg, "11,12") is False
    finally:
        B.now_tick = was


@test("cavern well: the brain asks for that link once the bridge says so, and not before")
def _():
    s = TP.fort()
    s["others_on_map"]["threats"] = []
    a = {"project_id": 218, "x": 115, "y": 44, "z": 154, "elevation": 26, "state": "none", "gate": "unlinked", "gate_hatch_built": True,
         "gate_hatch_standing": True, "gate_mechanisms": 2, "gate_mechanisms_reachable": 2, "gate_link_lost": 3}
    s["projects"]["well_lids"] = [a]

    def asked():
        props, notes = [], []
        WW._well_lid_rule(copy.deepcopy(s), props, notes)
        return [p for p in props if p.action.get("type") == "well_shaft"], notes
    acts, notes = asked()
    assert not acts and any("waits for others" in n for n in notes), (acts, notes)
    a["gate_link_again"] = True
    acts, notes = asked()
    assert acts and "link them" in acts[0].reason, (acts, notes)


@test("cavern well: an old shaft with no place for a floor does not hide the next one that has it")
def _():
    RH.river_fort()
    lua, B = RH.BL, RH.B
    data = lua.execute("""local W = ...
      local function shaft(id, x)
        for z = 77, 80 do W.set(x, 60, z, {shape = 'EMPTY'}) end
        return {id = id, kind = 'well', phase = 'cancelled', anchor = {x = x, y = 60}, z = 80, shaft = {79, 78, 77},
                shaft_stairs = {{x = x + 1, y = 60, z = 80, key = 'j'}}}
      end
      local d = {list = {shaft(1, 40), shaft(2, 50)}}
      for _, c in ipairs({{39, 60}, {40, 59}, {40, 61}}) do W.set(c[1], c[2], 80, {shape = 'EMPTY'}) end
      W.set(49, 60, 80, {shape = 'FLOOR'})
      return d""", RH.BW)
    r = B.revive_cavern_well(data, None, True)
    assert data.list[1].revive_why and r is not None and r.project_id == 2, (data.list[1].revive_why, r and dict(r))


if __name__ == "__main__":
    finish()
