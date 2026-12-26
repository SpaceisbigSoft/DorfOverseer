"""(0.114, contracts) lua/ai-dig-stale.lua's own readings of the map, against fakes that refuse a field DFHack 53.17 has not.

DF keeps a tree's felling mark in the field of the digging marks (DFHack Designations::markPlant: dig = Default on its
trunk), and quite some trees stand marked for days: each read as digging nobody touches, held the tunnels and veins back,
and its felling job was made anew as a dig.

    python tests/test_114_mend_rev-contracts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test  # noqa: E402
from defence_world import back  # noqa: E402
from strict_fakes import install  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
test = make_test(before=lambda: LuaRuntime is not None)

# (the types the fixture has not, closed here by hand: df.block.xml, df.job.xml, df.tiletype, 53.17-r1)
FAKE = r"""
local src, H = ...
local strict = H.strict
local function closed(name, keys, t)
    local ok = {}
    for k in keys:gmatch('%S+') do ok[k] = true end
    local mt = {__index = function(_, k) if type(k) == 'string' and not ok[k] then error('no field ' .. name .. '.' .. k, 2) end end,
                __newindex = function(t2, k, v) if type(k) == 'string' and not ok[k] then error('no field ' .. name .. '.' .. k, 2) end rawset(t2, k, v) end}
    for k in pairs(t) do assert(type(k) ~= 'string' or ok[k], name .. '.' .. tostring(k)) end
    return setmetatable(t, mt)
end
-- a df vector: from 0, # its length, a pointer made by insert('#', {new = type})
local function vector(items)
    local v, n = {}, #items
    for i, x in ipairs(items) do v[i - 1] = x end
    return setmetatable(v, {__len = function() return n end,
        __index = function(_, k) if k == 'insert' then return function(self, at, x) assert(at == '#'); rawset(self, n, x.new.make()); n = n + 1 end end
                                 error('vector index ' .. tostring(k), 2) end,
        __pairs = function(t) return function(_, i) i = i + 1; if i < n then return i, rawget(t, i) end end, t, -1 end})
end
local enum = function(name, t) local r = {} for k, v in pairs(t) do r[k] = v; r[v] = k end return closed(name, table.concat((function() local l = {} for k in pairs(t) do l[#l + 1] = k end return l end)(), ' '), r) end
local EV = {make = function() local p = {} for x = 0, 15 do p[x] = {} for y = 0, 15 do p[x][y] = 0 end end
    return closed('block_square_event_designation_priorityst', 'priority', {priority = p}) end}
function EV:is_instance(e) return rawget(e, 'priority') ~= nil end
df = closed('df', 'global tiletype tiletype_shape tiletype_material tile_dig_designation job_type block_square_event_designation_priorityst', {
    tiletype_shape = enum('tiletype_shape', {WALL = 1, SHRUB = 2}), tiletype_material = enum('tiletype_material', {STONE = 1, TREE = 2, PLANT = 3}),
    tile_dig_designation = enum('tile_dig_designation', {No = 0, Default = 1, Channel = 3}), job_type = enum('job_type', {Dig = 3, FellTree = 9}),
    block_square_event_designation_priorityst = EV,
    tiletype = {attrs = {[10] = {shape = 1, material = 1}, [11] = {shape = 1, material = 2}, [12] = {shape = 2, material = 3}}}})
local block = closed('map_block', 'flags block_events map_pos tiletype designation occupancy global_feature local_feature', {
    flags = closed('block_flags', 'designated update_liquid', {designated = true}), block_events = vector({}), map_pos = strict('coord', {x = 16, y = 32, z = 5}),
    tiletype = {}, designation = {}, occupancy = {}})
for x = 0, 15 do
    block.tiletype[x], block.designation[x], block.occupancy[x] = {}, {}, {}
    for y = 0, 15 do
        block.tiletype[x][y], block.designation[x][y], block.occupancy[x][y] = 10, strict('tile_designation', {dig = 0}), strict('tile_occupancy', {})
    end
end
BLOCK, ASKED, LIST = block, {}, {}
function mark(x, y, tt, marker) block.tiletype[x][y] = tt; block.designation[x][y].dig = 1; block.occupancy[x][y].dig_marked = marker == true end
dfhack = closed('dfhack', 'maps', {maps = {getTileBlock = function(x, y, z) return x // 16 == 1 and y // 16 == 2 and z == 5 and block or nil end}})
BUILDER = {job_tiles = function(fresh) ASKED[#ASKED + 1] = fresh == true; return LIST end, job_unheld = function() return true end}
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n)
    if n == 'ai-util' then return {} end
    if n == 'ai-builder' then return BUILDER end
    if n == 'ai-labor' then return {each_designated = function(fn) fn(block) end} end
    error(n)
end
ipairs = (function(old) return function(t)          -- DFHack's own ipairs walks a vector from 0
    local mt = getmetatable(t)
    if mt and mt.__pairs then return mt.__pairs(t) end
    return old(t)
end end)(ipairs)
assert(load(src, 'stale', 't', env))()
E = env
function marks()
    local out = {}
    E.GAME.marks(function(x, y, z, kind, marker, n) out[#out + 1] = ('%d,%d,%d %s %s %d'):format(x, y, z, kind, tostring(marker), n) end)
    table.sort(out)
    return out
end
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    lua.execute(FAKE, (ROOT / "lua" / "ai-dig-stale.lua").read_text(encoding="utf-8"), H)
    return lua


@test("a tree marked for felling and a shrub to gather are no digging; rock, its marker mode and its level read from DF's own fields")
def _():
    lua = world()
    lua.execute("mark(1, 1, 10) mark(2, 1, 10, true) mark(3, 3, 11) mark(4, 4, 12)")
    assert back(lua.eval("marks()")) == ["17,33,5 Default false 4", "18,33,5 Default true 4"], back(lua.eval("marks()"))
    lua.execute("BLOCK.flags.designated = false E.GAME.set_level(17, 33, 5, 3) E.GAME.set_level(18, 33, 5, 6)")
    assert back(lua.eval("marks()")) == ["17,33,5 Default false 3", "18,33,5 Default true 6"]
    assert lua.eval("#BLOCK.block_events") == 1 and lua.eval("BLOCK.flags.designated") is True


@test("the dig jobs are read afresh each time: one taken off the list at the same tick is freed memory; a felling job is no dig")
def _():
    lua = world()
    lua.execute("LIST = {['17,33,5'] = {job_type = 3}, ['19,35,5'] = {job_type = 9}}")
    assert set(dict(lua.eval("E.GAME.jobs()"))) == {"17,33,5"}
    assert back(lua.eval("ASKED")) == [True]


if __name__ == "__main__":
    sys.exit(finish())
