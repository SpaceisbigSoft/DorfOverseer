"""(0.111) A small drawn map with running water for lua/ai-waterworks (tests/test_111_brook_*.py). Not a test itself.

The ground stands at level 100, sky over it, whole rock under it. The water is lua/ai-watersim's, run all the time
(one step of it every STEP ticks: its own docs say a step is no tick, so no test asks for a speed). Levers and gates
as DF has them: a gate obeys 100 ticks after the pull, tells its old state until then, a second pull turns it round,
and it does not shut while an item lies on its tile. Dwarves dig, build, link and pull within the day.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "tests", ROOT / "brain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from lua_modules_util import module_src  # noqa: E402

SRC = module_src("ai-waterworks.lua")
SIM = (ROOT / "lua" / "ai-watersim.lua").read_text(encoding="utf-8")

WORLD = r"""
local src, simsrc = ...
local env = setmetatable({}, {__index = _G})
local Sim = setmetatable({}, {__index = _G})
assert(load(simsrc, 'ai-watersim', 't', Sim))()
local W = {tiles = {}, saved = {}, buildings = {}, links = {}, pulls = 0, citizens = {}, entrances = {}, tick = 1000, mud = {},
           timers = {}, jobs = {}, lying = {}, sources = {}, STEP = 5, digs = {}, log = {}, dug_by_hand = {}, occ = {}, open_ticks = 0}
env.W, W.Sim = W, Sim
function W.key(x, y, z) return x .. ',' .. y .. ',' .. z end
local key = W.key
local function base(x, y, z)
  if z > 100 then return {shape = 'EMPTY', material = 'AIR', outside = true} end
  if z == 100 then return {shape = 'FLOOR', material = 'SOIL', outside = true} end
  return {shape = 'WALL', material = 'STONE'}
end
function W.raw(x, y, z) return W.tiles[key(x, y, z)] or base(x, y, z) end
local FALLS = {EMPTY = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP_TOP = true}
local OPEN = {FLOOR = true, RAMP = true, STAIR_UP = true, SHRUB = true}
local function class(x, y, z)
  local g = W.buildings[key(x, y, z) .. 'Floodgate']
  local t = W.raw(x, y, z)
  if g and g.built and g.closed or W.blocked and W.blocked(x, y, z) or t.shape == 'ICE' then return Sim.SOLID end
  if FALLS[t.shape] then return Sim.FALL, t.depth end
  return OPEN[t.shape] and Sim.FLOOR or Sim.SOLID, t.depth
end
function W.set(x, y, z, f)
  local t = {}
  for k, v in pairs(W.raw(x, y, z)) do t[k] = v end
  for k, v in pairs(f) do t[k] = v end
  W.tiles[key(x, y, z)] = t
  if W.sim then
    local k = Sim.key(x, y, z)
    local d = W.sim.d[k]
    W.sim.class[k] = nil; W.sim.snugs = {}
    if f.shape and f.shape ~= 'WALL' and not f.depth then t.depth = nil end
    W.sim:kind(k)
    if d and d > 0 then W.sim:put(k, d) end
  end
end
function W.begin(dry)
  W.sim = Sim.new{tile = class, sources = W.sources, seed = 3, dry = dry or 60}
  local wet = {}                                   -- (in order: the same run every time)
  for k, t in pairs(W.tiles) do
    local x, y, z = k:match('^(%d+),(%d+),(%d+)$')
    if (t.depth or 0) > 0 then table.insert(wet, Sim.key(math.tointeger(x), math.tointeger(y), math.tointeger(z))) end
  end
  table.sort(wet)
  for _, k in ipairs(wet) do W.sim:kind(k) end
end
function W.depth(x, y, z)
  local t = W.raw(x, y, z)
  if t.magma and not W.all_magma then return t.depth or 0 end
  if not W.sim then return t.depth or 0 end
  local k = Sim.key(x, y, z)
  if W.sim.class[k] == nil then return t.depth or 0 end
  return W.sim.d[k] or 0
end
local SHAPE = {h = 'EMPTY', j = 'STAIR_DOWN', u = 'STAIR_UP', i = 'STAIR_UPDOWN', z = 'FLOOR', d = 'FLOOR'}
function W.dig(c)
  W.set(c.x, c.y, c.z, {shape = SHAPE[c.text] or 'FLOOR'})
  if c.text == 'h' and W.raw(c.x, c.y, c.z - 1).shape == 'WALL' then W.set(c.x, c.y, c.z - 1, {shape = 'RAMP'}) end
end
local function act(g)                              -- the lever acts: the gate turned round
  g.want = not g.want
  g.moving, g.at = g.want and 'opening' or 'closing', W.tick + 100
