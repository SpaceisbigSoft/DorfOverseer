"""(0.116c, swimin) The gate scan and "deep water is the gate" against what swims. Drawn maps.

    python tests/test_116c_swimin_gates.py
"""
from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_gates_why as WHY  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")

GAME = r"""
local src, wet, levels = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-gates', 't', env))()
local W = {rows = {}}
for z, text in pairs(levels) do
    W.rows[z] = {}
    local y = 0
    for line in text:gmatch('[^\n]+') do W.rows[z][y] = line; y = y + 1 end
end
-- # rock  . fort floor  o the open  , cavern floor  ~ cavern water over its bed  = cavern water, open space (over deeper water)
-- * the same in the open (a lake of two levels)  w fort floor under deep water  F fortification in 7/7, f in 6/7  e air  C the fort's own water, open space
local SHAPE = {['#'] = 'WALL', F = 'FORTIFICATION', f = 'FORTIFICATION', ['='] = 'EMPTY', ['*'] = 'EMPTY', C = 'EMPTY', e = 'EMPTY'}
local DEEP = {['~'] = 7, ['='] = 7, ['*'] = 7, C = 7, w = 7, F = 7, f = 6, O = 7}
function env.tile(x, y, z)
    local r = W.rows[z] and W.rows[z][y]
    local c = r and x >= 0 and r:sub(x + 1, x + 1) or ''
    if c == '' then return nil end
    local s = SHAPE[c] or 'FLOOR'
    return {walk = s == 'FLOOR', shape = s, outside = c == 'o' or c == '*' or c == 'O', feature = c == ',' or c == '~' or c == '=', special = false, hidden = false,
            canopy = false, liquid = DEEP[c] ~= nil, depth = DEEP[c] or 0, magma = W.magma == true and DEEP[c] ~= nil, material = 'STONE', occupied = false}
end
env.GAME_TILE = nil
function env.map_size() return 30, 19, 7 end
function env.gate_buildings() return {} end
env.building_at = function() return nil end
env.reqscript = function(n)
    if n ~= 'ai-wet-ways' or not wet then error('no module ' .. n) end
    if not W.wet then W.wet = setmetatable({}, {__index = _G}); assert(load(wet, n, 't', W.wet))() end
    return W.wet
end
function W.scan(x, y, z)
    env.SCAN_MEMO = {porch = {}}
    env.cache, env.edge_cache = {}, {}
    local es = env.find_entrances({{x = x, y = y, z = z}}, {})
    local T = function(a, b, c) return env.tile(a, b, c) end
    local r = W.wet and W.wet.survey(env.SCAN_MEMO.wets, T, function(k) return k % 4096, (k // 4096) % 4096, k // (4096 * 4096) end,
                                     function(a, b, c) return (c * 4096 + b) * 4096 + a end)
    env.SCAN_MEMO = nil
    return #es, r
end
return W, env
"""


def world(levels):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    p = LUA / "ai-wet-ways.lua"
    lv = {z: "\n".join(["#" * 30] * 19) for z in range(7)}
    for z, rows in levels.items():
        lv[z] = "\n".join((rows[y] if y < len(rows) else "").ljust(30, "#") for y in range(19))
    return lua.execute(GAME, module_src("ai-gates.lua"), p.read_text(encoding="utf-8") if p.exists() else None, lua.table_from(lv))


def scan(levels, at=(12, 1, 3), magma=False):
    w, _env = world(levels)
    w.magma = magma
    n, r = w.scan(*at)
    return n, [(q.kind, q.to, q.x, q.y, q.n) for q in r.list.values()] if r else None


BED = {2: ["", "#~~~~~~~#", "#~~~~~~~#"]}


@test("the gap: a hall beside a lake of two levels: the walkers' scan finds no way in at all; the wet one says where")
def _():
    n, wet = scan({**BED, 3: ["", "#=======......", "#=======......"]})
    assert n == 0, "nobody walks in: no entrance, so no gate and no watch there"
    assert wet == [("water", "a cavern", 8, 1, 4)], wet
    n, wet = scan({2: ["", "#OOOOOOO#"], 3: ["", "#*******......"]})
    assert n == 0 and wet == [("water", "the open", 8, 1, 1)], (n, wet)


