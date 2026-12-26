"""0.114 speed: the cavern survey notes a block's cavern tiles only round a tile of the fort."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish, skip  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

# every level of the cavern's belongs to it by DF's word (as in the game); a small fort of two halls and a stair beside it
WORLD = r"""
SRC, WAYS, JUNCTIONS, SEED = ...
math.randomseed(SEED)
SC_MAP_UNLOADED = 1
READS = 0
local NX, NY, NZ = 9, 9, 12
local names = {'WALL', 'FLOOR', 'STAIR_UPDOWN', 'EMPTY', 'RAMP'}
local attrs = {}
for i in ipairs(names) do attrs[i] = {shape = i} end
local function counted(t) return setmetatable({}, {__index = function(_, k) READS = READS + 1 return t[k] end}) end
local blocks = {}
local cx, cy = 30 + SEED * 7, 40 + SEED * 5
for z = 0, NZ - 1 do for bx = 0, NX - 1 do for by = 0, NY - 1 do
    local wt, tt, de = {}, {}, {}
    local deep = z >= 1 and z <= 9
    for lx = 0, 15 do
        local w, t, d = {}, {}, {}
        for ly = 0, 15 do
            local x, y = bx * 16 + lx, by * 16 + ly
            local far = math.max(math.abs(x - cx), math.abs(y - cy))
            local cave = deep and far > 12 + (x * 7 + y * 3 + z) % 5
            local s, g = 1, 0
            if cave then
                local r = math.random()
                if r < 0.4 then s, g = 2, 7 elseif r < 0.5 then s = 4 elseif r < 0.55 then s, g = 5, 7 end
            elseif x == cx and y == cy then s, g = 3, 3
            elseif far <= 11 and (z == 4 or z == 8) and math.random() < 0.7 then s, g = 2, 3
            elseif math.random() < 0.002 and far < 40 then s, g = 3, math.random() < 0.5 and 3 or 0 end
            w[ly], t[ly] = g, s
            d[ly] = counted({feature_global = cave, feature_local = false, flow_size = 0})
        end
        wt[lx], tt[lx], de[lx] = counted(w), counted(t), counted(d)
    end
    blocks[bx + by * 100 + z * 10000] = counted({walkable = wt, tiletype = tt, designation = de,
        global_feature = deep and 0 or -1, local_feature = -1})
end end end
df = {tiletype = {attrs = attrs}, tiletype_shape = names, global = {world = {map = {x_count_block = NX, y_count_block = NY, z_count = NZ}}}}
dfhack = {maps = {getTileBlock = function(x, y, z)
    if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
    if x < 0 or y < 0 or z < 0 or x >= NX * 16 or y >= NY * 16 or z >= NZ then return nil end
    return blocks[x // 16 + (y // 16) * 100 + z * 10000] end}, onStateChange = {}}
local mods = {}
function reqscript(n) return assert(mods[n], n) end
local function module(src, name)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, name, 't', env))()
    return env
end
mods['ai-util'] = {abs_tick = function() return 5000 end, site_get = function(_, d) return d end}
mods['ai-cavern-way'] = {plan_cells = function() return {} end}
mods['ai-cavern-feet'] = {capped = function() return false end}
mods['ai-cavern-junctions'] = module(JUNCTIONS, 'junctions')
local W = module(WAYS, 'ways')
W.GROUPS_FN = function() return {[3] = true}, 1 end
W.BREAK_FN = function() return {} end
W.SHAFTS_FN = function() return {tiles = {}, list = {}} end
W.CONTACTS_MAX = 100000
local function survey(slice)
    W.SURVEY, READS = nil, 0
    local slices, whole = 0, false
    local t0 = os.clock()
    while not whole do
        whole = W.advance({layer = 1, z_bottom = 1, z_top = 9, started = 0, plan = {}}, slice, false)
        slices = slices + 1
        assert(slices < 5000, W.SURVEY and W.SURVEY.error)
    end
    local out = {}
    for _, c in ipairs(W.SURVEY.done.contacts) do out[#out + 1] = c.x .. ',' .. c.y .. ',' .. c.z .. c.kind end
    return table.concat(out, ' '), READS, #out, (os.clock() - t0) * 1000, slices
end
local a, ra, n, ms, sl = survey(1000)
local cut = survey(0.002)
W.cave_near = function() end
local b, rb = survey(1000)
return a == b and a == cut, n, ra, rb, NX * NY * 12 * 256, ms
"""


@test("the same ways, whole or in slices; the fort's few tiles are looked round, not the whole cavern")
def _():
    if LuaRuntime is None:
        skip("lupa missing")
    ways = Path(os.environ["WAYS_FILE"]).read_text(encoding="utf-8") if os.environ.get("WAYS_FILE") else whole_src("ai-cavern-ways.lua")
    for seed in range(1, 5):
        lua = LuaRuntime(unpack_returned_tuples=True)
        same, n, reads, plain, tiles, ms = lua.globals().load(WORLD)("", ways, whole_src("ai-cavern-junctions.lua"), seed)
        print(f"  seed {seed}: ways {n}, reads {reads} (tile by tile {plain}), {reads / tiles:.2f} a tile, {ms:.0f} ms")
        assert same and n > 0, (seed, same, n)
        assert reads < 2.9 * tiles, (seed, reads / tiles)


finish()