end
function W.gate()
  for k, b in pairs(W.buildings) do if k:find('Floodgate$') then return b, k end end
end
function W.advance(ticks)
  local till = W.tick + ticks
  while W.tick < till do
    W.tick = W.tick + W.STEP
    for k, g in pairs(W.buildings) do
      if g.moving and W.tick >= g.at and not (g.moving == 'closing' and W.lying[g.pos]) then
        g.closed = g.moving == 'closing'
        g.moving = nil
        local x, y, z = g.x, g.y, g.z
        if g.closed and W.sim then W.sim.d[Sim.key(x, y, z)] = 0 end
        W.set(x, y, z, {})
      end
      if g.closed == false then W.open_ticks = W.open_ticks + W.STEP end
    end
    for i = #W.jobs, 1, -1 do if W.tick >= W.jobs[i].at then act(W.jobs[i].g); table.remove(W.jobs, i) end end
    if W.each then W.each() end                    -- (tests/power_world.py: pumps, gears, frost)
    if W.sim then W.sim:step() end
    if W.room and W.sim then
      for x = W.room.x1, W.room.x2 do for y = W.room.y1, W.room.y2 do
        if W.depth(x, y, W.room.z) > 0 then W.mud[key(x, y, W.room.z)] = true end
      end end
    end
    local due = {}
    for i = #W.timers, 1, -1 do if W.tick >= W.timers[i].at then table.insert(due, table.remove(W.timers, i).f) end end
    for _, f in ipairs(due) do f() end
  end
end
-- a day of the dwarves' work
function W.work()
  for _, c in ipairs(W.digs) do W.dig(c) end
  W.digs = {}
  for _, b in pairs(W.buildings) do b.built = true end
end
dfhack = {persistent = {saveSiteData = function(k, v) W.saved[k] = v end, getSiteData = function(k, d) return W.saved[k] or d end},
          timeout = function(n, unit, f) W.timer_n = (W.timer_n or 0) + 1; table.insert(W.timers, {at = W.tick + n, f = f, id = W.timer_n}) return W.timer_n end,
          timeout_active = function(id) for _, t in ipairs(W.timers) do if t.id == id then return t.f end end end}
assert(load(src, 'ai-waterworks', 't', env))()
env.T = function(x, y, z)
  local c = {}
  for k, v in pairs(W.raw(x, y, z)) do c[k] = v end
  local d = W.depth(x, y, z)
  c.liquid, c.depth = d > 0 or nil, d > 0 and d or nil
  if W.all_magma and d > 0 then c.magma = true end
  return c
end
env.occupants = function() return W.occ end
local ids = 0
env.designate = function(cells, z, mode)
  for _, c in ipairs(cells) do
    if mode == 'build' then
      local kind = c.text == 'x' and 'Floodgate' or c.text == 'Tl' and 'Trap' or c.text == 'H' and 'Hatch' or c.text:match('^g') and 'Bridge' or 'FarmPlot'
      ids = ids + 1
      W.buildings[key(c.x, c.y, z) .. kind] = {id = ids, built = false, closed = kind == 'Floodgate' or nil, want = false, x = c.x, y = c.y, z = z, pos = key(c.x, c.y, z)}
      if kind == 'Floodgate' and W.sim then W.sim.class[Sim.key(c.x, c.y, z)] = nil end
    else table.insert(W.digs, {x = c.x, y = c.y, z = z, text = c.text}) end
  end
  return true
end
env.building = function(x, y, z, kind) return W.buildings[key(x, y, z) .. kind] end
env.link = function(l, t) W.links[l] = t return {ok = true} end
env.is_linked = function(l, t) return W.links[l] == t end
env.link_pending = function() return false end
env.gate_moving = function(id) for _, b in pairs(W.buildings) do if b.id == id then return b.moving end end end
env.pull = function(id, instant)
  W.pulls = W.pulls + 1
  for _, b in pairs(W.buildings) do
    if b.id == W.links[id] then if instant then act(b) else table.insert(W.jobs, {at = W.tick + 150, g = b}) end end
  end
  return true
