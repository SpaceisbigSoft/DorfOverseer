"""(0.111) Faults an outside reader found in the floors' and the digging crew's files, each checked in the code first.

    python tests/test_111_floors_review.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import planner  # noqa: E402,F401
import masterplan_floors as MF  # noqa: E402

lua_test = make_test(before=have_lua)
SRC = whole_src("ai-builder-floors.lua") + whole_src("ai-builder-floors-levels.lua")


def lua_of(body, tail):
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(body + "\n" + tail)


@test("a run asked longer stays asked once a level stands on it: the third of that size no longer goes the old way")
def _():
    import test_r3_g2 as G2
    m, act = G2.drawn(), dict(G2.ACT)
    MF.note_result(m, act, {"ok": True, "floor_big": {"need": 40, "run_max": 30}})
    for _i in range(2):
        assert MF.hint(m, act, {}, dict(G2.TRAITS), G2.CFG)["run_max"] == 40
        MF.note_result(m, act, {"ok": True, "project_id": 9, "floor": {"id": 2, "elevation": 40}})


@test("five free floors of its own and one more: all six are offered")
def _():
    was = MF._more_elevs, MF._tag_district, MF._plan_band
    MF._more_elevs = lambda *a: [30]
    MF._tag_district, MF._plan_band = lambda *a: ("homes", {}), lambda *a: [40, 39, 38, 37, 36]
    ceil, MF.masterplan.ceiling = MF.masterplan.ceiling, lambda *a: None
    spine, MF._spine = MF._spine, lambda *a: None
    try:
        assert MF.elevs_for(None, "bedrooms", {}, {}, {}, {"floors_last_on": True}) == [40, 39, 38, 37, 36, 30]
    finally:
        MF._more_elevs, MF._tag_district, MF._plan_band = was
        MF.masterplan.ceiling, MF._spine = ceil, spine


@test("warm rock whose marks DF takes off again and again: its clock runs on through 'lost', and it is given up")
def _():
    import dig_owner as D
    from planner import Memory
    from planner_core import PLANNER_CONFIG, TICKS_PER_DAY
    m, cfg = Memory(), dict(PLANNER_CONFIG, dig_crew_on=True)
    out = {}
    for day in range(0, 60):
        gone = day % 6 == 5
        dig = {"total": 20, "dug": 0, "digging": 0, "queued": 0 if gone else 1, "stuck": 20 if gone else 0,
               "waiting": [] if gone else ["x1 y1 z1: Dig, no worker, warm stone"], "rock": {} if gone else {"near": 3, "sound": 0}}
        s = {"date": {"year": 250, "tick": 1200 * day}, "projects": {"open": [{"id": 5, "kind": "storage", "phase": "dig", "dig": dig}]},
             "labor": {"miners": 4, "picks": 4}, "dwarves": {"total": 20}, "stocks": {"drink": 900, "prepared_meals": 900}}
        out = D.book(s, m, cfg) or out
    assert out[5]["blame"] >= D.STONE_DAYS, (out, TICKS_PER_DAY)


@lua_test("a named stair already in second place keeps it: the next named goes after it, and none falls off the list")
def _():
    body = SRC[SRC.index("local function with_stair("):SRC.index("-- The stairs a floor may hang on")]
    got = lua_of(body, """
        local function S(i) return {x = i, y = i} end
        local list, named = {S(0), S(1), S(2), S(3), S(4)}, 0
        for i = 1, 4 do
            local put
            list, put = with_stair(list, S(i), nil, 2 + named)
            if put then named = named + 1 end
        end
        local o = {}
        for _, s in ipairs(list) do table.insert(o, s.x) end
        return table.concat(o, ' '), named""")
    assert got == ("0 1 2 3 4", 4), got


@lua_test("a refusal is remembered for the size it was given for, not for every level with as many rooms")
def _():
    key = SRC[SRC.index("    local function refused_key("):SRC.index("    -- (r3 g1) each stair after the first has")]
    a, b, c = lua_of("local kind, hint, units, size = 'dining', {tag = 'homes'}, {1}, {w = 11, d = 11}\n" + key, """
        local f, st = {id = 3, slots = {}, runs = {}}, {x = 1, y = 2}
        local a = refused_key(f, st, 9)
        local same = refused_key(f, st, 9)
        size.w = 5
        return a, same, refused_key(f, st, 9)""")
    assert a == b != c


@lua_test("lua: B's up stair under a plain floor is in nobody's reach; under a way down, or where it can't be told, it is")
def _():
    import test_110_dig_crew as C
    lua, G, _act = C.world()
    lua.execute("G.group['5,5,2'] = 1; SH = false; E.GAME.stair = function(x, y, z) return SH end")
    up = "E.in_reach({x = 5, y = 5, z = 1, kind = 'CarveUpwardStaircase'}, 1)"
    assert not lua.eval(up)
    for shape, reach in (("'STAIR_DOWN'", True), ("'STAIR_UPDOWN'", True), ("'STAIR_UP'", False), ("nil", True)):
        lua.execute(f"SH = {shape}")
        assert bool(lua.eval(up)) is reach, shape
    lua.execute("SH = 'STAIR_DOWN'")
    assert not lua.eval("E.in_reach({x = 5, y = 5, z = 1, kind = 'Dig'}, 1)")


@lua_test("a workshop and its pile rooms fill a run no further than their bays allow")
def _():
    a = SRC.index("    local cl_n = {}")
    body = "local G, room, c, shop_of, cl_cols = ...\n" + SRC[a:SRC.index("    local L_rooms = type(c.uinfo.style)", a)]
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.eval("""function(src, bay)
        local f = assert(load(src .. '\\n local n = 0 while n < 9 and join_cluster(nil, 5) do n = n + 1 end return n'))
        return f({gap = 1, bay = bay}, 23, {units = {{tag = 'shop:Masons', w = 5}}}, {}, {5}) end""")
    assert n(body, 0) == 3 and n(body, 2) == 2, (n(body, 0), n(body, 2))


if __name__ == "__main__":
    sys.exit(finish())
