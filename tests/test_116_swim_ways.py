"""(0.116, swim) Deep water and open air have no walk area: what swims or flies comes in by them all the same. Drawn maps.

    python tests/test_116_swim_ways.py
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import lua_modules_util  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402
from test_115_costs_watches import SEAL  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")       # (another tree's files: the maps held against the older code)
lua_modules_util.LUA_DIR = LUA

# A level a string, a tile a letter:  # rock  . fort floor  , cavern floor  ~ cavern water (deep)  ^ cavern ramp under water
#   w fort floor under deep water  s shallow fort water  o fort's open air  c cavern air  S fort stair  D shut floodgate in water
MAP = r"""
local src, name, levels, extra = ...
local W = {t = 5000, reads = 0, walk = {['.'] = 1, S = 1, [','] = 7, s = 1, [';'] = 8}}
local shapes = {'WALL', 'FLOOR', 'STAIR_UPDOWN', 'EMPTY', 'RAMP', 'RAMP_TOP'}
local num = {}
for i, s in ipairs(shapes) do num[s] = i end
local SH = {['#'] = 'WALL', ['.'] = 'FLOOR', [','] = 'FLOOR', [';'] = 'FLOOR', ['~'] = 'FLOOR', ['^'] = 'RAMP', w = 'FLOOR', s = 'FLOOR', o = 'EMPTY',
            c = 'EMPTY', S = 'STAIR_UPDOWN', D = 'FLOOR', t = 'RAMP_TOP'}
local CAVE, WET = {[','] = true, ['~'] = true, ['^'] = true, c = true, [';'] = true, t = true}, {['~'] = true, ['^'] = true, w = true, s = true, D = true}
W.rows = {}
for z, text in pairs(levels) do
    W.rows[z] = {}
    local y = 0
    for line in text:gmatch('[^\n]+') do W.rows[z][y] = line; y = y + 1 end
end
function W.at(x, y, z)
    local r = W.rows[z] and W.rows[z][y]
    local c = r and x >= 0 and r:sub(x + 1, x + 1) or '#'
    return c == '' and '#' or c
end
function W.put(x, y, z, c) local r = W.rows[z][y]; W.rows[z][y] = r:sub(1, x) .. c .. r:sub(x + 2) end
local function group(x, y, z) return W.walk[W.at(x, y, z)] or 0 end
local e = setmetatable({SC_MAP_UNLOADED = 1, xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end}, {__index = _G})
W.e = e
local attrs = {}
for i in ipairs(shapes) do attrs[i] = {shape = i} end
e.df = {tiletype = {attrs = attrs}, tiletype_shape = shapes, tile_building_occ = {[0] = 'None', 'Dynamic'},
        global = {cur_year = 0, cur_year_tick = 0, world = {map = {x_count_block = 2, y_count_block = 1}, units = {active = {}}, buildings = {other = {}}}}}
local function block(z)
    local function col(f) return setmetatable({}, {__index = function(_, x) return setmetatable({}, {__index = function(_, y) return f(x, y) end}) end}) end
    return function(bx) return {global_feature = 0, local_feature = -1,
        walkable = col(function(x, y) return group(bx * 16 + x, y, z) end),
        tiletype = col(function(x, y) return num[SH[W.at(bx * 16 + x, y, z)]] end),
        designation = col(function(x, y) local c = W.at(bx * 16 + x, y, z)
            return {feature_global = CAVE[c] == true, feature_local = false, flow_size = WET[c] and 7 or 0, liquid_type = W.magma == true} end)} end