@test("a bed the scan can walk by its shape is an entrance already, though the water over it is deep: told once, not twice")
def _():
    n, wet = scan({3: ["", "#~~~~~~~......"]})
    assert n == 1 and wet == [], (n, wet)


@test("fortifications: wholly under water a swimmer passes, at 6/7 not; between two dry rooms none")
def _():
    hall = lambda c: {3: ["", f"#~~~~~~{c}......"]}  # noqa: E731
    assert scan(hall("F")) == (0, [("fortification", "a cavern", 8, 1, 1)])
    assert scan(hall("f")) == (0, [])
    assert scan(hall("#")) == (0, [])


@test("a bank: a hall's open edge over the lake; over a pit of air, over magma, over the fort's own water: none")
def _():
    up = {3: ["", "#eeeeeee......"]}
    assert scan({2: ["", "#~~~~~~~#"], **up}) == (0, [("bank", "a cavern", 8, 1, 1)])
    assert scan({2: ["", "#eeeeeee#"], **up}) == (0, [])
    assert scan({2: ["", "#~~~~~~~#"], **up}, magma=True) == (0, [])
    assert scan({2: ["", "#wwwwwww#"], 3: ["", "#CCCCCCC......"]}) == (0, [])


@test("one row a water, eight at most, and the count of all; a lake too large is cut and says so")
def _():
    rows = [""] + [("#=" if y % 2 else "##") + "......" for y in range(1, 19)]
    w, _env = world({3: rows})
    _n, r = w.scan(4, 1, 3)
    assert r.n == 9 and len(list(r.list.values())) == 8 and r.cut is None, r.n
    w, _env = world({**BED, 3: ["", "#=======......"]})
    w.scan(12, 1, 3)
    w.wet.MOST = 3
    _n, r = w.scan(12, 1, 3)
    assert r.cut is True


# --- deep water is the gate ------------------------------------------------------------------------------------------

def swim_map():
    for n in ast.parse((ROOT / "tests" / "test_116_swim_ways.py").read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MAP":
            return ast.literal_eval(n.value)


@test("the pool in the opening that is called the gate: what swims goes through it into the fort")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lv = {z: "\n".join(["#" * 32] * 16) for z in range(7)}
    lv[2] = "\n".join(r.ljust(32, "#") for r in ["", ",,,,wwww....", ",,,,wwww...."] + [""] * 13)
    w = lua.execute(swim_map(), lua.table_from({"ai-swim": (LUA / "ai-swim.lua").read_text(encoding="utf-8")}), None, lua.table_from(lv))
    r = w.m["ai-swim"].follow(lua.table_from({"x": 4, "y": 1, "z": 2}), lua.execute("return {[1] = true}"))
    assert r.spot is not None and r.spot.x == 8


@test("said as it is: no dwarf 'builds' that gate; a walled one as before")
def _():
    e = {"id": 1, "kind": "surface", "x": 4, "y": 11, "z": 0, "width": 6, "sealed": False, "equipment": []}
    m = Memory()
    m.gates_fortified["4,11,0"] = "water@1200"
    why = WHY._entrance_why({}, m, dict(PLANNER_CONFIG), e)
    assert why == "deep water alone closes it: what walks is kept out, what swims is not", why
    m.gates_fortified["4,11,0"] = "plain"
    assert "waits on the dwarves" in WHY._entrance_why({}, m, dict(PLANNER_CONFIG), e)


@test("the note: the swimmers' ways named; none, or an older bridge: nothing")
def _():
    row = {"x": 8, "y": 1, "z": 3, "kind": "water", "to": "a cavern", "n": 4}
    s = {"entrances": {"wet_ways": {"n": 1, "list": [row]}}}
    assert "only a swimmer comes in: by water from a cavern at elevation 13 (x8 y1)" in WHY.wet_note(s, 10)
    assert "and 2 more" in WHY.wet_note({"entrances": {"wet_ways": {"n": 5, "list": [row] * 5}}})
    for x in ({}, {"entrances": {}}, {"entrances": {"wet_ways": {"n": 0, "list": []}}}):
        assert WHY.wet_note(x) == ""


finish()
