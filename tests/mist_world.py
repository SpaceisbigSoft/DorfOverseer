"""(0.109 u2) Support for test_109_mist.py: the mist work on a drawn map, its water run by ai-watersim.

`world()`: a river at z 99, the fort's hall at z 95; `forts_world(...)`: the ground of a fort read out by
tools/study_save.py. Not a test file itself.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from lua_modules_util import module_src  # noqa: E402

LUA_DIR = ROOT / "lua"
FAKE = re.search(r'FAKE = r"""(.*?)"""', (ROOT / "tests" / "test_waterworks.py").read_text(encoding="utf-8"), re.S).group(1)
MORE = r"""
local env, simsrc, base = ...
local W = env.W
local sim = setmetatable({}, {__index = _G})
assert(load(simsrc, 'ai-watersim', 't', sim))()
W.sim = sim
env.water_sim = function() return sim end
env.map_size = function() return W.mx or 100, W.my or 100 end
env.dig_guard_why = function() return nil end
env.next_segment_bad = env.next_segment_bad
env.walk_group = function() return 1 end
env.citizen_groups = function() return {[1] = true} end
env.log_line = function(t) W.log = W.log or {}; table.insert(W.log, t) end
env.undesignate = function(c) W.undesignated = #c end
env.cancel_dig_jobs = function() end
env.mist_tiles = function() return W.mist or {} end
env.waterfall_thoughts = function() return W.thoughts or 0 end
env.remove_building = function(id) for k, b in pairs(W.buildings) do if b.id == id then W.buildings[k] = nil end end end
env.gate_moving = function(id) for _, b in pairs(W.buildings) do if b.id == id then return b.moving end end end
env.folk = function() local o = {}; for i, c in ipairs(W.citizens) do o[i] = {id = c.id or i, x = c.x, y = c.y, z = c.z} end return o end
env.occupants = function() return W.occ end
-- a floodgate is slow: a pull sets it going, W.settle() lets it arrive. A dwarf's pull waits for W.dwarves()
W.jobs = {}
local function gate_of_lever(l) for t, v in pairs(W.links) do if v == l then for _, b in pairs(W.buildings) do if b.id == t then return b end end end end end
env.pull = function(id, instant)
    table.insert(W.pulls, {id = id, instant = instant == true})
    if not instant then W.jobs[id] = true return true end
    local b = gate_of_lever(id)
    if not b then return true end
    local toward = b.moving or (b.closed and 'closed' or 'open')
    b.moving = (toward == 'open' or toward == 'opening') and 'closing' or 'opening'
    return true
end
env.cancel_pulls = function(id) W.jobs[id] = nil end
function W.settle() for _, b in pairs(W.buildings) do if b.moving then b.closed, b.moving = b.moving == 'closing', nil end end end
function W.dwarves()
    for id in pairs(W.jobs) do W.jobs[id] = nil; env.pull(id, true); W.settle() end
end
env.designate = function(cells, z, mode)
    for _, c in ipairs(cells) do
        table.insert(W.designated, {x = c.x, y = c.y, z = z, text = c.text, mode = mode})
        if mode == 'build' then
            local kind = ({x = 'Floodgate', Tl = 'Trap', W = 'GrateWall'})[c.text]
            local at = W.key(c.x, c.y, z) .. kind
            assert(not W.buildings[at], 'built twice')
            assert(W.get(c.x, c.y, z).shape == 'FLOOR', 'no floor for ' .. kind)
            W.nextid = (W.nextid or 0) + 1
            W.buildings[at] = {id = W.nextid, built = false, closed = kind == 'Floodgate' or nil}
        else table.insert(W.todo, {x = c.x, y = c.y, z = z, text = c.text}) end
    end
    return true
