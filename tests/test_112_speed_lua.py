"""0.112 speed, the game's side: the cavern survey finds the same ways with a fraction of the reads."""
from __future__ import annotations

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

WORLD = r"""
SRC, WAYS, JUNCTIONS, SEED = ...
math.randomseed(SEED)
SC_MAP_UNLOADED = 1
READS = 0
local NX, NY, NZ = 4, 4, 7
local SHAPES = {'WALL', 'FLOOR', 'EMPTY', 'RAMP', 'RAMP_TOP', 'STAIR_UP', 'STAIR_DOWN', 'STAIR_UPDOWN', 'FORTIFICATION'}
blocks = {}
-- the cavern: levels 1-3 in the west half (and a hole or two); the fort: halls anywhere, walls between most of the time
for z = 0, NZ - 1 do for bx = 0, NX - 1 do for by = 0, NY - 1 do
    local b = {walkable = {}, tiletype = {}, designation = {}, global_feature = -1, local_feature = -1}
    local wild = math.random() < 0.3
    for lx = 0, 15 do
        b.walkable[lx], b.tiletype[lx], b.designation[lx] = {}, {}, {}
        for ly = 0, 15 do
            local x, y = bx * 16 + lx, by * 16 + ly
            local cave = z >= 1 and z <= 3 and (x + math.floor(3 * math.sin(y / 5))) < 26 and not (x == 20 and y % 9 < 2)
            local r, s, g = math.random(), 1, 0
            if cave then s, g = (r < 0.8 and 2 or r < 0.9 and 3 or r < 0.95 and 4 or 1), 7
            elseif wild and r < 0.5 or (x > 40 and r < 0.9) then s, g = 2, 3
            elseif r < 0.01 then s, g = math.random(2, 9), math.random() < 0.5 and 3 or 0 end
            if s == 1 or s == 3 then g = 0 end
            b.tiletype[lx][ly], b.walkable[lx][ly] = s, g
            b.designation[lx][ly] = {feature_global = cave, feature_local = false, flow_size = 0}
            if cave then b.global_feature = 2 end
        end
    end
    blocks[bx + by * 100 + z * 10000] = b
end end end
local attrs, names, tts = {}, {}, {}
for i, n in ipairs(SHAPES) do attrs[i] = {shape = i}; names[i] = n end
df = {tiletype = {attrs = attrs}, tiletype_shape = names, global = {world = {map = {x_count_block = NX, y_count_block = NY, z_count = NZ}}}}
dfhack = {maps = {getTileBlock = function(x, y, z)
    if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
    if x < 0 or y < 0 or z < 0 or x >= NX * 16 or y >= NY * 16 or z >= NZ then return nil end
    READS = READS + 1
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
local function survey()
    W.SURVEY = nil
    local steps = 0
    debug.sethook(function() steps = steps + 1 end, '', 1000)
    local whole = W.advance({layer = 1, z_bottom = 1, z_top = 3, started = 0, plan = {}}, 1000, true)
    debug.sethook()
    assert(whole, W.SURVEY and W.SURVEY.error)
    local out = {}
    for _, c in ipairs(W.SURVEY.done.contacts) do out[#out + 1] = c.x .. ',' .. c.y .. ',' .. c.z .. c.kind end
    return table.concat(out, ' '), steps, #out, tostring(W.SURVEY.done.unread)
end
local a, sa, n, ua = survey()
W.cave_near = function() end
local b, sb, _, ub = survey()
return a == b and ua == ub, n, sa, sb
"""


@test("the ways into the cavern are the same, tile for tile, on made-up maps; under half the work")
def _():
    if LuaRuntime is None:
        skip("lupa missing")
    src = [whole_src(f) for f in ("ai-cavern-ways.lua", "ai-cavern-junctions.lua")]
    work = []
    for seed in range(1, 7):
        lua = LuaRuntime(unpack_returned_tuples=True)
        same, n, new, old = lua.globals().load(WORLD)("", *src, seed)
        assert same and n > 0, (seed, same, n)
        work.append((new, old))
    assert sum(a for a, _ in work) * 2 < sum(b for _, b in work), work


finish()
