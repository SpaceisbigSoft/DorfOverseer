"""(0.110) A drawn fort for the defence's own works (lua/ai-defence-*): not a test file itself.

The real ai-gates (its moves, its walk from the citizens, its ways in), ai-killzone's walk_in, ai-defence-audit,
-plans, -works and -breach over one map in memory. Faked: what quickfort takes, what the dwarves make of it
(W.work), DF's walk areas (W.groups: a raised bridge and a shut gate part them), the lever.

The map: a hill. West of x 20 open ground at z 100; the way in at x 20-30, y 50 (1 wide), a dead-end room off it
at x 22, y 51-56; the hall x 31-45, y 43-57; a stair at 40,50 down to z 90 and a hall there x 35-45, y 45-55.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

SIM = r"""
local S = ...
local W = {tiles = {}, bld = {}, orders = {}, folk = {}, dangers = {}, site = {}, tick = 1000000, nb = 500, mech = 9, timers = {},
           gate = 'open', gates = {}, refuse = {}, links = {}, said = {}, pulls = 0, stock = {}, maps = 0, stuck = false, bars = 0, soldiers = {}}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
local function rock() return {walk = false, shape = 'WALL', material = 'STONE'} end
function W.set(x1, x2, y1, y2, z, shape, more)
    for x = x1, x2 do for y = y1, y2 do
        local t = {walk = shape ~= 'WALL' and shape ~= 'EMPTY' and shape ~= 'FORTIFICATION', shape = shape, material = 'STONE'}
        for a, b in pairs(more or {}) do t[a] = b end
        W.tiles[k(x, y, z)] = t
    end end
end
function W.raw(x, y, z)
    if x < 0 or x > 80 or y < 20 or y > 80 or z < 86 or z > 103 then return nil end
    local t = W.tiles[k(x, y, z)]
    if t then return t end
    if x < 20 and z >= 100 then
        t = z == 100 and {walk = true, shape = 'FLOOR', material = 'GRASS_DARK', outside = true} or {walk = false, shape = 'EMPTY', material = 'AIR', outside = true}
    else t = rock() end
    W.tiles[k(x, y, z)] = t
    return t
end
W.set(20, 30, 50, 50, 100, 'FLOOR')
W.set(22, 22, 51, 56, 100, 'FLOOR')
W.set(31, 45, 43, 57, 100, 'FLOOR')
for z = 90, 100 do W.set(40, 40, 50, 50, z, 'STAIR_UPDOWN') end
W.set(35, 45, 45, 55, 90, 'FLOOR')
W.set(40, 40, 50, 50, 90, 'STAIR_UPDOWN')
local function at(x, y, z)
    for _, b in pairs(W.bld) do
        if not b.gone and b.z == z and x >= b.x and x <= b.x + b.w - 1 and y >= b.y and y <= b.y + b.h - 1 then return b end
    end
end
W.at = at
local function tile(x, y, z)
    local t = W.raw(x, y, z)
    if not t then return nil end
    local o = {}
    for a, b in pairs(t) do o[a] = b end
    local b = at(x, y, z)
    o.occupied = b ~= nil and b.kind ~= 'Stockpile' and b.kind ~= 'Zone'
    o.building = o.occupied or nil
    return o
end
W.tile = tile

