"""(0.118y r-water) What the readers of 0.118w's water left open: a toppled lever's link asked for for ever, a waterwork's link in no
sum of the mechanisms that wait, and a survey's old cistern plan whose tunnel goes round its floodgate.

    python tests/test_118y_r-water_links.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import planner_mechanisms as PM  # noqa: E402
import test_112_power_pump as PP  # noqa: E402
import test_117_speed_cistern as TC  # noqa: E402
import test_waterworks as TW  # noqa: E402
from test_item30_mechanisms import fort  # noqa: E402

harness.RESULTS.clear()
RH = TC.RH

GONE = """local env, W = ...
  W.asked = 0
  env.is_linked = function() return false end
  env.link_pending = function() return false end
  env.link = function() W.asked = W.asked + 1 return {ok = false, rejected = true, error = 'no lever with id 7'} end"""


@test("cistern: open water under 100 tiles, which the plan refuses, neither stops the far search nor is its goal; with small pools asked for it does")
def _():        # (first: TC.fort loads the search of 0.116 over this one)
    RH.river_fort()
    lua, B = RH.BL, RH.B
    lua.execute("""function FARW(near, tiles, underground)
      FAKEW = {ok = true, map = {w = 288}, bodies = {near}, waters = {
        {kind = 'pool', flow = 'stagnant', salt_share = 0, d = 60, reach = 60, tiles = tiles, underground = underground, nearest = {x = 1, y = 2, z = 3, d = 60}},
        {kind = 'lake', flow = 'stagnant', salt_share = 0, d = 130, reach = 140, tiles = 900, nearest = {x = 1, y = 2, z = 3, d = 130}}}}
      end""")

    def far(kind, n, tiles=85, underground=None):
        lua.globals().FARW(lua.table_from({"kind": kind, "tiles": n, "salt_share": 0, "nearest": lua.table_from({"x": 1, "y": 2, "z": 3, "d": 20})}),
                           tiles, underground)
        return B.cistern_far_len(30)
    more = B.CISTERN_HALF + 4
    assert far("surface", 85) == 140 + more and far("surface", 85, tiles=100) == 60 + more
    assert far("surface", 85, underground=True) == 60 + more
    assert far("surface", 100) is None and far("pool", 85) is None
    B.CISTERN_POOL = True
    try:
        assert far("surface", 85) is None and far("surface", 10) == 60 + more
    finally:
        B.CISTERN_POOL = False


@test("power and moat: a lever that is gone gives the work up after three tries, as before 0.118w")
def _():
    g, seen, r = PP.built()
    seen, r = g.run("power", days=90, until=("linking",), source="wheel")
    assert seen[-1] == "linking", (seen, dict(r))
    g.lua.execute(GONE, g.env, g.W)
    for _i in range(4):
        r = g.step("power")
    assert g.wk("power").stage == "held" and "lost 3 times" in r.error and g.W.asked == 3, (dict(r), g.W.asked)

    env, W = TW.moat_world()
    TW.step(env, "moat"); TW.step(env, "moat")
    wk = W.saved["ai-overseer/waterworks"].works.moat
    W.dig_all(wk.plan.dig)
    TW.step(env, "moat")
    W.dig_all(wk.plan.dig2)
    TW.step(env, "moat")
    W.build_all()
    assert TW.step(env, "moat").stage == "linking"
    TW.LUA.execute(GONE, env, W)
    for _i in range(4):
        r = TW.step(env, "moat")
    assert r.stage == "held" and "lost 3 times" in r.error and W.asked == 3, (dict(r), W.asked)


@test("a waterwork's link counts among the links that wait; one linked, on its way, shut or unbuilt does not")
def _():
    def need(**row):
        s = fort(0, waterworks={"works": {"moat": dict({"kind": "moat"}, **row)}, "refused": {}})
        return sum(n for what, n, _ in PM.mechanism_demand(s) if what == "the waterworks")
    assert need(stage="linking", linked=False) == 2 and need(stage="linking") == 2 and need(stage="building", build_left=0) == 2
    for row in ({"stage": "linking", "linked": True}, {"stage": "linking", "link_pending": True}, {"stage": "linking", "shut": "a flood"},
                {"stage": "building", "build_left": 1}, {"stage": "building"}, {"stage": "digging"}, {"stage": "done"}):
        assert need(**row) == 0, row


@test("cistern: a plan made before 0.118w whose tunnel turns round its floodgate is not taken with its gate there; the new ones are")
def _():
    old_bad = new_ok = 0
    try:
        for seed in range(24):
            lua, B = TC.fort(seed, seed % 9, seed % 3 == 0)
            for holds in (False, True):
                B.CISTERN_GATE_HOLDS = holds
                p = lua.eval("function(B) return (B.plan_cistern(1, 6, {tunnel = 30, seconds = 60})) end")(B)
                if p is None:
                    continue
                c = p.shaft and (p.shaft.x, p.shaft.y, p.shaft.x, p.shaft.y) or (p.cistern.x1, p.cistern.y1, p.cistern.x2, p.cistern.y2)
                q = p.tunnel_path[2]
                turns = q is not None and q.x in (c[0] - 1, c[2] + 1) and q.y in (c[1] - 1, c[3] + 1)
                B.CISTERN_GATE_HOLDS = False
                good = B.cistern_plan_valid(p)
                good = good if isinstance(good, bool) else good[0]
                B.CISTERN_GATE_HOLDS = True
                r = B.cistern_plan_valid(p)
                if turns:             # (its gate further down the tunnel, or no tile holds: test_118y_corner_gate)
                    assert not holds and good, seed
                    if r is True:
                        assert (p.floodgate.x, p.floodgate.y) != (p.tunnel_path[1].x, p.tunnel_path[1].y), seed
                    else:
                        assert r[0] is False and "round its floodgate" in r[1], (seed, r)
                    old_bad += 1
                elif good:
                    assert r is True, (seed, r)
                    new_ok += holds
    finally:
        TC.RH.B.CISTERN_GATE_HOLDS = False
    assert old_bad and new_ok, (old_bad, new_ok)


@test("cavern well: an old shaft whose floor the game will not dig does not hide the next one")
def _():
    RH.river_fort()
    lua, B = RH.BL, RH.B
    lua.globals().REFUSE_B = B
    r = lua.execute("""local W = ...
      local B = REFUSE_B
      local function shaft(id, x)
        for z = 77, 80 do W.set(x, 60, z, {shape = 'EMPTY'}) end
        return {id = id, kind = 'well', phase = 'cancelled', anchor = {x = x, y = 60}, z = 80, shaft = {79, 78, 77},
                shaft_stairs = {{x = x + 1, y = 60, z = 80, key = 'j'}}}
      end
      local d = {list = {shaft(1, 40), shaft(2, 50)}}
      W.set(49, 60, 80, {shape = 'FLOOR'})
      local beside, land, qf, save = B.well_floor_beside, B.well_landing, B.quickfort_apply, B.save_projects
      B.well_floor_beside = function(x) return x == 50 end
      B.well_landing = function(x, y) return {x = x - 1, y = y} end
      B.quickfort_apply = function() return {} end
      B.save_projects = function() return true end
      local ok, out = pcall(B.revive_cavern_well, d, 4, false)
      B.well_floor_beside, B.well_landing, B.quickfort_apply, B.save_projects = beside, land, qf, save
      return {ok = ok, out = out, why = d.list[1].revive_why, phase = d.list[1].phase, two = d.list[2].phase}""", RH.BW)
    assert r.ok and r.out.ok and r.out.project_id == 2, (r.ok, r.out if not r.ok else dict(r.out))
    assert "would not dig" in r.why and r.phase == "cancelled" and r.two == "dig"


if __name__ == "__main__":
    finish()
