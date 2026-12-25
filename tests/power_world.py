"""(0.112, 8.3) tests/brook_world.py's drawn map with machines on it: screw pumps, axles, gears, water wheels, windmills.
Not a test itself.

None of the AI's own geometry is used here: what a pump draws from, what passes power on and who can walk where is
worked out from the tiles, by the game's rules as the wiki's Screw pump, Power, Axle and Water wheel pages have them:

  pump      input and output tile. Draws from ONE LEVEL UNDER THE TILE BESIDE ITS INPUT, if that tile is open and 2/7 or
            more stands there; gives to the tile beside its output, on its own level. Its output tile is shut to all.
            Worked by a dwarf who can walk to its input tile (`Start pump manually`), or by its machine.
  power     a gear passes it on to its six sides, a pump to its ten, an axle from its two ends, a wheel from the middle
            across its length, a windmill down from its centre. Between two levels only where the upper tile has no
            floor. A gear let go stands apart. A machine works when what its parts give covers what they need.
  digging   a tile is dug only when a dwarf can walk up to it; a machine over nothing needs one beside or under it.
"""

from __future__ import annotations

import brook_world as B

MACHINES = r"""
local env = ...
local W, Sim, key = env.W, env.W.Sim, env.W.key
W.wind, W.flow, W.workers, W.fallen, W.unreached, W.locked, W.no_man, W.hand = 40, true, true, {}, {}, {}, false, {}
W.seeds = {{x = 90, y = 90, z = 100}}               -- the way out of the fort is not drawn: somebody stands outside
local KIND = {x = 'Floodgate', Tl = 'Trap', H = 'Hatch', Mg = 'GearAssembly', Mv = 'AxleVertical', p = 'FarmPlot'}
local function kind_of(text)
  if KIND[text] then return KIND[text] end
  local two = text:sub(1, 2)
  return two == 'Ms' and 'ScrewPump' or two == 'Mh' and 'AxleHorizontal' or two == 'Mw' and 'WaterWheel' or text:match('^g') and 'Bridge' or error('what is ' .. text)
end
local ids = 1000
local FROM = {u = {0, -1}, k = {1, 0}, m = {0, 1}, h = {-1, 0}}
local MACHINE = {ScrewPump = 10, GearAssembly = 5, AxleHorizontal = 1, AxleVertical = 1, WaterWheel = 10, Windmill = 0}
W.all = {}
local function add(x, y, z, kind, text, w, h)
  ids = ids + 1
  local b = {id = ids, built = false, closed = kind == 'Floodgate' or nil, want = false, x = x, y = y, z = z, pos = key(x, y, z), kind = kind, text = text, w = w, h = h, tiles = {}}
  for tx = x, x + w - 1 do for ty = y, y + h - 1 do
    table.insert(b.tiles, {x = tx, y = ty, z = z})
    W.buildings[key(tx, ty, z) .. kind] = b
  end end
  if kind == 'ScrewPump' then                         -- quickfort's letter: the side its water comes from
    local f = FROM[text:sub(3, 3)]
    local a, c = b.tiles[1], b.tiles[2]
    b.input, b.output = a, c
    if a.x + f[1] == c.x and a.y + f[2] == c.y then b.input, b.output = c, a end
    b.src = {x = b.input.x + f[1], y = b.input.y + f[2], z = z}
    b.to = {x = b.output.x - f[1], y = b.output.y - f[2], z = z}
  end
  table.insert(W.all, b)
  if kind == 'Floodgate' and W.sim then W.sim.class[Sim.key(x, y, z)] = nil end
  return b
end
local dig = env.designate
env.designate = function(cells, z, mode)
  if mode ~= 'build' then return dig(cells, z, mode) end
  for _, c in ipairs(cells) do
    local w, h = c.text:match('%((%d+)x(%d+)%)')
    add(c.x, c.y, z, kind_of(c.text), c.text, math.tointeger(w) or 1, math.tointeger(h) or 1)
  end
  return true
end
env.place_windmill = function(x, y, z) local b = add(x - 1, y - 1, z, 'Windmill', '', 3, 3); b.mid = {x = x, y = y, z = z} return true end
env.undesignate = function(cells)
  local n = 0
  for _, c in ipairs(cells) do for i = #W.digs, 1, -1 do local e = W.digs[i]; if e.x == c.x and e.y == c.y and e.z == c.z then table.remove(W.digs, i); n = n + 1 end end end
  return n
end
function W.blocked(x, y, z)
  local p = W.buildings[key(x, y, z) .. 'ScrewPump']
  return p and p.built and p.output.x == x and p.output.y == y
end

---- where a dwarf can walk
local STAND = {FLOOR = true, RAMP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local UPS, DOWNS = {STAIR_UP = true, STAIR_UPDOWN = true}, {STAIR_DOWN = true, STAIR_UPDOWN = true}
local function free(x, y, z)
  if x < 30 or x > 100 or y < 30 or y > 95 or not STAND[W.raw(x, y, z).shape] or W.blocked(x, y, z) then return false end
  local g, m = W.buildings[key(x, y, z) .. 'Floodgate'], W.buildings[key(x, y, z) .. 'GearAssembly']
  return not (g and g.built and g.closed) and not (m and m.built)
end
function W.walk()
  local seen, q = {}, {}
  local function go(x, y, z) local k = key(x, y, z); if not seen[k] and free(x, y, z) then seen[k] = true; q[#q + 1] = {x, y, z} end end
  for _, c in ipairs(W.citizens) do go(c.x, c.y, c.z) end
  for _, c in ipairs(W.seeds) do go(c.x, c.y, c.z) end
  local i = 1
  while i <= #q do
    local x, y, z = q[i][1], q[i][2], q[i][3]
    i = i + 1
    local s, up, dn = W.raw(x, y, z).shape, W.raw(x, y, z + 1).shape, W.raw(x, y, z - 1).shape
    local hatch, over = W.buildings[key(x, y, z) .. 'Hatch'], W.buildings[key(x, y, z + 1) .. 'Hatch']
    for dx = -1, 1 do for dy = -1, 1 do
      go(x + dx, y + dy, z)
      if s == 'RAMP' and (up == 'EMPTY' or up == 'RAMP_TOP') then go(x + dx, y + dy, z + 1) end
      local a = W.raw(x + dx, y + dy, z).shape
      if (a == 'EMPTY' or a == 'RAMP_TOP') and W.raw(x + dx, y + dy, z - 1).shape == 'RAMP' then go(x + dx, y + dy, z - 1) end
    end end
    if UPS[s] and DOWNS[up] and not (over and W.locked[over.id]) then go(x, y, z + 1) end
    if DOWNS[s] and UPS[dn] and not (hatch and W.locked[hatch.id]) then go(x, y, z - 1) end
  end
  return seen
end

---- the dwarves' day: what can be walked up to is dug, what is held up is built
local function floor(t) local s = W.raw(t.x, t.y, t.z).shape; return s ~= 'EMPTY' and s ~= 'RAMP_TOP' and s ~= 'WALL' end
function W.work()
  local on = true
  while on and #W.digs > 0 do
    on = false
    local at = W.walk()
    for i = #W.digs, 1, -1 do
      local c, ok = W.digs[i], false
      for dx = -1, 1 do for dy = -1, 1 do if (dx ~= 0 or dy ~= 0) and at[key(c.x + dx, c.y + dy, c.z)] then ok = true end end end
      if (c.text == 'i' or c.text == 'u') and at[key(c.x, c.y, c.z + 1)] and DOWNS[W.raw(c.x, c.y, c.z + 1).shape] then ok = true end
      if ok then W.dig(c); table.remove(W.digs, i); on = true end
    end
  end
  W.unreached = W.digs
  local at = W.walk()
  for _, b in ipairs(W.all) do
    if not b.built then
      local held, near = not MACHINE[b.kind], false
      for _, t in ipairs(b.tiles) do
        if floor(t) then held = true end
        for _, d in ipairs({{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}}) do
          for k in pairs(MACHINE) do
            local o = W.buildings[key(t.x + d[1], t.y + d[2], t.z + d[3]) .. k]
            if o and o ~= b and o.built then held = true end
          end
        end
        for dx = -1, 1 do for dy = -1, 1 do if at[key(t.x + dx, t.y + dy, t.z)] then near = true end end end
        if at[key(t.x, t.y, t.z - 1)] or at[key(t.x, t.y, t.z + 1)] then near = true end
      end
      if not held then W.fallen[b.kind .. ' ' .. b.pos] = true
      elseif not near then W.unreached_build = b.kind .. ' ' .. b.pos
      else
        b.built = true
        if b.kind == 'ScrewPump' and W.sim then W.sim.class[Sim.key(b.output.x, b.output.y, b.z)] = nil end
      end
    end
  end
end

---- power
local function ends(b)                                -- {tile, dx, dy, dz} of every side it passes power by
  local out = {}
  local function side(t, dx, dy, dz) table.insert(out, {t, dx, dy, dz}) end
  if b.kind == 'GearAssembly' or b.kind == 'ScrewPump' then
    for _, t in ipairs(b.tiles) do for _, d in ipairs({{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}}) do side(t, d[1], d[2], d[3]) end end
  elseif b.kind == 'AxleVertical' then side(b.tiles[1], 0, 0, 1); side(b.tiles[1], 0, 0, -1)
  elseif b.kind == 'AxleHorizontal' then
    local a, c = b.tiles[1], b.tiles[#b.tiles]
    local ns = b.text:match('^Mhs') ~= nil
    side(a, ns and 0 or -1, ns and -1 or 0, 0); side(c, ns and 0 or 1, ns and 1 or 0, 0)
  elseif b.kind == 'WaterWheel' then
    local ew = b.text:match('^Mws') ~= nil
    side(b.tiles[2], ew and 0 or 1, ew and 1 or 0, 0); side(b.tiles[2], ew and 0 or -1, ew and -1 or 0, 0)
  elseif b.kind == 'Windmill' then side(b.mid, 0, 0, -1) end
  return out
end
local function open_floor(x, y, z) local s = W.raw(x, y, z).shape; return s == 'EMPTY' or s == 'RAMP_TOP' or DOWNS[s] or false end
local function joined(a, b)
  for _, e in ipairs(ends(a)) do
    local t, x, y, z = e[1], e[1].x + e[2], e[1].y + e[3], e[1].z + e[4]
    if e[4] == 0 or open_floor(t.x, t.y, math.max(t.z, z)) then
      for _, f in ipairs(ends(b)) do
        local u = f[1]
        if u.x == x and u.y == y and u.z == z and u.x + f[2] == t.x and u.y + f[3] == t.y and u.z + f[4] == t.z then return true end
      end
    end
  end
  return false
end
function W.frost(x, y, z) return W.winter and W.raw(x, y, z).outside == true end
local function gives(b)
  if b.kind == 'Windmill' then return W.wind end
  if b.kind ~= 'WaterWheel' or not W.flow then return 0 end
  for _, t in ipairs(b.tiles) do if W.depth(t.x, t.y, t.z - 1) >= 4 and W.raw(t.x, t.y, t.z - 1).shape ~= 'ICE' then return 100 end end
  return 0
end
local parts, parts_of = nil, {}
function W.machine(id)                                -- {cur, need, ids} of the machine this building is part of
  local sig = {}
  for i, b in ipairs(W.all) do sig[i] = b.off and 'o' or b.built and 'b' or '.' end
  sig = table.concat(sig)
  if sig ~= parts then parts, parts_of = sig, {} end        -- (the same pieces standing: the same machines)
  local known = parts_of[id]
  if known then
    known.cur = 0
    for _, b in ipairs(known.list) do known.cur = known.cur + gives(b) end
    return known
  end
  local first
  for _, b in ipairs(W.all) do if b.id == id then first = b end end
  if not first or not first.built or first.off then return nil end
  local seen, q = {[first.id] = true}, {first}
  local cur, need, i = 0, 0, 1
  while i <= #q do
    local a = q[i]
    i = i + 1
    cur, need = cur + gives(a), need + MACHINE[a.kind] * (a.kind:match('^Axle') and #a.tiles or 1)
    for _, b in ipairs(W.all) do
      if MACHINE[b.kind] and b.built and not b.off and not seen[b.id] and joined(a, b) then seen[b.id] = true; q[#q + 1] = b end
    end
  end
  local m = {cur = cur, need = need, ids = seen, n = #q, list = q}
  for _, b in ipairs(q) do parts_of[b.id] = m end
  return m
end
env.machine_power = function(id) local m = W.machine(id); return m and {cur = m.cur, need = m.need} end
env.gear_engaged = function(id) for _, b in ipairs(W.all) do if b.id == id then return not b.off end end end
local function turning(id) for _, b in ipairs(W.all) do if b.id == id then return gives(b) > 0 end end end
env.wheel_turning, env.windmill_turning = turning, turning
env.set_pump_manual = function(id, on) W.hand[id] = on == true; return true end
env.lock_hatch = function(id) W.locked[id] = true end
env.unlock_hatch = function(id) W.locked[id] = nil end

-- the fort's record is a copy, as in the game: what a step changes and does not save is lost
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
dfhack.persistent.saveSiteData = function(k, v) W.saved[k] = copy(v) end
dfhack.persistent.getSiteData = function(k, d) return W.saved[k] and copy(W.saved[k]) or d end
-- W.kill = n: the n-th call of the game's hands from now on breaks off, and the step with it
W.calls = 0
function W.arm()
  for _, name in ipairs({'designate', 'dig_now', 'link', 'set_name', 'cancel_pulls', 'pull', 'save_state', 'place_windmill', 'set_pump_manual', 'lock_hatch'}) do
    local f = env[name]
    env[name] = function(...)
      W.calls = W.calls + 1
      if W.kill and W.calls == W.kill then W.killed = name; error('killed in ' .. name) end
      return f(...)
    end
  end
end

local gate_pull = env.pull
W.gear_jobs = {}
env.pull = function(id, instant)
  if W.pull_fails then return false end
  if not instant and W.no_man then return true end            -- (the job stands there, nobody comes)
  for _, b in ipairs(W.all) do
    if b.id == W.links[id] and b.kind == 'GearAssembly' then
      W.pulls = W.pulls + 1
      if instant then b.off = not b.off else table.insert(W.gear_jobs, {at = W.tick + 150, b = b}) end
      return true
    end
  end
  return gate_pull(id, instant)
end
env.cancel_pulls = function() W.jobs, W.gear_jobs = {}, {} end

W.lifted, W.dry_run_ticks = 0, 0
function W.each()
  for i = #W.gear_jobs, 1, -1 do
    local j = W.gear_jobs[i]
    if W.tick >= j.at then j.b.off = not j.b.off; table.remove(W.gear_jobs, i) end
  end
  if not W.sim then return end
  W.sim.pumps = {}
  local at, seen
  W.running = 0
  for _, b in ipairs(W.all) do
    if b.kind == 'ScrewPump' and b.built then
      local on = false
      if W.hand[b.id] and W.workers then
        if not W.walked or W.walked_at ~= W.tick // 1200 then W.walked, W.walked_at = W.walk(), W.tick // 1200 end
        on = W.walked[key(b.input.x, b.input.y, b.z)] == true
      end
      if not on and W.power_known ~= W.tick // 200 then W.power_known, W.power_of = W.tick // 200, {} end
      if not on then
        local m = W.power_of[b.id]
        if not m then m = W.machine(b.id) or {cur = 0, need = 1}; W.power_of[b.id] = m end
        on = m.cur >= m.need and m.cur > 0
      end
      b.on = on
      if on then
        W.running = W.running + 1
        local s = W.raw(b.src.x, b.src.y, b.z).shape
        if s == 'EMPTY' or s == 'RAMP_TOP' then
          local from, to = Sim.key(b.src.x, b.src.y, b.z - 1), Sim.key(b.to.x, b.to.y, b.z)
          W.sim:kind(from); W.sim:kind(to)
          if W.sim.class[to] ~= Sim.SOLID then table.insert(W.sim.pumps, {from = from, to = to, top = b.z}) end
        end
      end
    end
  end
end
-- winter: what lies open to the sky turns to ice, and water again in spring
function W.freeze(on)
  W.winter = on
  for k, t in pairs(W.tiles) do
    local x, y, z = k:match('^(%d+),(%d+),(%d+)$')
    x, y, z = math.tointeger(x), math.tointeger(y), math.tointeger(z)
    if on and t.outside and W.depth(x, y, z) > 0 then
      local d = W.depth(x, y, z)
      W.sim.d[Sim.key(x, y, z)] = 0
      W.tiles[k] = {shape = 'ICE', material = 'FROZEN_LIQUID', outside = true, was = {t, d}}
      W.sim.class[Sim.key(x, y, z)] = nil
    elseif not on and t.shape == 'ICE' then
      W.tiles[k] = t.was[1]
      local sk = Sim.key(x, y, z)
      W.sim.class[sk] = nil; W.sim:kind(sk); W.sim:put(sk, t.was[2])
    end
  end
  W.sim.snugs = {}
end
"""