end
W.todo = {}
-- what a miner can stand beside: digs reach only what the fort's floors lead to
function W.dig_work()
    local shape = {d = 'FLOOR', u = 'STAIR_UP', i = 'STAIR_UPDOWN', j = 'STAIR_DOWN'}
    local walk = {FLOOR = true, STAIR_UP = true, STAIR_UPDOWN = true, STAIR_DOWN = true}
    local moved = true
    while moved and #W.todo > 0 do
        moved = false
        local rest = {}
        for _, c in ipairs(W.todo) do
            local reach = false
            for dx = -1, 1 do for dy = -1, 1 do
                local t = W.get(c.x + dx, c.y + dy, c.z)
                if walk[t.shape] and not (t.outside) then reach = true end
            end end
            local up, down = W.get(c.x, c.y, c.z + 1).shape, W.get(c.x, c.y, c.z - 1).shape
            if (c.text == 'u' or c.text == 'i') and (up == 'STAIR_DOWN' or up == 'STAIR_UPDOWN') then reach = true end
            if (c.text == 'j' or c.text == 'i') and (down == 'STAIR_UP' or down == 'STAIR_UPDOWN') then reach = true end
            local t = W.get(c.x, c.y, c.z)
            if not reach then rest[#rest + 1] = c
            else
                moved = true
                if c.text == 's' then assert(t.shape == 'WALL'); W.set(c.x, c.y, c.z, {smoothed = true})
                elseif c.text == 'F' then assert(t.smoothed); W.set(c.x, c.y, c.z, {shape = 'FORTIFICATION'})
                else
                    assert(c.x > 0 and c.y > 0 and c.x < env.map_size() - 1, 'the edge can not be dug')
                    W.set(c.x, c.y, c.z, {shape = shape[c.text]})
                end
            end
        end
        W.todo = rest
    end
    assert(#W.todo == 0, 'out of reach: ' .. (W.todo[1] and W.key(W.todo[1].x, W.todo[1].y, W.todo[1].z) or ''))
end
env.dig_now = function(x, y, z) W.set(x, y, z, {shape = 'FLOOR', designated = false}) end
-- the game's water: run on what stands on the map now (gates, digs), written back as depths
function W.water(steps, src, blocked)
    local mx, my = env.map_size()
    local bad = {}
    for k, b in pairs(W.buildings) do
        local at = k:match('^(.-)Floodgate$')
        if at and b.closed then bad[at] = true end
    end
    local s = sim.new{seed = 3, sources = {{x = src.x, y = src.y, z = src.z, top = src.z}}, tile = function(x, y, z)
        local k = W.key(x, y, z)
        local t = W.get(x, y, z)
        if bad[k] or t.shape == 'WALL' or (t.material == 'RIVER' and not (x == src.x and y == src.y)) then return 0 end
        local fall = t.shape == 'EMPTY' or t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN'
        return fall and 2 or 1, t.liquid and t.depth or 0, not blocked and (x == 0 or y == 0 or x == mx - 1 or y == my - 1)
    end}
    local names = {}                      -- in one order: Lua's own for text keys differs from run to run
    for k in pairs(W.tiles) do names[#names + 1] = k end
    table.sort(names)
    for _, k in ipairs(names) do
        local t = W.tiles[k]
        if t.liquid and t.material ~= 'RIVER' then
            local x, y, z = k:match('(-?%d+),(-?%d+),(-?%d+)')
            s:kind(sim.key(tonumber(x), tonumber(y), tonumber(z)))
        end
    end
    s:run(steps)
    for k, v in pairs(s.d) do
        local x, y, z = sim.at(k)
        if W.get(x, y, z).material ~= 'RIVER' then
            if v > 0 then W.set(x, y, z, {liquid = true, depth = v})
            elseif W.get(x, y, z).liquid then W.set(x, y, z, {liquid = false, depth = 0}) end
        end
    end
end
return env
"""


def _env(lua, src):
    env = lua.execute(FAKE, src)
    return lua.execute(MORE, env, (LUA_DIR / "ai-watersim.lua").read_text(encoding="utf-8"))


def lua_runtime():
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def world(hall=95, river=99, src=None):
    """A 100x100 map: ground at z 100, a river along x 20 (its water at `river`), a hall 21x7 at z `hall`."""
    lua = lua_runtime()
    env = _env(lua, src or module_src("ai-waterworks.lua"))
    W, T = env.W, lambda **k: lua.table_from(k)
    for y in range(10, 90):
        W.set(20, y, river, T(shape="FLOOR", material="RIVER", liquid=True, depth=7, outside=True))
        for z in range(river + 1, 101):
            W.set(20, y, z, T(shape="EMPTY", material="AIR", outside=True))
    for x in range(50, 71):
        for y in range(47, 54):
            W.set(x, y, hall, T(shape="FLOOR", outside=False))
    W.citizens = lua.table_from([T(x=60, y=50, z=hall, id=1), T(x=61, y=50, z=hall, id=2)])
    W.survey = T(bodies=lua.table_from([T(kind="river", tiles=80, nearest=T(x=20, y=50, z=river))]))
    return lua, env, W


def step(lua, env, **kw):
    for k, v in list(kw.items()):
        if isinstance(v, (list, tuple)):
            kw[k] = lua.table_from(list(v))
    return env.step("mist", lua.table_from(kw))


def forts_world(path, citizens, river):
    """The ground of a real fort as the bridge would read it (ai-builder tile_info's fields), the citizens set down
    on `citizens`, the survey's river tile `river`. Only for looking: nothing is dug there."""
    sys.path.insert(0, str(ROOT / "tools"))
    import study_forts as F
    f = F.Fort.load(path)
    lua = lua_runtime()
    env = _env(lua, module_src("ai-waterworks.lua"))
    W, T = env.W, lambda **k: lua.table_from(k)
    W.mx, W.my = f.X, f.Y

    def read(x, y, z):
        if not f.ok(x, y, z):
            return None
        i = y * f.X + x
        t, st, lq = f.tt[z][i], f.st[z][i], f.lq[z][i]
        return T(shape=f.shape[t], material=f.tmat[t], aquifer=bool(st & F.AQUIFER), liquid=(lq & 7) > 0, depth=lq & 7,
                 magma=bool(lq & 7 and lq & F.MAGMA), feature=bool(st & (F.FEAT_LOCAL | F.FEAT_GLOBAL)),
                 feature_local=bool(st & F.FEAT_LOCAL), feature_global=bool(st & F.FEAT_GLOBAL), outside=bool(st & F.OUTSIDE),
                 smoothed=f.special[t] == "SMOOTH", building=bool(f.at.get(f.n(x, y, z))), hidden=bool(st & F.HIDDEN))
    env.T = read
    W.citizens = lua.table_from([T(x=x, y=y, z=z, id=n) for n, (x, y, z) in enumerate(citizens)])
    W.survey = T(bodies=lua.table_from([T(kind="river", tiles=300, nearest=T(x=river[0], y=river[1], z=river[2]))]))
    return lua, env, W, f