-- DF's walk areas
local NEXT = {}
for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then table.insert(NEXT, {dx, dy}) end end end
function W.groups()
    if W.gmemo then return W.gmemo end
    local g, n = {}, 0
    local function open(x, y, z)
        local t = W.raw(x, y, z)
        if not t or not t.walk then return false end
        local b = at(x, y, z)
        if b and b.kind == 'Bridge' and b.built and b.up then return false end
        return not (z == 100 and x == 20 and (W.gates[y] or (y == 50 and W.gate)) == 'shut')
    end
    for key, _ in pairs(W.tiles) do
        local x, y, z = key:match('(%-?%d+),(%-?%d+),(%-?%d+)')
        x, y, z = tonumber(x), tonumber(y), tonumber(z)
        if not g[key] and open(x, y, z) then
            n = n + 1
            local q, h = {{x, y, z}}, 1
            g[key] = n
            while h <= #q do
                local c = q[h]; h = h + 1
                local function go(a, b, c2)
                    if open(a, b, c2) and not g[k(a, b, c2)] then g[k(a, b, c2)] = n; q[#q + 1] = {a, b, c2} end
                end
                for _, d in ipairs(NEXT) do go(c[1] + d[1], c[2] + d[2], c[3]) end
                if W.raw(c[1], c[2], c[3]).shape == 'STAIR_UPDOWN' then
                    for _, dz in ipairs({-1, 1}) do
                        local t = W.raw(c[1], c[2], c[3] + dz)
                        if t and t.shape == 'STAIR_UPDOWN' then go(c[1], c[2], c[3] + dz) end
                    end
                end
            end
        end
    end
    W.gmemo = g
    return g
end
function W.changed() W.gmemo = nil end
function W.group(x, y, z) return W.groups()[k(x, y, z)] or 0 end

local function P(x, y, z) return {x = x, y = y, z = z} end
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
local U = {site_get = function(key, d) local v = W.site[key]; if v == nil then return d end return copy(v) end,    -- (the save hands out copies)
           site_put = function(key, v) W.site[key] = copy(v) end, abs_tick = function() return W.tick end,
           citizens = function() return W.folk end, dig_forbidden = function() end, item_free = function() return true end}
local dfh = {persistent = {}, units = {}, maps = {getWalkableGroup = function(p) return W.group(p.x, p.y, p.z) end},
             gui = {showAnnouncement = function(t) table.insert(W.said, t) end},
             buildings = {deconstruct = function(b) b.gone = true; W.downs = (W.downs or 0) + 1; W.changed(); return true end,
                          findAtTile = function(p) return at(p.x, p.y, p.z) end, findCivzonesAt = function() return {} end},
             timeout = function(n, u, f) table.insert(W.timers, {at = W.tick + n, f = f}); return #W.timers end,
             timeout_active = function(i) local t = W.timers[i]; if t and t.f then return 1 end end}
local dff = {global = {world = {buildings = {other = {STOCKPILE = {}, BED = {}, TRAP = {}}}, units = {active = {}}, items = {other = {BAR = {}}}}, plotinfo = {}},
             building = {find = function(id) return W.bld[id] end}, unit = {find = function(id) return {id = id} end}}
local mods = {}
local function env(name)
    return setmetatable({dfhack = dfh, df = dff, xyz2pos = P, COLOR_LIGHTRED = 12, CR_OK = 0,
        reqscript = function(n)
            if n == 'ai-util' then return U end
            return mods[n] or error('no ' .. n)
        end}, {__index = _G})
end
local function load_(name, src)
    local e = env(name)
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
local G = load_('ai-gates', S.gates)
G.tile, G.map_size, G.gate_buildings = tile, function() return 81, 81, 104 end, function() return {} end
G.building_at = function() end
G.lever_links = function() return W.links end
G.inside_fort = function(p) return G.GATES.inside ~= nil and G.GATES.inside[G.key(p.x, p.y, p.z)] == true end
G.fort_starts = function(s) return s end
function W.scan()
    W.maps = W.maps + 1
    local starts = {}
    for _, u in ipairs(W.folk) do table.insert(starts, P(u.pos.x, u.pos.y, u.pos.z)) end
    local es, inside = G.find_entrances(starts, {}, W.tick, {})
    local closed = {}
    for _, e in ipairs(es) do if W.gate == 'shut' and e.x <= 24 and e.y == 50 then closed[e.id] = true end end
    G.GATES = {scanned = true, entrances = es, inside = inside, closed = closed}
    return es
end
load_('ai-killzone', S.killzone)
load_('ai-defence-audit', S.audit)
load_('ai-defence-plans', S.plans)
local SW = load_('ai-siege-way', S.way)
local WK = load_('ai-defence-works', S.works)
local BR = load_('ai-defence-breach', S.breach)
mods['ai-shelter-plan'] = {current_pick = function() return W.pick end,
                           pick = function(l, o) if o.clear then W.pick = nil end return {ok = true} end}
mods['ai-siege'] = {tile = tile, survey = function() return {}, {posts = W.post and {W.post} or {}} end}     -- (the survey is test_siege's)
local FE = load_('ai-feat-defence', S.feat).FEATURE
WK.GAME.read = tile
WK.GAME.forbid = function(x, y, z) return W.forbid and W.forbid(x, y, z) or nil end
WK.GAME.job = function() return false end
WK.GAME.dig = function(cells)
    if W.refuse.dig then return false end
    for _, c in ipairs(cells) do
        W.raw(c.x, c.y, c.z).designated = true
        table.insert(W.orders, {text = c.k, x = c.x, y = c.y, z = c.z})
    end
    return true
end
local function put(p)
    if W.refuse[p.n] then return false end
    W.nb = W.nb + 1
    W.bld[W.nb] = {id = W.nb, n = p.n, kind = p.kind, x = p.x, y = p.y, z = p.z, w = p.w or 1, h = p.h or 1,
                   built = p.mode ~= 'build', up = false, gate_flags = {raised = false, raising = false, lowering = false}}
    table.insert(W.orders, {b = W.nb})
    W.changed()
    return true
end
WK.GAME.build = function(p, dry) return dry or put(p) end
WK.GAME.look = function(p)
    if p.kind == 'Construction' then return W.raw(p.x, p.y, p.z).shape == 'WALL' and {built = true} or nil end
    for _, b in pairs(W.bld) do if not b.gone and b.kind == p.kind and b.x == p.x and b.y == p.y and b.z == p.z then return {id = b.id, b = b, built = b.built} end end
end
WK.GAME.placed = function() end
WK.GAME.pile_right = function() return true end
WK.GAME.unlink = function() return 0 end
WK.GAME.stock = function(b, kind) return W.stock[kind] or 0 end
WK.GAME.lever_spot = function() for y = 54, 48, -1 do if not at(44, y, 90) then return P(44, y, 90) end end end
WK.GAME.linking = function() return W.linking ~= nil end
WK.GAME.link = function(l, b) W.linking = {l, b}; W.mech = W.mech - 2; return {ok = true} end
WK.GAME.mechanisms = function() return W.mech end
WK.GAME.hold = function(r, close, but)
    if W.hold == true then return true end
    for i, u in ipairs(W.strict and W.folk or {}) do if not (but and but[i]) and u.pos.z == r.b.z and u.pos.x == r.b.x and u.pos.y == r.b.y then return true end end
    return false
end
WK.GAME.pull = function(lever)
    W.pulls = W.pulls + 1
    if W.stuck then return true end
    for t, ls in pairs(W.links) do for _, l in ipairs(ls) do if l == lever then
        local b = W.bld[t]; b.up = not b.up; b.gate_flags.raised = b.up
    end end end
    W.changed()
    return true
end
WK.GAME.dangers = function()
    local out = {}
    for _, v in ipairs(W.dangers) do table.insert(out, {x = v.x, y = v.y, z = v.z, inside = G.inside_fort(v)}) end
    return out
end
WK.GAME.hiders = function()
    local out = {}
    for i, u in ipairs(W.folk) do if not W.soldiers[i] then table.insert(out, P(u.pos.x, u.pos.y, u.pos.z)) end end
    return out
end
WK.GAME.gate = function(w) return W.gates[w.at.y] or W.gate end
BR.GAME.invaders = function()
    local out = {}
    for _, v in ipairs(W.dangers) do table.insert(out, {x = v.x, y = v.y, z = v.z, inside = G.inside_fort(v), group = W.group(v.x, v.y, v.z)}) end
    return out
end
BR.GAME.map = function() W.scan() end
BR.GAME.wall = function(p, strong) if W.refuse.wall then return false end table.insert(W.orders, {text = 'Cw', x = p.x, y = p.y, z = p.z}); return true end
BR.GAME.standing = function(p) if W.raw(p.x, p.y, p.z).shape == 'WALL' then return 'built' end end
BR.GAME.bars = function() return W.bars end

-- the dwarves do what was ordered
function W.work()
    for _, o in ipairs(W.orders) do
        if o.b then W.bld[o.b].built = true
            local b = W.bld[o.b]
            if b.kind == 'Construction' then b.gone = true; W.set(b.x, b.x, b.y, b.y, b.z, 'WALL', {material = 'CONSTRUCTION'}) end
        elseif o.text == 'd' then W.set(o.x, o.x, o.y, o.y, o.z, 'FLOOR')
        elseif o.text == 's' then W.set(o.x, o.x, o.y, o.y, o.z, 'WALL', {smoothed = true})
        elseif o.text == 'F' then W.set(o.x, o.x, o.y, o.y, o.z, 'FORTIFICATION')
        elseif o.text == 'Cw' then W.set(o.x, o.x, o.y, o.y, o.z, 'WALL', {material = 'CONSTRUCTION'}) end
    end
    W.orders = {}
    if W.linking then W.links[W.linking[2]] = {W.linking[1]}; W.linking = nil end
    W.changed()
end
function W.pass(n)
    local stop = W.tick + n
    while W.tick < stop do
        W.tick = W.tick + 1
        for i = 1, #W.timers do
            local t = W.timers[i]
            if t.f and t.at <= W.tick then local f = t.f; t.f = nil; f() end
        end
    end
end
function W.dwarf(x, y, z) table.insert(W.folk, {pos = P(x, y, z), military = {squad_id = -1}}); return #W.folk end
function W.move(i, x, y, z) W.folk[i].pos = P(x, y, z) end
function W.foe(x, y, z) W.dangers = x and {P(x, y, z)} or {} end
W.load, W.mods, W.dfh, W.df, W.U = load_, mods, dfh, dff, U      -- (0.120) more modules on the same fort (tests/inner_world.py)
W.siege, W.KZ = mods['ai-siege'], mods['ai-killzone']
W.SW, W.WK, W.BR, W.FE, W.G, W.A, W.PL = SW, WK, BR, FE, G, mods['ai-defence-audit'], mods['ai-defence-plans']
-- (0.114) the way left open in a siege: the hatch is W.gate, booked as shut while W.booked; W.foes: what stands about
W.booked, W.halted, W.out = true, false, 0
SW.GAME.halted = function() return W.halted end
SW.GAME.tick = function() return W.tick end
SW.GAME.booked = function() return W.booked end
SW.GAME.outside = function() return W.out end
SW.GAME.foes = function()
    local o = {army = #W.dangers, ram = W.rams or 0, great = W.great or 0, inside = 0, front = 0}
    for _, v in ipairs(W.dangers) do
        if SW.between(v.x, v.y, v.z) then o.front = o.front + 1 elseif v.x >= 32 then o.inside = o.inside + 1 end
    end
    return o
end
SW.GAME.pieces = function() if W.gate == 'gone' then return {} end return {{g = {id = 77, kind = 'hatch'}, b = {id = 77}, mine = W.mine ~= false}} end
SW.GAME.set = function(p, close)
    if W.jam then return false end
    W.gate = close and 'shut' or 'open'
    W.sets = (W.sets or 0) + 1
    W.changed()
end
G.piece_shut = function() return W.gate == 'shut' end
function W.army(n, x) W.dangers = {} for i = 1, n do table.insert(W.dangers, P(x, 45 + i, 100)) end end
return W
"""


def back(v):
    if type(v).__name__ != "_LuaTable":
        return v
    keys = list(v.keys())
    if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [back(v[k]) for k in sorted(keys)]
    return {k: back(v[k]) for k in keys}


class World:
    def __init__(self, on=("refuge", "line", "archers", "breach"), folk=14):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        src = {k: module_src(f"ai-{n}.lua") if k == "gates" else (ROOT / "lua" / f"ai-{n}.lua").read_text(encoding="utf-8")
               for k, n in (("gates", "gates"), ("killzone", "killzone"), ("audit", "defence-audit"), ("plans", "defence-plans"),
                            ("works", "defence-works"), ("breach", "defence-breach"), ("feat", "feat-defence"), ("way", "siege-way"))}
        self.W = self.lua.execute(SIM, self.lua.table_from(src))
        for i in range(folk):
            self.W.dwarf(36 + i % 4, 46 + i // 4, 90)
        self.W.raw(0, 20, 100)
        for x in range(0, 20):
            for y in range(20, 81):
                self.W.raw(x, y, 100)
        self.W.scan()
        self.switch(**{k: True for k in on})

    def switch(self, **kw):
        return self.act("defence_switch", switches=self.lua.table_from(kw))

    def act(self, name, **kw):
        return back(self.W.FE.actions[name](self.lua.table_from(kw)))

    def step(self, kind, spot="20,50,100", **kw):
        return self.act("defence_work", kind=kind, spot=spot, **kw)

    def report(self):
        return back(self.W.FE.sections.defence())

    def row(self, kind):
        return next((r for r in self.report()["works"] if r["kind"] == kind), None)

    def build(self, kind, most=40, each=None, spot="20,50,100", **kw):
        """Step by step, the dwarves at work between; the answers."""
        out = []
        for _ in range(most):
            r = self.step(kind, spot, **kw)
            out.append(r)
            if each:
                each(r)
            if r.get("stage") in ("done", "feed") or r.get("refused"):
                return out
            self.W.work()
            self.W.scan()
        raise AssertionError(out[-3:])

    def pass_(self, n):
        getattr(self.W, "pass")(n)

    def walls(self):
        return back(self.lua.eval("function(W) local n = 0 for _, t in pairs(W.tiles) do if t.shape ~= 'WALL' then n = n + 1 end end return n end")(self.W))

    def group(self, x, y, z):
        return self.W.group(x, y, z)