end
env.cancel_pulls = function() W.jobs = {} end
env.gate_clear = function(p) local k = key(p.gate.x, p.gate.y, p.gate.z); local n = W.lying[k] and 1 or 0; W.lying[k] = nil; return n end
env.dig_now = function(x, y, z) for i = #W.digs, 1, -1 do local c = W.digs[i]; if c.x == x and c.y == y and c.z == z then W.dig(c); table.remove(W.digs, i) end end end
env.water_sim = function() return Sim end
env.citizens = function() return W.citizens end
env.water_survey = function() return W.survey end
env.mud = function(x, y, z) return W.mud[key(x, y, z)] == true end
env.now = function() return W.tick end
env.entrances = function() return W.entrances end
env.set_name = function() end
env.log_line = function(s) table.insert(W.log, s) end
env.job_on = function() return false end
env.ez = function(z) return z end
-- a world whose only liquid is magma: it flows as water does, without pressure
function W.magma_world()
  W.all_magma = true
  W.sim.push = function() return nil end
  env.mechanism_safe, env.gate_mechanisms_safe = function() return true end, function() return true end
  env.magma_parts = function() return {floodgates = 1, hatches = 1, mechanisms = 4} end
  env.building_magma_safe, env.magma_filter = function() return true end, function() return {} end
  env.everyone, env.dig_guard_why = env.citizens, function() return nil end
  env.citizen_groups = function() return {[1] = true} end
  env.walk_group = function(x, y, z) return z == 90 and W.raw(x, y, z).shape == 'FLOOR' and 1 or 0 end
  env.place_magma_shop = function(x, y, z, shop) ids = ids + 1; W.buildings[key(x, y, z) .. 'Workshop'] = {id = ids, built = false} return true end
end
env.reqscript = function(n) error('no ' .. n .. ' here') end
return env
"""


class World:
    def __init__(self):
        from lupa.lua53 import LuaRuntime
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        # no search is cut by this PC's load (32 tests at once; os.clock is the wall's on Windows): the clock goes
        # a little with each look at it, so a search that never ends is still cut
        self.lua.execute("local n = 0; os.clock = function() n = n + 1; return n / 1e6 end")
        self.env = self.lua.execute(WORLD, SRC, SIM)
        self.W = self.env.W
        self.log = []

    def t(self, **kw):
        return self.lua.table_from(kw)

    def rows(self, items):
        return self.lua.table_from([self.t(**i) for i in items])

    def set(self, x, y, z, **kw):
        self.W.set(x, y, z, self.t(**kw))

    def step(self, kind, **kw):
        return self.env.step(kind, self.t(**kw))

    def wk(self, kind):
        d = self.W.saved["ai-overseer/waterworks"]
        return d.works[kind] if d is not None else None

    def run(self, kind, days=60, until=("done",), **kw):
        """The brain asks a step a day, the dwarves do their day's work between. The stages gone through."""
        seen = []
        for _ in range(days):
            r = self.step(kind, **kw)
            w = self.wk(kind)
            if w is None:
                return seen, r
            self.W.room = w.plan.room
            if not seen or seen[-1] != w.stage:
                seen.append(w.stage)
            if w.stage in until or w.stage in ("held", "retired"):
                return seen, r
            self.W.work()
            self.W.advance(1200)
        return seen, r

    def wet(self, z, box):
        x1, y1, x2, y2 = box
        return [(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1) if self.W.depth(x, y, z) > 0]


# the farm room's map: a hall on level 90, a pond in the rock on level 89 that stands `high` levels
HALL = (44, 40, 70, 60)


def pond(high=1, w=6, h=6):
    g = World()
    x1, y1, x2, y2 = HALL
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            g.set(x, y, 90, shape="FLOOR")
    for z in range(89, 89 + high):
        for x in range(30, 30 + w):
            for y in range(47, 47 + h):
                g.set(x, y, z, shape="FLOOR" if z == 89 else "EMPTY", material="STONE", depth=7)
    g.W.citizens = g.rows([dict(x=56, y=50, z=90), dict(x=57, y=50, z=90)])
    g.W.survey = g.t(bodies=g.rows([]))
    g.W.begin(60)
    return g


def river(high=0, room=False):
    """A gate at (50, 50) on the ground, a river west of its approach; `high`: levels its upper reach stands over it."""
    g = World()
    for x in range(40, 61):
        for y in range(30, 51):
            g.set(x, y, 100, outside=False)
    for y in range(52, 58):
        g.set(40, y, 99, shape="FLOOR", material="RIVER", outside=True, depth=7)
        g.set(40, y, 100, shape="EMPTY", outside=True)
    g.W.entrances = g.rows([dict(x=50, y=50, z=100, id=1)])
    g.W.citizens = g.rows([dict(x=50, y=40, z=100), dict(x=52, y=40, z=100)])
    near = g.t(x=40, y=54, z=99)
    g.W.survey = g.t(bodies=g.rows([dict(kind="river", tiles=6, nearest=near, z2=99 + high)]))
    g.W.sources = g.rows([dict(x=40, y=54, z=99, top=max(99, 99 + high - 1))])
    g.W.begin(4000)
    return g
