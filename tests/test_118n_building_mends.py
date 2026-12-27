"""(0.118, the joined code read once more by Codex and Gemini, building) What of it held.

    python tests/test_118n_building_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import test_118_water_pool as P  # noqa: E402
import test_118_water_shaft as V  # noqa: E402
import test_118_water_whole as Q  # noqa: E402
import test_118c_tables_way as Y  # noqa: E402
import test_builder as G  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402


@test("a shore under a roof: a river in the second ring, or a shallow one, makes the water beside it river water")
def _():
    need_lua()
    T = G.LUA.table_from

    def ask(roof, **river):
        G.W.reset()
        G.pond()
        for x in range(64, 80):
            for y in range(42, 55):
                G.W.set(x, y, 80, T({"outside": not roof}))
        for x in range(70, 74):
            for y in range(48, 52):
                edge = x in (70, 73) or y in (48, 51)
                if river.get("depth") and edge or not river.get("depth") and not edge:
                    G.W.set(x, y, 79, T({"material": "RIVER", "depth": river.get("depth", 7)}))
                elif edge:
                    G.W.set(x, y, 79, T({"depth": 4}))
        return G.well(dry=True)
    assert ask(False).ok, "outside it runs off"
    r = ask(True)
    assert not r.ok and "under a roof" in r.error, (r.ok, r.error, r.x, r.y)
    G.W.reset()
    G.pond()
    for x in range(64, 80):
        for y in range(42, 55):
            G.W.set(x, y, 80, T({"outside": False}))
    assert G.well(dry=True).ok, "a still pool under a roof: as before"


def gallery_well():
    S, L, T = V.S, V.L, V.T
    S._reset()
    L.execute(S.GAME_FAKE)
    L.execute("df.building_type.Door = 6; df.building_type[6] = 'Door'")
    S.add_project(S.well_rec(9, phase="done", fort_door=T({"x": 72, "y": 61, "z": 70, "kind": "door"}),
                             shaft_gate=T({"lever": T({"x": 72, "y": 60, "z": 70})}),
                             rescue=T({"cells": T([T({"x": 74, "y": 58, "z": 63}), T({"x": 74, "y": 58, "z": 62})])})))
    for z in range(63, 71):
        V.W.set(70, 58, z, T({"shape": "EMPTY"}))
    L.execute("LEV = MKS(72, 60, 70, 8, true, 3); HAT = MKS(70, 58, 63, 7, true); LINKS[HAT.id] = {LEV.id}")
    return T({"x": 72, "y": 61, "z": 70})


@test("the gallery's door is left open only while the rescue stair's hatch is locked; somebody on that stair: not shut on him")
def _():
    o = gallery_well()
    try:
        V.W.set(74, 58, 63, V.T({"shape": "STAIR_DOWN"}))
        V.L.execute("RH = MKS(74, 58, 63, 7, true)")
        assert V.WS.door_seal_skip(o) is None, "built, not locked: a way in"
        V.L.execute("RH.door_flags.forbidden = true")
        assert V.WS.door_seal_skip(o)
        V.S.cits()
        assert V.WS.door_blocked(o) is None
        V.S.cits({"id": 2, "name": "Uzol", "x": 74, "y": 58, "z": 62})
        assert V.WS.door_blocked(o) == "Uzol"
    finally:
        V.S.cits()
        V.L.execute(V.S.GAME_CLEAN)


@test("the shaft's watcher asks for everybody itself, also when the step hands it the citizens")
def _():
    S, L, WS = V.S, V.L, V.WS
    S._reset()
    S.add_project(S.well_rec(7, phase="dig"))
    L.execute("""JOBS = {{id = 41, x = 70, y = 58, z = 66, suspended = false}}
                 WS.JOBS_FN = function() return JOBS end
                 WS.SUSPEND_FN = function(row, on) row.suspended = on; return true end
                 REAL_ALL = WS.everybody
                 WS.everybody = function() return {{id = 9, name = 'a resident', x = 70, y = 58, z = 65}} end""")
    try:
        r = WS.watch_once(V.B.load_projects(), L.eval("{}"))
        assert r.suspended == 1, dict(r)
    finally:
        L.execute("WS.everybody = REAL_ALL")


@test("a chamber tile the game refuses: only what this well marked is taken back")
def _():
    Q.T.W.reset()
    Q.cistern_rock()
    T = Q.T.LUA.table_from
    Q.T.LUA.execute("""local B = ...; UNDONE, ASKED, REAL_QF = 0, 0, B.quickfort_apply
        B.quickfort_apply = function(mode, cells, z, x, y, cmd, ...)
            if mode == 'dig' and z == 70 and cmd == 'undo' then UNDONE = UNDONE + 1 end
            if mode == 'dig' and cells[1].text == 'd2' and z == 70 and not cmd then
                ASKED = ASKED + 1
                if ASKED == 2 then return {} end
            end
            return REAL_QF(mode, cells, z, x, y, cmd, ...) end""", Q.T.B)
    try:
        r = Q.T.B.place_well(T({"filled": True, "tiles": 3, "fill_first": True}), T({"year": 148, "tick": 100}), False)
        assert not r.ok and "chamber" in r.error, r.error
        assert Q.T.LUA.eval("UNDONE") == 1 and Q.T.designated_count() == 0, Q.T.LUA.eval("UNDONE")
    finally:
        Q.T.LUA.execute("local B = ...; B.quickfort_apply = REAL_QF", Q.T.B)


# (from here on the shared fort's walk areas are the floors' own)
def way():
    Y.T._reset()
    return Y.behind()


@test("the hall raised with a level: a stair to be dug in it is left a stair")
def _():
    need_lua()
    _a, b, near, last = way()
    T = Y.LUA.table_from
    (x, y), (u, v) = sorted(last)[0], sorted(near)[0]
    Y.W.set(x, y, 63, T({"designated": True, "dig": "UpDownStair", "dig_text": "i4"}))
    Y.LUA.execute("df.job_type.CarveUpDownStaircase, df.job_type[4] = 4, 'CarveUpDownStaircase'")
    Y.T.job(u, v, 63, 4)
    r = Y.B.prioritize_project(b, 2)
    assert r.ok and r.hall == 4, dict(r)
    assert Y.W.get(x, y, 63).dig_text == "i4" and Y.W.jobs[f"{u},{v},63"] is not None


@test("the digging told to yield: the hall that was raised with a level goes back with it")
def _():
    _a, b, near, last = way()
    Y.LUA.execute("""local B = ...
      KEPT_REQ = reqscript
      local C = {GAME = {priority = function(x, y, z)
        local t = B.tile_info(x, y, z)
        return t and tonumber(tostring(t.dig_text or ''):match('%d')) or 4 end}}
      reqscript = function(n) if n == 'ai-feat-dig_crew' then return C end return KEPT_REQ(n) end""", Y.B)
    try:
        assert Y.B.prioritize_project(b, 1).hall == 6
        assert {Y.W.get(x, y, 63).dig_text for x, y in near | last} == {"d1"}
        assert list(Y.B.yield_dig(2).values()) == [b]
        assert {Y.W.get(x, y, 63).dig_text for x, y in near | last} == {"d2"}
    finally:
        Y.LUA.execute("reqscript = KEPT_REQ")


@test("a neck's first column is one tile wide for the way to a level too: a neighbour's marks beside it are not on the way")
def _():
    _a, b, near, last = way()
    LUA, B, W = Y.LUA, Y.B, Y.W
    n = len(B.hall_way(Y.E.project(b), B.job_tiles(True)))
    out = LUA.execute("""local B, W, p = ...
      local M = B.FLOORS_PART_LOCALS.floor_modules().plan
      local st = type(p.stair) == 'table' and p.stair or B.anchor_of(p)
      local real, rec = M.find_floor, nil
      M.find_floor = function(...) rec = real(...) return rec end
      B.hall_way(p, {})
      M.find_floor = real
      local r for _, q in ipairs(rec.runs) do if (q.len or 0) > 1 and not r then r = q end end
      local n = r.node == 5 and 2 or 1
      local u = n + 1
      local cells = {}
      for _, v in ipairs({-1, 1}) do
        local x, y = st.x + r.ox + u * r.dx - v * r.dy, st.y + r.oy + u * r.dy + v * r.dx
        W.set(x, y, p.z, {shape = 'WALL', designated = true})
      end
      M.find_floor = function(...) local f = real(...) for _, q in ipairs(f.runs) do if q.id == r.id then q.neck = true end end return f end
      local with = #B.hall_way(p, B.job_tiles(true))
      M.find_floor = function(...) local f = real(...) for _, q in ipairs(f.runs) do if q.id == r.id then q.neck = nil end end return f end
      local without = #B.hall_way(p, B.job_tiles(true))
      M.find_floor = real
      return {with, without}""", B, W, Y.E.project(b))
    assert (out[1], out[2]) == (n, n + 2), (n, out[1], out[2])


@test("a surface hall's roof stair never built, or its roof tile refused: the hole is floored, or asked for again")
def _():
    import test_halls as H
    B, W, T = H.B, H.W, H.T
    keep, B.now_tick = B.now_tick, H.LUA.eval("function() return W_NOW end")
    step = lambda: B.place_hall("field_hall", False)  # noqa: E731

    def to_roof():
        H._reset()
        H.LUA.execute("W_NOW = 1000000")
        H.field(40, 40, 80, 80)
        step()
        H.build_all(80, ("Cw",), H.SHAPE.get)
        step()
        up = H.placed("build", "Cu")[0]
        W.set(up.x, up.y, 80, T({"building": True}))
        H.LUA.execute("W_NOW = W_NOW + 61 * 1200")
        assert step().stage == "roof"
        for c in H.placed("build", "Cf"):
            W.set(c.x, c.y, c.z, T({"building": True}))
        return up
    top = lambda up: [c.text for c in H.placed("build") if c.z == 81 and (c.x, c.y) == (up.x, up.y)]  # noqa: E731
    try:
        up = to_roof()
        H.LUA.execute("W_NOW = W_NOW + 61 * 1200")
        r = step()
        assert r.stage == "roof" and top(up) == ["Cf"], (dict(r), top(up))
        # refused once
        up = to_roof()
        W.set(up.x, up.y, 80, T({"building": False, "shape": "STAIR_UP"}))
        H.LUA.execute("""local B = ... KEPT_TRY = B.qf_try
            B.qf_try = function(mode, cells, z, ...) if z == 81 then return nil, 'x' end return KEPT_TRY(mode, cells, z, ...) end""", B)
        try:
            assert not step().ok and not top(up)
        finally:
            H.LUA.execute("local B = ... B.qf_try = KEPT_TRY", B)
        step()
        assert top(up) == ["Cd"], top(up)
    finally:
        B.now_tick = keep


@test("a small pool grown past the least since it was planned at still fills its cistern")
def _():
    p, why, valid = P.plan(True)
    assert valid is True, why
    P.T.B.CISTERN_POOL = True
    try:
        P.T.BL.execute("""local W = ...
            for y = 48, 72 do for x = 88, 94 do
              W.set(x, y, 81, {shape = 'FLOOR', material = 'POOL', liquid = true, depth = 7, outside = true, stagnant = true})
              W.set(x, y, 82, {shape = 'EMPTY', material = 'AIR', outside = true})
            end end""", P.T.BW)
        ok = P.T.B.cistern_pool_fills(p.water.x, p.water.y, p.intake_z or p.cistern.z, 25, 34, 1)
        assert ok is True
    finally:
        P.T.B.CISTERN_POOL = False


@test("no walk area read: a stair to the magma still wants a free floor under a roof at its top")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-waterworks-plans.lua").read_text(encoding="utf-8")
    fn = src[src.index("local function stands_in("):src.index("MAGMA_TAP_ON = false")]
    ask = L.execute("local t, g; T = function() return t end; citizen_groups = function() return g end; walk_group = function() return 3 end\n"
                    + fn + "return function(a, b) t, g = a, b return stands_in(1, 1, 1) end")
    T = L.table_from
    assert ask(T({"shape": "FLOOR"}), T({})) and ask(T({"shape": "FLOOR"}), T({3: True}))
    for t in ({"shape": "WALL"}, {"shape": "FLOOR", "outside": True}, {"shape": "FLOOR", "liquid": True}, {"shape": "FLOOR", "building": True}):
        assert not ask(T(t), T({})), t
    assert not ask(T({"shape": "FLOOR"}), T({4: True}))


@test("the brain waits for the water survey only when its plan could be used and nobody needs water now")
def _():
    D = P.D
    held = lambda s, **cfg: any("survey first" in x for x in D.winter(s, cfg={**P.ON, **cfg})[1])  # noqa: E731
    assert held(P.young({}))
    assert not held(P.young({}), cistern_hold=True)
    s = P.young({})
    s["dwarves"]["needs_medical_care"] = 2
    assert not held(s)
    s = P.young({})
    del s["water"]
    assert not held(s)


@test("a lever's pull inherited for one way of the floodgate: its days are not counted for the other way")
def _():
    import planner_cistern_pull as CP
    from planner import Memory
    from planner_core import TICKS_PER_DAY
    m = Memory()

    def ask(day, **st):
        s = {"date": {"year": 260, "tick": 50000 + day * TICKS_PER_DAY}, "wall_time": day * 1000}
        return CP.cistern_pull_plan(s, {"stage": "done", "pull_pending": True, **st}, m, [])
    assert ask(0, gate="shut", depth=2) == "wait"
    assert ask(20, gate="open", depth=7) == "wait", "a pull just seen is waited for"
    assert ask(20 + CP.CISTERN_INHERITED_DAYS, gate="open", depth=7) == "ask"


if __name__ == "__main__":
    sys.exit(finish())