POOL = {1: 88, 3: 86}
CORRIDOR = [(x, 62) for x in range(54, 76)] + [(68, 61), (68, 60)]


def with_machines(g):
    g.lua.execute(MACHINES, g.env)
    return g


def stack(lift=3, river=True):
    """A corridor on level 90 with a pool `lift` + 1 levels under it, rock all round; a river over it on the ground."""
    g = with_machines(B.World())
    for x, y in CORRIDOR:
        g.set(x, y, 90, shape="FLOOR")
    z = 89 - lift
    for x in range(52, 61):                                  # (9 x 9 of it: a pool a pump can draw on)
        for y in range(56, 65):
            g.set(x, y, z, shape="FLOOR", material="STONE", depth=7)
    g.W.citizens = g.rows([dict(x=70, y=62, z=90), dict(x=71, y=62, z=90)])
    bodies = [dict(kind="pool", tiles=81, nearest=g.t(x=60, y=60, z=z))]
    if river:
        for x in range(76, 79):
            for y in range(45, 76):
                g.set(x, y, 99, shape="FLOOR", material="RIVER", outside=True, depth=7)
                g.set(x, y, 100, shape="EMPTY", outside=True)
        bodies.append(dict(kind="river", tiles=93, nearest=g.t(x=76, y=60, z=99), z2=99))
        g.W.sources = g.rows([dict(x=77, y=46, z=99, top=99), dict(x=77, y=60, z=99, top=99)])
    g.W.survey = g.t(bodies=g.rows(bodies))
    g.W.begin(4000)
    return g


def dry_side(g):
    """The tiles of the stack's dry side that hold water."""
    p = g.wk("pump").plan
    return [(c.x, c.y, c.z) for c in p.dry.values() if g.W.depth(c.x, c.y, c.z) > 0]