end
e.dfhack = {onStateChange = {}, maps = {
    getTileBlock = function(x, y, z) if x < 0 or y < 0 or x > 31 or y > 15 or not W.rows[z] then return nil end return block(z)(x // 16) end,
    isValidTilePos = function(x, y, z) return x >= 0 and y >= 0 and x <= 31 and y <= 15 and W.rows[z] ~= nil end,
    getTileType = function(x, y, z) W.reads = W.reads + 1 return num[SH[W.at(x, y, z)]] end,
    getTileFlags = function(x, y, z) local c = W.at(x, y, z) return {flow_size = WET[c] and 7 or 0, liquid_type = W.magma == true}, {building = c == 'D' and 1 or 0} end,
    getWalkableGroup = function(p) return group(p.x, p.y, p.z) end},
    buildings = {findAtTile = function(p) if W.at(p.x, p.y, p.z) == 'D' then return {gate_flags = {closed = W.open ~= true}} end end}}
local mods = {['ai-util'] = {abs_tick = function() return W.t end, site_get = function(_, d) return d end},
              ['ai-cavern-way'] = {plan_cells = function() return {} end}, ['ai-cavern-feet'] = {capped = function() return false end}}
function e.reqscript(n) return assert(mods[n], 'no module ' .. n) end
for n, s in pairs(src) do
    local m = setmetatable({}, {__index = e})
    assert(load(s, n, 't', m))()
    mods[n] = m
end
W.m = mods
if name == 'ways' then
    local C = mods['ai-cavern-ways']
    C.GROUPS_FN = function() return {[1] = true}, 1 end
    C.BREAK_FN = function() return {} end
    C.RAISED_FN = function(x, y, z) return W.raised == x .. ',' .. y .. ',' .. z end
    C.SHAFTS_FN = function() return {tiles = {}, list = {}} end
    W.ask = function()
        C.SURVEY = nil
        local d = {layer = 'Cavern1', z_bottom = 1, z_top = 3, started = 0, plan = {}}
        local whole = C.advance(d, 1000, true)
        local v = C.verdict(d)
        return whole and v.complete, v.closed, v.open[1] and v.open[1].kind, v.open[1] and v.open[1].x
    end
end
return W
"""


def world(levels, *names, kind=None):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = lua.table_from({n: whole_src(f"{n}.lua") for n in names})
    rock = "\n".join(["#" * 32] * 16)
    lv = {z: rock for z in range(0, 7)}
    for z, rows in levels.items():
        lv[z] = "\n".join((rows[y] if y < len(rows) else "").ljust(32, "#") for y in range(16))
    w = lua.execute(MAP, src, kind, lua.table_from(lv))
    w.lua = lua
    return w


def ways(levels):
    return world(levels, "ai-cavern-junctions", "ai-cavern-ways", kind="ways")


def seal_src():
    return re.search(r"^function seal_watch_danger\(.*?^end$", (LUA / "ai-threats-seal.lua").read_text(encoding="utf-8"), re.M | re.S).group(0)


# --- the last tile into a cavern --------------------------------------------------------------------------------------

@test("ways: a flooded tunnel from the lake to the fort is a way in; walled, or behind a raised bridge, it is none; dry rock as before")
def _():
    need_lua()
    lake = ["", "#~~~~wwwww....", "#~~~~#########", "#,,,,#########"]
    w = ways({2: lake})
    whole, closed, kind, x = w.ask()
    assert whole is True and closed is False and kind == "flooded tile" and x == 5, (whole, closed, kind, x)
    w.put(8, 1, 2, "#")                                    # a wall in it: what is behind it is a pocket
    assert w.ask()[:2] == (True, True)
    w = ways({2: lake})
    w.raised = "8,1,2"
    assert w.ask()[:2] == (True, True)
    w = ways({2: ["", "#~~~~###......", "#,,,,###......"]})
    assert w.ask()[:2] == (True, True)


@test("ways: an open drop from the fort's hall into the cavern's air is a flier's way; a shaft that ends in rock is none")
def _():
    need_lua()
    low, mid, top = ["", "#,,,,,", "#,,,,,"], ["", "#ccccc", "#ccccc"], ["", "##o###", "######"]
    w = ways({2: low, 3: mid, 4: top, 5: ["", "#.o...", "#....."]})
    whole, closed, kind, x = w.ask()
    assert whole is True and closed is False and kind == "open drop" and x == 2, (whole, closed, kind, x)
    w = ways({2: low, 3: mid, 4: top, 5: ["", "######", "#....."]})
    assert w.ask()[:2] == (True, True)


# --- a great beast in the lake ------------------------------------------------------------------------------------------

SHORE = {1: ["", "#^~~~~~~~~#"], 2: ["", "#t~~~~~~~~..S", "#,,,,,,,,####"]}


def beast(w, x, y, z, **flags):
    names = "{" + ", ".join(f"{k} = {str(v).lower()}" for k, v in {"CAN_SWIM_INNATE": True, **flags}.items()) + "}"
    return w.lua.execute(f"return {{id = 9, race = 0, caste = 0, pos = {{x = {x}, y = {y}, z = {z}}}, enemy = {{caste_flags = {names}}}}}")


@test("swim: the lake's shore on the dwarves' walk: it can come ashore; another shore, a shut gate, no swimmer, a fish: not")
def _():
    need_lua()
    fort = "return {[1] = true}"
    w = world(SHORE, "ai-swim")
    s = w.m["ai-swim"]
    g = w.lua.execute(fort)
    assert s.lands(beast(w, 3, 1, 2), g) is True
    assert s.lands(beast(w, 3, 1, 2, CAN_SWIM_INNATE=False, CAN_BREATHE_WATER=True), g) is True
    for no in (beast(w, 3, 1, 2, CAN_SWIM_INNATE=False, CAN_SWIM=True), beast(w, 3, 1, 2, CANNOT_BREATHE_AIR=True),
               beast(w, 3, 1, 2, IMMOBILE_LAND=True), beast(w, 3, 2, 2)):
        assert s.lands(no, g) is None
    w.e.df["global"].cur_year_tick = 100                   # the shore found is asked anew: its walk is the fort's no more
    w.walk["."] = w.walk["S"] = 4
    assert s.lands(beast(w, 3, 1, 2), g) is False
    for c, open_, want in (("D", False, False), ("D", True, True), ("#", False, False)):
        w = world(SHORE, "ai-swim")
        w.open = open_
        w.put(8, 1, 2, c)
        assert w.m["ai-swim"].lands(beast(w, 3, 1, 2), w.lua.execute(fort)) is want, (c, open_)
    w = world(SHORE, "ai-swim")
    w.m["ai-swim"].MOST = 3
    assert w.m["ai-swim"].lands(beast(w, 3, 1, 2), w.lua.execute(fort)) is None
    w = world(SHORE, "ai-swim")
    w.magma = True
    assert w.m["ai-swim"].lands(beast(w, 3, 1, 2), w.lua.execute(fort)) is None


@test("swim: a bank one level up is left by a ramp under water, not over a sheer edge; small wildlife is not followed at all")
def _():
    need_lua()
    bank = {1: ["", "#~~~^#"], 2: ["", "#ccct...", "#..######"]}
    w = world(bank, "ai-swim")
    s, g = w.m["ai-swim"], w.lua.execute("return {[1] = true}")
    assert s.lands(beast(w, 2, 1, 1), g) is True
    w.put(4, 1, 1, "~")
    w.e.df["global"].cur_year_tick = 400
    assert s.lands(beast(w, 2, 1, 1), g) is False
    w = world(SHORE, "ai-swim")
    s, u, g = w.m["ai-swim"], beast(w, 3, 1, 2), w.lua.execute("return {[1] = true}")
    w.e.dfhack.units = w.lua.execute("return {isAnimal = function() return true end, isGreatDanger = function() return false end}")
    n = w.reads
    assert s.reaches(u, 0, g, False) is False and w.reads == n
    assert s.reaches(u, 0, g, True) is True
    dry = beast(w, 1, 2, 2)                                # (0.116, fourth round: on dry land across it; the shallows are followed)
    assert s.reaches(dry, 7, g, True) is False


@test("the seal's own watch: a great beast in the lake by the fort's stair calls for the seal; across a wall it does not")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = SEAL + seal_src()
    for shore, want in ((True, "9 false true nil n9"), (False, "none")):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(src)
        lua.execute("""local shore = ...
            dfhack.maps.getWalkableGroup = function(p) return p.z == 5 and 1 or 0 end      -- (the dwarf of SEAL's stands on z 5)
            function reqscript(n) if n ~= 'ai-swim' then error('no ' .. n) end return {lands = function(u, g) assert(g[1]) return shore end} end
            df.global.world.units.active = {{id = 9, active = true, dead = false, citizen = false, great = true, flags1 = {},
                pos = {x = 3, y = 5, z = 2}, enemy = {caste_flags = {}}}}""", shore)
        assert lua.globals().look(lua.table(), 1, 10) == want, (shore, lua.globals().look(lua.table(), 1, 10))


@test("the report's rows: on their walk, on another, in the lake by their shore, in a lake of its own; ai-swim missing: as before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    text = (LUA / "ai-bridge-report-fort.lua").read_text(encoding="utf-8")
    part = text[text.index("REPORT_PART_LOCALS.on_foot_or_afloat = "):]
    lua = LuaRuntime(unpack_returned_tuples=True)
    ask = lua.execute("""local part = ...
        REPORT_PART_LOCALS, SHORE = {}, true
        function reqscript(n) if SHORE == nil then error('missing') end return {reaches = function() return SHORE end} end
        load(part)()
        return REPORT_PART_LOCALS.on_foot_or_afloat""", part)
    g = lua.execute("return {[1] = true}")
    assert ask(None, 1, g) is True and ask(None, 7, g) is True and ask(None, 0, g) is True
    lua.globals().SHORE = False
    assert ask(None, 0, g) is False and ask(None, 7, g) is False and ask(None, 1, g) is True
    lua.globals().SHORE = None
    assert ask(None, 0, g) is False
    world_src = (LUA / "ai-bridge-report-world.lua").read_text(encoding="utf-8")
    assert world_src.count("on_foot_or_afloat(u, ") == 3, "the seen, the unseen and the threats' rows"


# --- the bench's walking swimmer ------------------------------------------------------------------------------------------

def follow(w, x, y, z, home=1):
    r = w.m["ai-scenario-reach"].swim_reach(9, w.lua.table_from({"x": x, "y": y, "z": z}), home)
    return r if isinstance(r, tuple) else (r, None)


@test("bench: it stands on the far shore: over its ground, through the lake, out on the fort's; a wall in the lake: false; by a second lake too")
def _():
    need_lua()
    far = {1: ["", "#,,,;;;~~~~~...", "#,,,########"]}       # (another walk area between)
    w = world({1: ["", "#,,,~~~~~~...", "#,,,########"]}, "ai-scenario-reach")
    assert follow(w, 1, 1, 1)[0] is True
    w = world({1: ["", "#,,,~~~#~~...", "#,,,########"]}, "ai-scenario-reach")
    assert follow(w, 1, 1, 1)[0] is False
    w = world({1: ["", "#,,,~~~,,,~~~...", "#,,,########"]}, "ai-scenario-reach")
    assert follow(w, 1, 1, 1)[0] is True
    assert follow(world(far, "ai-scenario-reach"), 1, 1, 1)[0] is True
    # down into the water by a ramp, up the other bank by one; a dry drop is no way for its feet
    w = world({1: ["", "####^~~~^####"], 2: ["", "#,,,tccct..."]}, "ai-scenario-reach")
    assert follow(w, 1, 1, 2)[0] is True
    w = world({1: ["", "####~~~~~####"], 2: ["", "#,,,ccccc..."]}, "ai-scenario-reach")
    assert follow(w, 1, 1, 2)[0] is False


@test("bench: followed in slices, then kept; what is too much is not known, and says so")
def _():
    need_lua()
    levels = {1: ["", "#" + "," * 20 + "~~~...", "#" + "," * 20 + "#"]}
    w = world(levels, "ai-scenario-reach")
    m = w.m["ai-scenario-reach"]
    m.SLICE, m.SLICE_TILES = 0, 5
    got = [follow(w, 1, 1, 1) for _i in range(12)]
    assert got[0][0] is None and "still being followed" in got[0][1] and got[-1][0] is True, got
    n = w.reads
    assert follow(w, 5, 1, 1)[0] is True and w.reads - n < 60, "kept while it stays on its ground"
    w = world(levels, "ai-scenario-reach")
    w.m["ai-scenario-reach"].MOST_SWIM = 8
    r = follow(w, 1, 1, 1)
    assert r[0] is None and "to its end" in r[1], r


@test("bench: the watch's row: a way by water found turns out of reach into reach; not found or not known stays false, and is told")
def _():
    need_lua()
    from test_106_scenario import lua_world
    ask, w, env, _b = lua_world()
    b = ask("beast_cavern")["units"][0]
    env.dfhack.maps.getWalkableGroup = lambda p, x=w.units[b].pos.x: 7 if p.x == x else 2 if p.x >= 50 else 1
    real = env.reqscript
    make = env["load"]("""local a, b, swims = ... return {swims = function() return swims end, swim_reach = function() return a, b end}""", "t", "t", env)
    for a, why, swims, reach, by in ((True, None, True, True, True), (False, None, True, False, False),
                                    (None, "still", True, False, "still"), (True, None, False, False, None)):
        env.reqscript = lambda n, m=make(a, why, swims): m if n in ("ai-swim", "ai-scenario-reach") else real(n)
        row = ask("watch", units=[b])["staged"][0]
        assert row["reach"] is reach and row.get("by_water") == by, (a, why, swims, row)


finish()
