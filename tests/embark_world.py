"""(0.112 4.9) Made-up embarks, true to how DF stores them, under the REAL bridge: `df` and `dfhack` themselves are
stood in for (tile types, flags, blocks, buildings, citizens), every ai-*.lua runs as it is. Not a test itself.

    E = embark_world.Embark("volcano")       # MAPS below
    r = E.act("found_fort", wide=True)       # the bridge's own action, its answer as a dict
    E.work()                                 # the dwarves dig and build what they can walk to
    E.errors                                 # Lua errors, also those a pcall swallowed, and names the fake has not
    E.danger()                               # tiles marked for digging that would let in water, magma, a cavern...

Maps (144 x 144 x 90, ground about z 60; all have caverns at z 38-41 and 20-23 and the magma sea at z 1-6):
  brook_sand   a brook, sand under grass, trees, a low hill    volcano   a cone, its pipe open to the sky at the top
  aquifer_light, aquifer_heavy   three wet levels everywhere   shore     the sea in the west, a sand beach, no fresh water
  glacier      ice for soil, nothing grows, no open water      rock      bare rock: no soil, wood or water
  dunes        sand five deep, no wood, no water               flat      no hill, clay, trees, a murky pool
  deep_soil    flat, twelve levels of clay                     winter    brook_sand with its brook and pool frozen
  cliff        a sheer face of 14 levels, no way up it, a brook at its foot     evil   flat, in a region of evil
Time is Lua instructions, not the clock (LUA_PER_S a second), so a busy PC gives the same answers.
"""

from __future__ import annotations

import base64
import json
import lzma
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

MAPS = ("brook_sand", "volcano", "aquifer_light", "aquifer_heavy", "shore", "glacier", "rock", "dunes", "flat",
        "deep_soil", "winter", "cliff", "evil")

ENGINE = r"""
local NAMES, DIR, MAP, PER_S, _, GROUND, GATE_FIXTURE = ...
local W = {errors = {}, idx = {}, persist = {}, buildings = {}, placed = {}, log = {}, now = 0, ids = 100, items = {},
  X = GROUND and GROUND.X or 144, Y = GROUND and GROUND.Y or 144, Z = GROUND and GROUND.Z or 90}
local X, Y, Z = W.X, W.Y, W.Z
local real_ipairs, real_pcall, real_xpcall = ipairs, pcall, xpcall

-- time: instructions run ---------------------------------------------------------------------------------
W.steps, W.limit = 0, 0
local function count()
  W.steps = W.steps + 10000
  if W.limit > 0 and W.steps > W.limit then W.looped = true; error('EMBARK: ran on too long', 2) end
end
debug.sethook(count, '', 10000)
local make = coroutine.create                -- (a hook counts its own coroutine alone: the sliced searches run in others)
coroutine.create = function(f) local co = make(f) debug.sethook(co, count, '', 10000) return co end
coroutine.wrap = function(f) local co = coroutine.create(f)
  return function(...) local r = table.pack(coroutine.resume(co, ...)) if not r[1] then error(r[2], 0) end return table.unpack(r, 2, r.n) end end
local base_os = os
os = setmetatable({clock = function() return W.steps / PER_S end, time = function() return 1766600000 + W.steps // PER_S end}, {__index = base_os})

local function note(e)
  local s = tostring(e):gsub('^.*/lua/', '')
  W.errors[s] = (W.errors[s] or 0) + 1
end
-- a fault is written down even if a pcall takes it
pcall = function(f, ...)
  local r = table.pack(real_xpcall(f, function(e)
    local s = tostring(e)
    if s:find('attempt to') or s:find('EMBARK') or s:find('bad argument') then      -- where: a bare "attempt to call a nil value" says nothing
      local at = {}
      for l in debug.traceback('', 2):gmatch('[%w%-_]+%.lua:%d+') do if #at < 3 then at[#at + 1] = l end end
      note(s .. '  @ ' .. table.concat(at, ' < '))
    end
    return e
  end, ...))
  if not r[1] and W.looped then error(r[2], 0) end
  return table.unpack(r, 1, r.n)
end
xpcall = function(f, h, ...) local r = table.pack(real_xpcall(f, h, ...)) if W.looped then error('EMBARK: ran on too long', 0) end return table.unpack(r, 1, r.n) end

-- DF's vectors: from 0, #, insert, erase -----------------------------------------------------------------
local VM = {}
VM.__len = function(v) return rawget(v, 'n_') end
VM.__index = function(v, k)
  if VM[k] then return VM[k] end
  if math.type(k) == 'integer' then error('EMBARK: index out of bounds ' .. k, 2) end
  return nil
end
function VM.insert(v, at, x)
  if at == '#' then at = v.n_ end
  for i = v.n_, at + 1, -1 do rawset(v, i, rawget(v, i - 1)) end
  rawset(v, at, x); v.n_ = v.n_ + 1
end
function VM.erase(v, at) for i = at, v.n_ - 2 do rawset(v, i, rawget(v, i + 1)) end rawset(v, v.n_ - 1, nil); v.n_ = v.n_ - 1 end
function VM.resize(v, n) for i = n, v.n_ - 1 do rawset(v, i, nil) end v.n_ = n end
local function vec(t)
  local v = {n_ = #(t or {})}
  for i, x in real_ipairs(t or {}) do v[i - 1] = x end
  return setmetatable(v, VM)
end
W.vec = vec
ipairs = function(t)
  if getmetatable(t) ~= VM then return real_ipairs(t) end
  return function(_, i) i = i + 1 if i < t.n_ then return i, rawget(t, i) end end, t, -1
end

local function strictly(t, what)
  return setmetatable(t, {__index = function(_, k) error('EMBARK: no ' .. what .. '.' .. tostring(k), 2) end})
end
local function false_all(t) return setmetatable(t or {}, {__index = function() return false end}) end

-- df ------------------------------------------------------------------------------------------------------
df = {}
for name, vals in pairs(NAMES) do
  local e, first = {}, vals[1] == 'NONE' and -1 or 0
  for i, v in real_ipairs(vals) do e[v] = i - 1 + first; e[i - 1 + first] = v end
  df[name] = setmetatable(e, {__index = function(_, k) if type(k) == 'string' and k ~= 'attrs' then error('EMBARK: no df.' .. name .. '.' .. k, 2) end end})
end
local WALK = {}
for _, s in real_ipairs{'FLOOR', 'BOULDER', 'PEBBLES', 'STAIR_UP', 'STAIR_DOWN', 'STAIR_UPDOWN', 'RAMP', 'BROOK_TOP', 'SAPLING', 'SHRUB', 'BROOK_BED'} do WALK[s] = true end
rawset(df.tiletype_shape, 'attrs', {})
local BASIC = {WALL = 'Wall', FORTIFICATION = 'Wall', RAMP = 'Ramp', STAIR_UP = 'Stair', STAIR_DOWN = 'Stair', STAIR_UPDOWN = 'Stair', EMPTY = 'Open', RAMP_TOP = 'Open'}
for i, v in pairs(df.tiletype_shape) do if math.type(i) == 'integer' then
  df.tiletype_shape.attrs[i] = {walkable = WALK[v] == true, basic_shape = df.tiletype_shape_basic[BASIC[v] or 'Floor'], passable_low = v == 'EMPTY' or v == 'STAIR_DOWN' or v == 'STAIR_UPDOWN' or v == 'RAMP_TOP'}
end end
local TT, TTN = {}, {}                 -- a tile type for each shape, material and special that the map uses
df.tiletype = {attrs = {}}
local function tt(shape, mat, special)
  special = special or 'NORMAL'
  local k = shape .. '/' .. mat .. '/' .. special
  if not TT[k] then
    local n = #TTN + 1
    TTN[n], TT[k] = k, n
    df.tiletype[n], df.tiletype[k] = k, n
    df.tiletype.attrs[n] = {shape = df.tiletype_shape[shape], material = df.tiletype_material[mat], special = df.tiletype_special[special], direction = '--------', variant = 0}
  end
  return TT[k]
end
W.tt = tt
for _, m in real_ipairs{'SOIL', 'STONE', 'MINERAL', 'LAVA_STONE', 'FROZEN_LIQUID', 'GRASS_LIGHT', 'CONSTRUCTION'} do
  for _, s in real_ipairs{'WALL', 'FLOOR', 'RAMP', 'STAIR_UP', 'STAIR_DOWN', 'STAIR_UPDOWN', 'FORTIFICATION', 'PEBBLES', 'BOULDER'} do tt(s, m) end
  tt('WALL', m, 'SMOOTH') tt('FLOOR', m, 'SMOOTH')
end
df.tiletype.OpenSpace = tt('EMPTY', 'AIR')
tt('RAMP_TOP', 'AIR')

-- the map: a column gives its ground and what lies in it --------------------------------------------------
local function hyp(x, y, cx, cy) return math.sqrt((x - cx) ^ 2 + (y - cy) ^ 2) end
local function trees(x, y, every) return (x * 7 + y * 13) % every == 0 and x % 2 == 0 end
local COL = {}
local function brook(x, y, frozen)
  local h = 60 + math.floor(math.max(0, 8 - hyp(x, y, 112, 34) / 5))
  local c = {h = h, soil = h > 62 and 0 or 3, sand = true, top = h > 62 and 'bare' or 'grass'}
  local bx = 52 + 7 * math.sin(y / 19)
  if math.abs(x - bx) < 2 then c.top = frozen and 'ice_brook' or 'brook' end
  if hyp(x, y, 90, 104) < 4 then c.top = frozen and 'ice_pool' or 'pool' end
  if x < 40 and trees(x, y, 11) then c.top = 'tree' end
  return c
end
function COL.brook_sand(x, y) return brook(x, y) end
function COL.winter(x, y) return brook(x, y, true) end
function COL.volcano(x, y)
  local d = hyp(x, y, 98, 52)
  local r = 6
  if d < r then return {h = 71, top = 'magma', pipe = true} end
  local h = math.min(72, 60 + math.floor(math.max(0, (42 - d) / 3)))
  return {h = h, soil = d < 44 and 0 or 2, top = d < 44 and 'bare' or trees(x, y, 17) and 'tree' or 'grass', warm = d < r + 1.5, lava = d < 14}
end
function COL.aquifer_light(x, y) return {h = 60, soil = 3, top = trees(x, y, 13) and 'tree' or 'grass', aq = {55, 57}} end
function COL.aquifer_heavy(x, y) local c = COL.aquifer_light(x, y) c.heavy = true return c end
function COL.shore(x, y)
  local edge = 44 + 4 * math.sin(y / 15)
  if x < edge then return {h = 60, top = 'sea', depth = math.max(1, math.min(8, math.floor((edge - x) / 4) + 1)), soil = 3, sand = true} end
  return {h = 60, soil = 3, sand = true, top = x < edge + 12 and 'sand' or trees(x, y, 13) and 'tree' or 'grass'}
end
function COL.glacier(x, y) return {h = 60 + (hyp(x, y, 110, 40) < 20 and 2 or 0), ice = 3, top = 'ice'} end
function COL.rock(x, y) return {h = 60 + math.floor(2 * math.sin(x / 21)), soil = 0, top = 'bare'} end
function COL.dunes(x, y) return {h = 60 + math.floor(1.5 * math.sin((x + y) / 17) + 0.5), soil = 5, sand = true, top = 'sand'} end
function COL.flat(x, y) return {h = 60, soil = 3, top = hyp(x, y, 100, 96) < 5 and 'pool' or trees(x, y, 13) and 'tree' or 'grass'} end
function COL.cliff(x, y)
  if x > 84 + 3 * math.sin(y / 23) then return {h = 74, soil = 2, top = trees(x, y, 13) and 'tree' or 'grass'} end
  return {h = 60, soil = 2, top = math.abs(x - 40) < 2 and 'brook' or trees(x, y, 17) and 'tree' or 'grass'}
end
function COL.evil(x, y) return COL.flat(x, y) end
function COL.deep_soil(x, y) return {h = 60, soil = 12, top = trees(x, y, 13) and 'tree' or 'grass'} end
W.BIOME = ({glacier = 'GLACIER', dunes = 'DESERT_SAND', rock = 'DESERT_ROCK', volcano = 'MOUNTAIN'})[MAP] or 'FOREST_TEMPERATE_BROADLEAF'

local cols = {}
local function col(x, y)
  local k = y * X + x
  local c = cols[k]
  if not c then c = COL[MAP](x, y); cols[k] = c end
  return c
end
local function ground_code(x, y, z)
  local byte = GROUND.planes:byte((z * Y + y) * X + x + 1)
  return byte and GROUND.codes[byte + 1]
end
if GROUND then
  local top = {trunk = 'tree', brook = 'brook', brookbed = 'brook', poolbed = 'pool', water = 'pool', pipe = 'magma', msea = 'magma'}
  col = function(x, y)
    local k = y * X + x
    local c = cols[k]
    if not c then
      local h = GROUND.ground:byte(k + 1)
      c = {h = h, top = top[ground_code(x, y, h)] or 'grass'}
      cols[k] = c
    end
    return c
  end
end
W.col = col
local R = {}                            -- the shared records of untouched ground
local function rec(shape, mat, f)
  local r = f or {}
  r.tt = tt(shape, mat, r.special)
  r.shape, r.mat = shape, mat
  return r
end
local function shared(name, shape, mat, f) R[name] = rec(shape, mat, f) end
shared('air', 'EMPTY', 'AIR', {outside = true, light = true, sub = false})
shared('branch', 'BRANCH', 'TREE', {outside = true, light = true, sub = false})
shared('trunk', 'WALL', 'TREE', {light = true, sub = false})
shared('grass', 'FLOOR', 'GRASS_LIGHT', {outside = true, light = true, sub = false})
shared('sand', 'FLOOR', 'SOIL', {outside = true, light = true, sub = false})
shared('bare', 'FLOOR', 'STONE', {outside = true, light = true, sub = false})
shared('ice', 'FLOOR', 'FROZEN_LIQUID', {outside = true, light = true, sub = false})
shared('ramp', 'RAMP', 'STONE', {outside = true, light = true, sub = false})
shared('ramptop', 'RAMP_TOP', 'AIR', {outside = true, light = true, sub = false})
shared('brook', 'BROOK_TOP', 'BROOK', {outside = true, light = true, sub = false})
shared('brookbed', 'BROOK_BED', 'BROOK', {water = 7, sub = false})
shared('frozen', 'WALL', 'FROZEN_LIQUID', {sub = false})
shared('pool', 'EMPTY', 'AIR', {outside = true, light = true, sub = false, water = 0})
shared('poolbed', 'FLOOR', 'POOL', {outside = true, light = true, sub = false, water = 7, stagnant = true})
shared('sea', 'EMPTY', 'AIR', {outside = true, light = true, sub = false, water = 7, salt = true})
shared('seabed', 'FLOOR', 'SOIL', {outside = true, light = true, sub = false, water = 7, salt = true})
shared('pipe', 'EMPTY', 'AIR', {water = 7, magma = true, fl = true, warm = true, sub = false})
shared('pipetop', 'EMPTY', 'AIR', {water = 7, magma = true, fl = true, warm = true, sub = false, outside = true, light = true})
shared('soil', 'WALL', 'SOIL', {hidden = true})
shared('stone', 'WALL', 'STONE', {hidden = true})
shared('icewall', 'WALL', 'FROZEN_LIQUID', {hidden = true})
shared('ore', 'WALL', 'MINERAL', {hidden = true, ore = true})
shared('lava', 'WALL', 'LAVA_STONE', {hidden = true})
shared('warm', 'WALL', 'STONE', {hidden = true, warm = true})
shared('wetsoil', 'WALL', 'SOIL', {hidden = true, aq = true})
shared('wetstone', 'WALL', 'STONE', {hidden = true, aq = true})
shared('hvsoil', 'WALL', 'SOIL', {hidden = true, aq = true, heavy = true})
shared('hvstone', 'WALL', 'STONE', {hidden = true, aq = true, heavy = true})
shared('cavefloor', 'FLOOR', 'STONE', {hidden = true, fg = true})
shared('cave', 'EMPTY', 'AIR', {hidden = true, fg = true})
shared('lake', 'EMPTY', 'AIR', {hidden = true, fg = true, water = 7})
shared('lakebed', 'FLOOR', 'STONE', {hidden = true, fg = true, water = 7})
shared('msea', 'EMPTY', 'AIR', {hidden = true, fg = true, water = 7, magma = true, warm = true})
if GROUND then
  for _, r in real_ipairs{
    {'dugfloor', 'FLOOR', 'STONE'}, {'dugsoil', 'FLOOR', 'SOIL'},
    {'dugup', 'STAIR_UP', 'STONE'}, {'dugdown', 'STAIR_DOWN', 'STONE'}, {'dugupdown', 'STAIR_UPDOWN', 'STONE'},
    {'dugramp', 'RAMP', 'STONE'}, {'dugramptop', 'RAMP_TOP', 'AIR'}, {'dugopen', 'EMPTY', 'AIR'},
    {'fort', 'FORTIFICATION', 'STONE'}, {'seenstone', 'WALL', 'STONE'}, {'seensoil', 'WALL', 'SOIL'},
  } do shared(r[1], r[2], r[3], {hidden = false, sub = true}) end
  for _, r in real_ipairs{
    {'cwall', 'WALL'}, {'cfloor', 'FLOOR'}, {'cstairs', 'STAIR_UPDOWN'}, {'cramp', 'RAMP'}, {'cfort', 'FORTIFICATION'},
  } do
    shared(r[1], r[2], 'CONSTRUCTION', {hidden = false, sub = true})
    shared(r[1] .. 'o', r[2], 'CONSTRUCTION', {hidden = false, outside = true, light = true, sub = false})
  end
  shared('smoothwall', 'WALL', 'STONE', {hidden = false, sub = true, special = 'SMOOTH'})
  shared('shade', 'FLOOR', 'GRASS_LIGHT', {hidden = false, outside = false, light = false, sub = false})
  shared('water', 'EMPTY', 'AIR', {hidden = false, outside = true, light = true, sub = false, water = 7})
  shared('caveramp', 'RAMP', 'STONE', {hidden = true, fg = true})
end
local CAVES = {{38, 41}, {20, 23}}
W.CAVES = CAVES
local function slope(x, y, h)           -- a natural ramp at the foot of a step up, so that hills can be climbed
  for _, d in real_ipairs{{1, 0}, {-1, 0}, {0, 1}, {0, -1}} do
    local a, b = x + d[1], y + d[2]
    if a >= 0 and b >= 0 and a < X and b < Y and col(a, b).h == h + 1 and col(a, b).top ~= 'magma' then return true end
  end
end
local TREED = {grass = true, sand = true, bare = true, ice = true, tree = true}
local function untouched(x, y, z)
  local c = col(x, y)
  local h = c.h
  if z > h then
    if c.top == 'tree' and z <= h + 3 then return R.trunk end
    if z == h + 1 and TREED[c.top] and slope(x, y, h) then return R.ramptop end
    if z == h + 3 then for dx = -1, 1 do for dy = -1, 1 do local a, b = x + dx, y + dy
      if a >= 0 and b >= 0 and a < X and b < Y then local n = col(a, b) if n.top == 'tree' and n.h == h then return R.branch end end end end end
    return R.air
  end
  if z <= 0 then return R.stone end
  if c.pipe then return z == h and R.pipetop or z >= 7 and R.pipe or z < 7 and R.msea end
  if z == h then
    if c.top == 'tree' then return R.trunk end
    if c.top == 'sea' then return R.sea end
    if c.top == 'pool' then return R.pool end
    if c.top == 'ice_brook' or c.top == 'ice_pool' then return R.ice end
    if c.top == 'brook' then return R.brook end
    return slope(x, y, h) and R.ramp or R[c.top]
  end
  if c.top == 'sea' and z >= h - c.depth then return z == h - c.depth and R.seabed or R.sea end
  if z == h - 1 then
    if c.top == 'pool' then return R.poolbed elseif c.top == 'brook' then return R.brookbed end
    if c.top == 'ice_brook' or c.top == 'ice_pool' then return R.frozen end
  end
  local d = h - z
  local soft = d <= (c.soil or 0)
  if c.aq and z >= c.aq[1] and z <= c.aq[2] then
    if c.heavy then return soft and R.hvsoil or R.hvstone end
    return soft and R.wetsoil or R.wetstone
  end
  if soft then return R.soil end
  if c.ice and d <= c.ice then return R.icewall end
  if z < 7 then return z >= 1 and R.msea or R.stone end
  if z == 7 or c.warm then return R.warm end
  for i, v in real_ipairs(CAVES) do
    if z >= v[1] and z <= v[2] and hyp(x, y, 72, 72) < 62 then
      if hyp(x, y, 60, 80) < 9 and z <= v[1] + 1 then return z == v[1] and R.lakebed or R.lake end
      return z == v[1] and R.cavefloor or R.cave
    end
  end
  if c.lava then return R.lava end
  if (x // 5 * 3 + y // 7 * 5 + z * 11) % 23 == 0 and (x + y) % 3 == 0 then return R.ore end
  return R.stone
end
if GROUND then
  untouched = function(x, y, z)
    local code = ground_code(x, y, z)
    return code and R[code]
  end
end
local function peek(x, y, z)
  if x < 0 or y < 0 or z < 0 or x >= X or y >= Y or z >= Z then return nil end
  return W.idx[(z * Y + y) * X + x] or untouched(x, y, z)
end
W.peek = peek
local function own(x, y, z, quiet)      -- quiet: a mark that changes nobody's way, the walking areas stand
  local n = (z * Y + y) * X + x
  local t = W.idx[n]
  if not t then t = {} for k, v in pairs(untouched(x, y, z)) do t[k] = v end t.x, t.y, t.z = x, y, z; W.idx[n] = t end
  if not quiet then W.groups = nil end
  return t
end
W.own = own
function W.set(x, y, z, shape, f)
  local t = own(x, y, z)
  for k, v in pairs(f or {}) do t[k] = v end
  if shape then t.shape = shape end
  t.tt = tt(t.shape, t.mat, t.special)
  return t
end

-- flags: read from the tile, a write goes to the tile
local READ = {dig = function(t) return t.dig or 0 end, smooth = function(t) return t.smooth or 0 end, flow_size = function(t) return t.water or 0 end,
  liquid_type = function(t) return t.magma == true end, hidden = function(t) return t.hidden == true end, outside = function(t) return t.outside == true end,
  light = function(t) return t.light == true end, subterranean = function(t) return t.sub ~= false end, water_table = function(t) return t.aq == true end,
  water_stagnant = function(t) return t.stagnant == true end, water_salt = function(t) return t.salt == true end, feature_local = function(t) return t.fl == true end,
  feature_global = function(t) return t.fg == true end, pile = function(t) return t.pile == true end, rained = function() return false end,
  traffic = function(t) return t.traffic or 0 end, flow_forbid = function() return false end, geolayer_index = function(t) return t.mat == 'SOIL' and 0 or 1 end,
  biome = function() return 0 end}
local WROTE = {dig = 'dig', smooth = 'smooth', traffic = 'traffic', hidden = 'hidden', pile = 'pile', flow_size = 'water', liquid_type = 'magma'}
local DES = {__index = function(p, k) local f = READ[k] if not f then error('EMBARK: no designation.' .. tostring(k), 2) end return f(peek(p[1], p[2], p[3])) end,
             __newindex = function(p, k, v) local n = WROTE[k] if not n then error('EMBARK: write designation.' .. tostring(k), 2) end own(p[1], p[2], p[3], n ~= 'water' and n ~= 'magma')[n] = v end}
local ORD = {building = function(t) return t.bocc or 0 end, dig_marked = function(t) return t.marked == true end, item = function() return false end, unit = function() return false end,
  heavy_aquifer = function(t) return t.heavy == true end, no_grow = function() return false end, carve_track_north = function() return false end, carve_track_south = function() return false end,
  carve_track_east = function() return false end, carve_track_west = function() return false end, dig_auto = function() return false end, unit_grounded = function() return false end,
  monster_lair = function() return false end, spoor = function() return false end}
local OCC = {__index = function(p, k) local f = ORD[k] if not f then error('EMBARK: no occupancy.' .. tostring(k), 2) end return f(peek(p[1], p[2], p[3])) end,
             __newindex = function(p, k, v) if k == 'dig_marked' then own(p[1], p[2], p[3], true).marked = v elseif k ~= 'no_grow' and k ~= 'dig_auto' then error('EMBARK: write occupancy.' .. tostring(k), 2) end end}
local function xyz(a, b, c) if type(a) == 'table' then return a.x, a.y, a.z end return a, b, c end
local function grid(f) return setmetatable({}, {__index = function(_, i) return setmetatable({}, {__index = function(_, j) return f(i, j) end}) end}) end
local blocks = {}
local function block(bx, by, z)
  local k = (z * 64 + by) * 64 + bx
  if blocks[k] then return blocks[k] end
  local ox, oy = bx * 16, by * 16
  local pipe, deep, global = false, nil, nil
  if GROUND then
    local layer = GROUND.deep[z + 1]
    for i = 0, 255 do
      local t = peek(ox + i % 16, oy + i // 16, z)
      if t and t.fl then pipe = true end
      if t and t.fg and layer and layer >= 0 then global, deep = layer, math.min(layer, 2) end
    end
  else
    for i = 0, 255 do local t = peek(ox + i % 16, oy + i // 16, z) if t.fl then pipe = true end
      if t.fg then deep = z < 8 and 2 or z < 30 and 1 or 0 end end
  end
  local ores = {}
  local b = {map_pos = {x = ox, y = oy, z = z}, region_pos = {x = 5, y = 5}, local_feature = pipe and 0 or -1,
    global_feature = global or deep or -1, layer_depth = deep or -1,
    designation = grid(function(i, j) return setmetatable({ox + i, oy + j, z}, DES) end), occupancy = grid(function(i, j) return setmetatable({ox + i, oy + j, z}, OCC) end),
    tiletype = grid(function(i, j) return peek(ox + i, oy + j, z).tt end), temperature_1 = grid(function(i, j) return peek(ox + i, oy + j, z).warm and 10080 or 10015 end),
    temperature_2 = grid(function() return 10015 end), walkable = grid(function(i, j) return W.group(ox + i, oy + j, z) end),
    flags = {designated = false}, block_burrows = {}, block_events = nil}
  local vein = {_t = 'block_square_event_mineralst', inorganic_mat = 3, flags = {cluster = true, vein = true}, tile_bitmask = {}}
  function vein.tile_bitmask.getassignment(_, i, j) if type(i) == 'table' then i, j = i.x, i.y end return peek(ox + (i & 15), oy + (j & 15), z).ore == true end
  vein.getassignment = vein.tile_bitmask.getassignment
  vein.tile_bitmask.bits = setmetatable({}, {__index = function(_, j) local m = 0 for i = 0, 15 do if peek(ox + i, oy + j, z).ore then m = m | (1 << i) end end return m end})
  b.block_events = vec{vein}
  blocks[k] = b
  return b
end

local M = {}
dfhack = {maps = strictly(M, 'dfhack.maps')}
function M.getTileSize() return X, Y, Z end
function M.getSize() return X // 16, Y // 16, Z end
function M.getTileType(a, b, c) local t = peek(xyz(a, b, c)) return t and t.tt or nil end
function M.getTileFlags(a, b, c) local x, y, z = xyz(a, b, c) if not peek(x, y, z) then return nil end return setmetatable({x, y, z}, DES), setmetatable({x, y, z}, OCC) end
function M.getTileBlock(a, b, c) local x, y, z = xyz(a, b, c) if not peek(x, y, z) then return nil end return block(x // 16, y // 16, z) end
function M.getBlock(bx, by, z) if bx < 0 or by < 0 or z < 0 or bx >= X // 16 or by >= Y // 16 or z >= Z then return nil end return block(bx, by, z) end
function M.isValidTilePos(a, b, c) return peek(xyz(a, b, c)) ~= nil end
function M.isTileVisible(a, b, c) return not peek(xyz(a, b, c)).hidden end
function M.getTileAssignment(mask, x, y) return mask:getassignment(x, y) end
function M.getTileBiomeRgn(a, b, c) return 5, 5 end
W.REGION = {biome = W.BIOME, evilness = MAP == 'evil' and 90 or 40, savagery = 40, vegetation = 40, rainfall = 40, drainage = 40, geo_index = 0, region_id = 0, temperature = 20, volcanism = 10}
function M.getRegionBiome() return W.REGION end
function M.getBiomeType() return df.biome_type[W.BIOME] end
function M.getLocalInitFeature() return W.pipe_feature end
function M.getGlobalInitFeature(i) return W.gfeat[i] end
function M.enableBlockUpdates() end
function M.getPlantAtTile(a, b, c) local x, y, z = xyz(a, b, c) local t = peek(x, y, z)
  if not (t and t.mat == 'TREE') then return nil end
  local cc = col(x, y) if cc.top ~= 'tree' then return nil end
  W.plants_at = W.plants_at or {} return W.plants_at[y * X + x] end
-- walking areas -------------------------------------------------------------------------------------------
local function walkable(x, y, z)
  local t = peek(x, y, z)
  return t and WALK[t.shape] and (t.water or 0) < 4 and not (t.magma and (t.water or 0) > 0) and t.bocc ~= df.tile_building_occ.Impassable and t.bocc ~= df.tile_building_occ.Obstacle and t or nil
end
local STEP = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
function W.flood(x, y, z, g, mark)
  local q, n = {{x, y, z}}, 1
  mark[(z * Y + y) * X + x] = g
  while n > 0 do
    local p = q[n]; q[n] = nil; n = n - 1
    local px, py, pz = p[1], p[2], p[3]
    local t = peek(px, py, pz)
    local function go(a, b, c)
      local k = (c * Y + b) * X + a
      if not mark[k] and walkable(a, b, c) then mark[k] = g; n = n + 1; q[n] = {a, b, c} end
    end
    for _, d in real_ipairs(STEP) do
      local a, b = px + d[1], py + d[2]
      go(a, b, pz)
      if t.shape == 'RAMP' then local up = peek(px, py, pz + 1) if up and (up.shape == 'RAMP_TOP' or up.shape == 'EMPTY') then go(a, b, pz + 1) end end
      local under = peek(a, b, pz - 1)
      if under and under.shape == 'RAMP' then local over = peek(a, b, pz) if over.shape == 'RAMP_TOP' or over.shape == 'EMPTY' then go(a, b, pz - 1) end end
    end
    if t.shape == 'STAIR_UP' or t.shape == 'STAIR_UPDOWN' then local u = peek(px, py, pz + 1) if u and (u.shape == 'STAIR_DOWN' or u.shape == 'STAIR_UPDOWN') then go(px, py, pz + 1) end end
    if t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' then local u = peek(px, py, pz - 1) if u and (u.shape == 'STAIR_UP' or u.shape == 'STAIR_UPDOWN') then go(px, py, pz - 1) end end
  end
end
function W.group(x, y, z)
  if not walkable(x, y, z) then return 0 end
  if not W.groups then W.groups, W.ngroup = {}, 0 end
  local k = (z * Y + y) * X + x
  if not W.groups[k] then W.ngroup = W.ngroup + 1; W.flood(x, y, z, W.ngroup, W.groups) end
  return W.groups[k]
end
function M.getWalkableGroup(p) if not peek(p.x, p.y, p.z) then return 0 end return W.group(p.x, p.y, p.z) end
function M.canWalkBetween(a, b) local g = M.getWalkableGroup(a) return g ~= 0 and g == M.getWalkableGroup(b) end
M.canStepBetween = M.canWalkBetween

-- buildings -----------------------------------------------------------------------------------------------
local B = {}
dfhack.buildings = strictly(B, 'dfhack.buildings')
local ISZONE = {Civzone = true}
function B.findAtTile(a, b, c) local x, y, z = xyz(a, b, c)
  for i = #W.buildings, 1, -1 do local v = W.buildings[i] if v.z == z and x >= v.x1 and x <= v.x2 and y >= v.y1 and y <= v.y2 and not ISZONE[v.kind_] then return v end end end
function B.findCivzonesAt(a, b, c) local x, y, z = xyz(a, b, c) local o = {}
  for _, v in real_ipairs(W.buildings) do if v.z == z and x >= v.x1 and x <= v.x2 and y >= v.y1 and y <= v.y2 and ISZONE[v.kind_] then o[#o + 1] = v end end
  return #o > 0 and vec(o) or nil end
function B.containsTile(b, x, y) return x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 end
function B.markedForRemoval(b) return b.gone == true end
function B.isPitPond() return false end
function B.isActive() return true end
function B.isActivityZone(b) return b.kind_ == 'Civzone' end
function B.isPenPasture() return false end
function B.getName(b) return b.name end
function B.getStockpileContents() return {} end
function B.deconstruct(b) for i, v in real_ipairs(W.buildings) do if v == b then table.remove(W.buildings, i) break end end
  for x = b.x1, b.x2 do for y = b.y1, b.y2 do own(x, y, b.z).bocc = nil end end return true end
local PILE_KEYS = {a = 'animals', f = 'food', u = 'furniture', y = 'corpses', r = 'refuse', s = 'stone', z = 'ammo', n = 'coins',
  b = 'bars_blocks', e = 'gems', g = 'finished_goods', l = 'leather', h = 'cloth', w = 'wood', p = 'weapons_trapcomps', d = 'armor', S = 'sheet'}
local PILE_FLAGS = {}
for _, flag in pairs(PILE_KEYS) do PILE_FLAGS[flag] = true end
function W.building(kind, x1, y1, x2, y2, z, f)
  W.ids = W.ids + 1
  local b = {id = W.ids, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z, centerx = (x1 + x2) // 2, centery = (y1 + y2) // 2, name = '', kind_ = kind, built_ = true,
             jobs = vec{}, contained_items = vec{}, general_refs = vec{}, flags = {}, gate_flags = {closed = false, closing = false, opening = false}, relations = vec{},
             parents = vec{}, children = vec{}, activities = vec{}, assigned_units = vec{}, mat_type = 0, mat_index = 1, type = 0, race = -1, door_flags = {forbidden = false, closed = false, internal = false, pet_passable = false, taken_by_invaders = false, used_by_intruder = false, operated_by_mechanisms = false}, owner_id = -1,
             specific_refs = vec{}, linked_mechanisms = vec{}, room = {extents = nil, x = x1, y = y1, width = 0, height = 0}, spec_sub_flag = {active = true}, location_id = -1, stockpile_number = W.ids}
  for k, v in pairs(f or {}) do b[k] = v end
  if kind == 'Stockpile' then
    if b.settings == nil then b.settings = {} end
    local settings = b.settings
    if type(settings) == 'table' then
      if settings.flags == nil then settings.flags = {} end
      if settings.food == nil then settings.food = {} end
      if type(settings.flags) == 'table' then
        for flag in pairs(PILE_FLAGS) do if settings.flags[flag] == nil then settings.flags[flag] = false end end
      end
    end
    if b.storage == nil then b.storage = {max_barrels = 0, max_bins = 0, max_wheelbarrows = 0} end
    if b.stockpile_flag == nil then b.stockpile_flag = {use_links_only = false} end
  end
  function b.getType() return df.building_type[kind] end
  function b.getSubtype() return b.type end
  function b.getCustomType() return -1 end
  function b.getBuildStage() return b.built_ and 3 or 0 end
  function b.getMaxBuildStage() return 3 end
  function b.isSettingOccupancy() return true end
  function b.getUsers() return vec{} end
  W.buildings[#W.buildings + 1] = b
  if kind ~= 'Civzone' and kind ~= 'Stockpile' then
    for x = x1, x2 do for y = y1, y2 do
      if not GROUND or peek(x, y, z) then
        local t = own(x, y, z)
        if not GROUND or kind ~= 'Wagon' or not t.bocc then t.bocc = df.tile_building_occ.Planned end
      end
    end end
  end
  return b
end
if GROUND then
  W.unknown_buildings = 0
  for _, b in real_ipairs(GROUND.buildings) do
    if b.kind ~= 'Wagon' then
      if rawget(df.building_type, b.kind) ~= nil then
        local made = W.building(b.kind, b.x1, b.y1, b.x2, b.y2, b.z, {built_ = true})
        made.sub = b.sub
      else
        W.unknown_buildings = W.unknown_buildings + 1
      end
    end
  end
  local impassable = df.tile_building_occ.Impassable
  for _, b in real_ipairs(W.buildings) do
    local solid = b.kind_ == 'Floodgate' or b.kind_ == 'Statue'
    local occ = solid and impassable or df.tile_building_occ.Passable
    if b.kind_ == 'Floodgate' then b.gate_flags.closed = true end
    for x = math.max(0, b.x1), math.min(X - 1, b.x2) do
      for y = math.max(0, b.y1), math.min(Y - 1, b.y2) do
        local t = own(x, y, b.z)
        if t.bocc ~= impassable then t.bocc = occ end
      end
    end
  end
end

-- quickfort: what it takes and refuses --------------------------------------------------------------------
local DIG = {d = 'Default', h = 'Channel', u = 'UpStair', j = 'DownStair', i = 'UpDownStair', r = 'Ramp'}
local BUILD = {x = 'Floodgate', Tl = 'Trap', H = 'Hatch', d = 'Door', D = 'TradeDepot', l = 'Well', p = 'FarmPlot', Cw = 'Construction', Cf = 'Construction', CF = 'Construction', Cr = 'Construction',
               Cu = 'Construction', Cd = 'Construction', Cx = 'Construction', W = 'GrateWall', G = 'GrateFloor', n = 'Coffin', b = 'Bed', c = 'Chair', t = 'Table', s = 'Statue', h = 'Box', f = 'Cabinet', Mw = 'WaterWheel',
               Mg = 'GearAssembly', Mv = 'AxleVertical', Mh = 'AxleHorizontal', Msu = 'ScrewPump', Mm = 'Windmill', S = 'Slab', B = 'BarsVertical', gw = 'Bridge', ga = 'Bridge', gd = 'Bridge', gs = 'Bridge', gx = 'Bridge'}
local OPENOK = {Well = true, Hatch = true, Bridge = true, Construction = true, GrateFloor = true, WaterWheel = true, ScrewPump = true, Windmill = true, AxleVertical = true, AxleHorizontal = true, GearAssembly = true}
local function cells(text)
  local w, h = text:match('%((%d+)x(%d+)%)')
  local key = text:match('^([%a~]+)')
  return key, tonumber(w) or 1, tonumber(h) or 1
end
local quickfort = {}
function quickfort.apply_blueprint(p)
  local S = setmetatable({}, {__index = function(t, k) local v = {value = 0} rawset(t, k, v) return v end})
  for _, k in real_ipairs{'dig_designated', 'build_designated', 'place_designated', 'zone_designated', 'out_of_bounds', 'invalid_keys', 'dig_invalid_tiles'} do local _ = S[k] end
  for dz, g in pairs(p.data) do for dy, row in pairs(g) do for dx, text in pairs(row) do
    local key, w, h = cells(text)
    local x0, y0, z = dx + p.pos.x, dy + p.pos.y, dz + p.pos.z
    if p.mode == 'dig' then
      if not key then S.invalid_keys.value = S.invalid_keys.value + 1 end
      for x = x0, x0 + w - 1 do for y = y0, y0 + h - 1 do
        local t = peek(x, y, z)
        if not t or x < 1 or y < 1 or x > X - 2 or y > Y - 2 then S.out_of_bounds.value = S.out_of_bounds.value + 1
        else
          local ok
          if p.command == 'undo' then ok = true
          elseif key == 's' or key == 'e' or key == 'F' then ok = t.mat ~= 'SOIL' and (t.shape == 'WALL' or t.shape == 'FLOOR') and t.mat ~= 'TREE'
          elseif t.mat == 'CONSTRUCTION' then ok = false
          elseif key == 'd' or key == 'u' or key == 'r' then ok = t.shape == 'WALL' and t.mat ~= 'TREE' or t.shape == 'FORTIFICATION'
          elseif key == 'j' or key == 'h' then ok = t.shape == 'WALL' and t.mat ~= 'TREE' or t.shape == 'FLOOR' or t.shape == 'RAMP' or t.shape == 'PEBBLES'
          elseif key == 'i' then ok = t.shape == 'WALL' and t.mat ~= 'TREE' or t.shape == 'STAIR_UP'
          else S.invalid_keys.value = S.invalid_keys.value + 1 end
          if ok then
            S.dig_designated.value = S.dig_designated.value + 1
            if not p.dry_run then
              local o = own(x, y, z, true)
              if p.command == 'undo' then o.dig, o.smooth = nil, nil
              elseif key == 's' or key == 'e' or key == 'F' then o.smooth = 1
              else o.dig, o.digkey = df.tile_dig_designation[DIG[key]], key end
            end
          else S.dig_invalid_tiles.value = S.dig_invalid_tiles.value + 1 end
        end
      end end
    else
      local kind = p.mode == 'build' and (BUILD[key] or (key and key:match('^T') and 'Trap') or (key and key:match('^e') and 'Furnace') or (key and key:match('^g') and 'Bridge') or (key and key:match('^w') and 'Workshop')) or p.mode == 'place' and 'Stockpile' or 'Civzone'
      if w == 1 and h == 1 and p.mode == 'build' then if kind == 'Workshop' or kind == 'Furnace' then w, h = 3, 3 elseif kind == 'TradeDepot' then w, h = 5, 5 end end
      local bad = false
      if w * h > 1 and p.mode == 'build' and not text:find('%(') then x0, y0 = x0 - w // 2, y0 - h // 2 end
      for x = x0, x0 + w - 1 do for y = y0, y0 + h - 1 do
        local t = peek(x, y, z)
        if not t then bad = true S.out_of_bounds.value = S.out_of_bounds.value + 1
        elseif p.mode ~= 'zone' and (t.bocc or 0) ~= 0 then bad = true
        elseif p.mode == 'build' and not (WALK[t.shape] or OPENOK[kind] and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP')) then bad = true
        elseif p.mode == 'build' and (t.water or 0) > 1 and kind ~= 'Bridge' and kind ~= 'WaterWheel' and kind ~= 'Well' and kind ~= 'Construction' then bad = true
        elseif p.mode == 'build' and kind == 'FarmPlot' and t.mat ~= 'SOIL' and not t.mat:find('GRASS') and not t.mud then bad = true
        elseif p.mode == 'place' and not WALK[t.shape] then bad = true end
      end end
      if not bad then
        local k = p.mode .. '_designated'
        S[k].value = S[k].value + 1
        if not p.dry_run then
          table.insert(W.placed, {mode = p.mode, kind = kind, text = text, x = x0, y = y0, z = z, w = w, h = h})
          local b = W.building(kind, x0, y0, x0 + w - 1, y0 + h - 1, z, {text_ = text, built_ = p.mode ~= 'build'})
          if p.mode == 'place' and key then
            for letter in key:gmatch('.') do
              local flag = PILE_KEYS[letter]
              if flag then b.settings.flags[flag] = true end
            end
          end
          if kind == 'Trap' then b.trap_type = key == 'Tl' and 0 or 5 end
          if p.mode == 'zone' and kind == 'Civzone' and (key == 'h' or key == 'm') then
            b.type = df.civzone_type[key == 'h' and 'DiningHall' or 'MeetingHall']
            b.assigned_unit_id = -1
          end
          local nm = text:match('name="?([^"}]*)"?')
          if nm then b.name = nm end
        end
      end
    end
  end end end
  return S
end

-- everything else -----------------------------------------------------------------------------------------
function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
function pos2xyz(p) if p then return p.x, p.y, p.z end end
function same_xyz(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
function qerror(e) error(e, 0) end
function printall() end
function copyall(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
function print(...) W.log[#W.log + 1] = table.concat({tostring((...))}, ' ') end
function dfhack.print(s) W.log[#W.log + 1] = tostring(s) end
dfhack.println, dfhack.printerr = dfhack.print, dfhack.print
W.put_n = {}                 -- (0.120 p2b: a freed table's address was given to the next one saved, and the old record read for it)
dfhack.persistent = strictly({getSiteData = function(k, d) local v = W.persist[k] if v == nil then return d end return v end, saveSiteData = function(k, v) W.persist[k] = v; W.put_n[k] = (W.put_n[k] or 0) + 1 end,
  getSiteDataString = function(k) return W.persist[k] and tostring(W.persist[k]) .. '#' .. (W.put_n[k] or 0) end, saveSiteDataString = function(k, v) W.persist[k] = v end, deleteSiteData = function(k) W.persist[k] = nil end,
  getWorldData = function(k, d) return d end, saveWorldData = function() end}, 'dfhack.persistent')
W.timers = {}
function dfhack.timeout(n, unit, f) W.ids = W.ids + 1; W.timers[#W.timers + 1] = {at = W.now + (unit == 'ticks' and n or unit == 'days' and n * 1200 or 1), f = f, id = W.ids} return W.ids end
function dfhack.timeout_active(id, f) for i, t in real_ipairs(W.timers) do if t.id == id then if f == nil then return t.f end t.f = f return end end end
function dfhack.curry(f, ...) local a = {...} return function(...) return f(table.unpack(a), ...) end end
dfhack.safecall = pcall
function dfhack.isMapLoaded() return true end
dfhack.isWorldLoaded, dfhack.isSiteLoaded = dfhack.isMapLoaded, dfhack.isMapLoaded
dfhack.onStateChange = {}
dfhack.internal = {scripts = {}}
function dfhack.df2utf(s) return s end
dfhack.utf2df, dfhack.df2console, dfhack.lowerCp437, dfhack.toSearchNormalized = dfhack.df2utf, dfhack.df2utf, string.lower, string.lower
dfhack.filesystem = {mtime = function() return 1 end, mkdir = function() end, mkdir_recursive = function() end, exists = function() return false end, isfile = function() return false end, isdir = function() return false end}
function dfhack.getDFPath() return '/tmp/no-df-here' end
dfhack.getHackPath, dfhack.getSavePath = dfhack.getDFPath, dfhack.getDFPath
function dfhack.getDFHackVersion() return '53.17-r1' end
function dfhack.getDFVersion() return 'v0.53.17' end
function dfhack.getOSType() return 'windows' end
function dfhack.getTickCount() return W.steps // (PER_S // 1000) end
dfhack.world = {isFortressMode = function() return true end, getCurrentSite = function() return {id = 1, name = {}, pos = {x = 5, y = 5}, buildings = vec{}} end, ReadPauseState = function() return true end, SetPauseState = function() end,
  ReadCurrentTick = function() return df.global.cur_year_tick end, ReadCurrentYear = function() return df.global.cur_year end}
dfhack.translation = {translateName = function() return 'Madeup' end}
dfhack.TranslateName = function() return 'Madeup' end
dfhack.with_suspend = function(f, ...) return f(...) end
dfhack.gui = strictly({showAnnouncement = function() end, getCurFocus = function() return {'dwarfmode/Default'} end, getDFViewscreen = function() return {} end, getCurViewscreen = function() return {} end,
  matchFocusString = function() return false end, getSelectedBuilding = function() end}, 'dfhack.gui')
local Gates = assert(load(GATE_FIXTURE, '@tests/embark_gates.lua'))(W, own, false_all)
CR_OK = 0
function dfhack.run_command_silent(c, a, flag, id, mode)
  W.ran = W.ran or {}
  W.ran[#W.ran + 1] = c
  if c == 'lever' and a == 'pull' then
    if flag == '--id' and mode == '--instant' then return Gates.pull_instant(id) end
    return 'queued lever pulls are unavailable in Embark', 1
  end
  if c == 'dig-now' and a then local x, y, z = a:match('(%d+),(%d+),(%d+)') W.dig(tonumber(x), tonumber(y), tonumber(z)) end
  return '', CR_OK
end
dfhack.run_command = dfhack.run_command_silent
dfhack.run_script = function() end
dfhack.job = strictly({getWorker = function() end, removeJob = Gates.remove_job, removeWorker = function() return true end, getName = function() return 'job' end,
  linkIntoWorld = Gates.start_link_job, attachJobItem = Gates.attach_link_part, addGeneralRef = Gates.add_link_ref, checkBuildingsNow = function() end,
  checkDesignationsNow = function() end, getHolder = Gates.link_holder, listNewlyCreated = function() end}, 'dfhack.job')
dfhack.items = strictly({getPosition = function(i) return i.pos.x, i.pos.y, i.pos.z end, getHolderUnit = function() end,
  getOwner = function() end, getContainer = function() end, getHolderBuilding = function(i) return i.building_ end, getGeneralRef = Gates.get_general_ref,
  getDescription = function() return 'thing' end, getContainedItems = function() return {} end, getValue = function() return 1 end, moveToGround = function() end}, 'dfhack.items')
dfhack.constructions = strictly({findAtTile = function(a, b, c) local t = peek(xyz(a, b, c)) return t and t.mat == 'CONSTRUCTION' and {} or nil end, designateRemove = function() return true end, designateNew = function() return true end}, 'dfhack.constructions')
dfhack.designations = strictly({markPlant = function(p) p.marked_ = true W.felled = (W.felled or 0) + 1 return true end, unmarkPlant = function(p) p.marked_ = nil return true end, canMarkPlant = function(p) return not p.marked_ end, canUnmarkPlant = function(p) return p.marked_ end, isPlantMarked = function(p) return p.marked_ == true end}, 'dfhack.designations')
dfhack.burrows = strictly({isAssignedTile = function() return false end, findByName = function() end, isAssignedUnit = function() return false end, setAssignedTile = function() end, setAssignedUnit = function() end, listBlocks = function() return {} end, clearTiles = function() end, clearUnits = function() end,
  isAssignedBlockTile = function() return false end, setAssignedBlockTile = function() end}, 'dfhack.burrows')
-- stone, soil, ore, sand
local function inorg(id, f) local r = {id = id, flags = setmetatable(f or {}, {__index = function() return false end}), metal_ore = {mat_index = vec(f and f.METAL_ORE and {4} or {}), probability = vec(f and f.METAL_ORE and {100} or {})},
  thread_metal = {mat_index = vec{}}, economic_uses = vec{}, environment = {}, environment_spec = {mat_index = vec{}},
  material = {id = id, flags = setmetatable({IS_STONE = not (f and f.SOIL_ANY) or nil, ITEMS_HARD = true}, {__index = function() return false end}), state_name = {Solid = id:lower()}, state_adj = {Solid = id:lower()}, reaction_class = vec{}, reaction_product = {id = vec{}}, heat = {melting_point = 11000}, solid_density = 2600, strength = {}, prefix = ''}}
  return r end
if GROUND then
  W.sandy = GROUND.sand
else
  W.sandy = MAP == 'brook_sand' or MAP == 'winter' or MAP == 'shore' or MAP == 'dunes'
end
local RAWS = vec{inorg(W.sandy and 'SAND_TAN' or 'CLAY_LOAM', {SOIL = true, SOIL_ANY = true, SOIL_SAND = W.sandy or nil, AQUIFER = true}), inorg(MAP == 'volcano' and 'BASALT' or 'DIORITE', {IGNEOUS_EXTRUSIVE = MAP == 'volcano' or nil}), inorg('OBSIDIAN', {LAVA = true}), inorg('HEMATITE', {METAL_ORE = true}), inorg('IRON', {})}
local function minfo(t, i) if type(t) == 'table' then t, i = t.mat_type or 0, t.mat_index or 1 end
  local r = t == 0 and i and i >= 0 and i < 5 and RAWS[i] or nil
  if not r then return nil end
  return {type = t, index = i, mode = 'inorganic', inorganic = r, material = r.material, getToken = function() return 'INORGANIC:' .. r.id end, toString = function() return r.id:lower() end, matches = function() return true end} end
dfhack.matinfo = strictly({decode = minfo, find = function(s) if s == 'MUD' then return {type = 12, index = -1} end for i = 0, 4 do if 'INORGANIC:' .. RAWS[i].id == s or RAWS[i].id == s then return minfo(0, i) end end end, matches = function() return false end}, 'dfhack.matinfo')

-- the seven --------------------------------------------------------------------------------------------------
local units = {}
local NONE = setmetatable({}, {__index = function() return false end})
for i = 1, 7 do
  units[i] = {id = i, race = 1, caste = 0, civ_id = 1, profession = 0, hist_figure_id = -1, pos = {x = 0, y = 0, z = 0}, flags1 = false_all(), flags2 = false_all(), flags3 = false_all(), flags4 = false_all(), job = {current_job = nil, hunt_target = nil},
    status = {labors = setmetatable({}, {__index = function() return true end}), current_soul = nil, misc_traits = vec{}}, military = {squad_id = -1, squad_position = -1}, inventory = vec{}, burrows = vec{}, relationship_ids = setmetatable({}, {__index = function() return -1 end}),
    counters = setmetatable({}, {__index = function() return 0 end}), counters2 = setmetatable({}, {__index = function() return 0 end}), general_refs = vec{}, specific_refs = vec{}, owned_buildings = vec{}, name = {}, sex = 1, birth_year = 60, enemy = {}, body = {wounds = vec{}, blood_count = 5000, blood_max = 5000},
    mood = -1, path = {path = {x = vec{}, y = vec{}, z = vec{}}}, idle_area = {x = 0, y = 0, z = 0},
    syndromes = {active = vec{}}, training_level = 9, meeting = {}, health = nil}
end
W.units = units
local yes, no = function() return true end, function() return false end
dfhack.units = strictly({getCitizens = function() return units end, getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end, getReadableName = function(u) return 'dwarf ' .. u.id end, getName = function() return {} end, getVisibleName = function() return {} end,
  isCitizen = yes, isResident = no, isOwnGroup = yes, isOwnCiv = yes, isOwnRace = yes, isAlive = yes, isDead = no, isActive = yes, isSane = yes, isAdult = yes, isChild = no, isBaby = no, isPet = no, isTame = no, isVisitor = no, isMerchant = no, isForest = no, isDiplomat = no, isInvader = no, isDanger = no, isGreatDanger = no, isUndead = no,
  isBloodsucker = no, isKilled = no, isAnimal = no, isFortControlled = yes, isHidden = no, isOpposedToLife = no, isAgitated = no, isDemon = no, isMegabeast = no, isSemiMegabeast = no, isTitan = no, isForgottenBeast = no, isNightCreature = no, isInsane = no, isCrazed = no, isWar = no, isHunter = no, isUnderworld = no, isGrazer = no, isGeldable = no, isMale = yes, isFemale = no,
  getStressCategory = function() return 3 end, getProfessionName = function() return 'Peasant' end, getProfession = function() return 0 end, getNominalSkill = function() return 0 end, getEffectiveSkill = function() return 0 end, getAge = function() return 40 end, getNoblePositions = function() end, computeMovementSpeed = function() return 900 end,
  getSpecificRef = function() end, getGeneralRef = function() end, getSquadName = function() return '' end, getUnitByNobleRole = function() end, getUnitsByNobleRole = function() return {} end, getContainer = function() end, getOuterContainerRef = function() return {} end, isJobAvailable = yes}, 'dfhack.units')

function W.prepare_hall_crew()
  if W.hall_labors_ready then return end
  -- The drawing bench has three miners. Give the other citizens a finite labour list the crew can save and restore.
  for i, u in real_ipairs(units) do
    local labors = {}
    for _, name in real_ipairs(NAMES.unit_labor) do
      if name ~= 'NONE' then
        labors[#labors + 1] = (name ~= 'MINE' or i <= 3) and u.status.labors[df.unit_labor[name]] == true
      end
    end
    u.status.labors = vec(labors)
  end
  -- The fixture has no labour details. The crew must restore the labours it saved.
  dfhack.units.setAutomaticProfessions = function(u)
    for l in ipairs(u.status.labors) do u.status.labors[l] = false end
  end
  W.hall_labors_ready = true
end

local PLANTS = {}
W.plants_at = {}
for y = 1, Y - 2 do for x = 1, X - 2 do if col(x, y).top == 'tree' then
  local p = {pos = {x = x, y = y, z = col(x, y).h}, material = 0, type = 0, flags = false_all(), tree_info = {}, grow_counter = 400000, hitpoints = 1000, damage_flags = false_all(), update_order = 0}
  PLANTS[#PLANTS + 1], W.plants_at[y * X + x] = p, p end end end
W.trees = #PLANTS
W.gfeat = {[0] = {_t = 'feature_init_subterranean_from_layerst', start_depth = 0, flags = {Discovered = false}}, [1] = {_t = 'feature_init_subterranean_from_layerst', start_depth = 1, flags = {Discovered = false}}, [2] = {_t = 'feature_init_magma_core_from_layerst', start_depth = 3, flags = {Discovered = false}}}
if GROUND then
  W.gfeat[3] = W.gfeat[2]
  W.gfeat[2] = {_t = 'feature_init_subterranean_from_layerst', start_depth = 2, flags = {Discovered = false}}
end
W.pipe_feature = {_t = 'feature_init_volcanost', start_depth = -1, flags = {Discovered = false}}
local FT = {feature_init_subterranean_from_layerst = 'subterranean_from_layer', feature_init_magma_core_from_layerst = 'magma_core_from_layer', feature_init_volcanost = 'volcano'}
for _, f in pairs(W.gfeat) do f.getType = function() return df.feature_type[FT[f._t]] end end
W.pipe_feature.getType = function() return df.feature_type.volcano end

local empties = setmetatable({}, {__index = function(t, k) local v = vec{} rawset(t, k, v) return v end})
local WHICH = {ANY_ZONE = 'Civzone', TRADE_DEPOT = 'TradeDepot', WELL = 'Well', TRAP = 'Trap', STOCKPILE = 'Stockpile', BED = 'Bed', FLOODGATE = 'Floodgate', BRIDGE = 'Bridge', FARM_PLOT = 'FarmPlot', DOOR = 'Door', HATCH = 'Hatch', WAGON = 'Wagon'}
local map_blocks
local map_features, global_indices, local_indices, feature_xy = {}, {}, {}, {}
for i = 0, GROUND and 3 or 2 do
  map_features[i + 1], global_indices[i + 1], local_indices[i + 1], feature_xy[i + 1] = W.gfeat[i], i, -1, 5
end
local world = {reindex_pathfinding = false,
  cur_savegame = {save_dir = 'madeup', map_header = {}}, world_data = {name = {}, active_site = vec{{id = 1, pos = {x = 5, y = 5}}}, region_details = vec{}, geo_biomes = vec{}, world_width = 33, world_height = 33, regions = vec{{evil = MAP == 'evil', good = false, type = 0, plants = vec{}}}},
  items = {all = vec{}, other = setmetatable({}, getmetatable(empties))}, units = {active = vec(units), all = vec(units), other = empties}, plants = {all = vec(PLANTS), tree_dry = vec{}, tree_wet = vec{}, shrub_dry = vec{}, shrub_wet = vec{}},
  jobs = {list = {next = nil}, postings = vec{}}, raws = {inorganics = {all = RAWS}, plants = {all = vec{}}, creatures = {all = vec{}}, itemdefs = {all = vec{}}, reactions = {reactions = vec{}}, buildings = {all = vec{}}},
  map = {x_count = X, y_count = Y, z_count = Z, x_count_block = X // 16, y_count_block = Y // 16, z_count_block = Z, region_x = 0, region_y = 0, region_z = 100},
  features = {map_features = vec(map_features), feature_global_idx = vec(global_indices), feature_local_idx = vec(local_indices),
    feature_x = vec(feature_xy), feature_y = vec(feature_xy)},
  status = {announcements = vec{}, reports = vec{}, popups = vec{}}, manager_orders = {all = vec{}}, activities = {all = vec{}}, squads = {all = vec{}}, artifacts = {all = vec{}}, incidents = {all = vec{}}, entities = {all = vec{}}, projectiles = {all = vec{}}, vermin = {all = vec{}, colonies = vec{}},
  nemesis = {all = vec{}}, armies = {all = vec{}}, army_controllers = {all = vec{}}, constructions = vec{}, crimes = {all = vec{}}, engravings = vec{}, event = {dirty_waters = vec{}}, veg_layers = nil}
local ZONE_TYPES = {ZONE_DINING_HALL = df.civzone_type.DiningHall, ZONE_MEETING_HALL = df.civzone_type.MeetingHall}
world.buildings = setmetatable({}, {__index = function(_, k) if k == 'all' then return vec(W.buildings) end
  if k == 'other' then return setmetatable({}, {__index = function(_, n)
    local o, zone_type = {}, ZONE_TYPES[n]
    for _, b in real_ipairs(W.buildings) do
      if WHICH[n] == b.kind_ or (zone_type and b.kind_ == 'Civzone' and zone_type == b.type) then o[#o + 1] = b end
    end
    return vec(o)
  end}) end end})
setmetatable(world.map, {__index = function(_, k) if k == 'map_blocks' then if not map_blocks then local l = {} for z = 0, Z - 1 do for by = 0, Y // 16 - 1 do for bx = 0, X // 16 - 1 do l[#l + 1] = block(bx, by, z) end end end map_blocks = vec(l) end return map_blocks end error('EMBARK: no world.map.' .. tostring(k), 2) end})
df.global = strictly({cur_year = 100, cur_year_tick = 30000, cur_season = 0, cur_season_tick = 3000, pause_state = true, gamemode = 0, gametype = 0, flows = vec{}, window_x = 0, window_y = 0, window_z = 60, current_weather = grid(function() return 0 end), cur_rain = vec{}, cur_snow = vec{}, building_next_id = 1, job_next_id = 1,
  world = strictly(world, 'df.global.world'), plotinfo = strictly({civ_id = 1, group_id = 1, race_id = 1, site_id = 1, economic_stone = setmetatable({}, {__index = function() return false end, __len = function() return 5 end}), main = {fortress_entity = {id = 1, squads = vec{}, positions = {own = vec{}, assignments = vec{}}, assignments_by_type = {}, name = {}, resources = {}, histfig_ids = vec{}, entity_links = vec{}, relations = {}}, autosave_request = false, custom_difficulty = {}},
    invasions = {list = vec{}, next_id = 1},
    burrows = {list = vec{}, next_id = 1}, alerts = {routines = vec{}, list = vec{}, civ_alert_idx = 0}, labor_info = {work_details = vec{}, flags = {}}, hauling = {routes = vec{}, stops = vec{}, vehicles = vec{}}, waypoints = {points = vec{}}, nobles = {}, caravans = vec{}, dipscript_info = vec{}, kitchen = {item_types = vec{}, item_subtypes = vec{}, mat_types = vec{}, mat_indices = vec{}, exc_types = vec{}}, tasks = {wealth = {}}, map_edge = {surface_x = vec{}, surface_y = vec{}, surface_z = vec{}, layer_x = {}}, equipment = {}, training = {training_assignments = vec{}}, farm_crops = vec{}, farm_seasons = {}}, 'df.global.plotinfo'),
  d_init = {}, enabler = {fps = 100, calculated_fps = 100, gfps = 30}, game = {main_interface = {}, debug = {}}, standing_orders_gather_wood = 1, standing_orders_auto_loom = 1}, 'df.global')
df.geo = nil
local function finder(list) return function(id) for _, b in real_ipairs(list()) do if b.id == id then return b end end end end
local CLASS = {building = finder(function() return W.buildings end), unit = finder(function() return units end), item = finder(function() return W.items end)}
local GEO = {layers = vec{{type = df.geo_layer_type.SOIL, mat_index = 0, top_height = 0, bottom_height = -3, vein_mat = vec{}, vein_nested_in = vec{}, vein_type = vec{}, vein_unk_38 = vec{}}, {type = df.geo_layer_type.IGNEOUS_INTRUSIVE, mat_index = 1, top_height = -4, bottom_height = -80, vein_mat = vec{3}, vein_nested_in = vec{-1}, vein_type = vec{0}, vein_unk_38 = vec{}}}}
CLASS.world_geo_biome = function() return GEO end
setmetatable(df, {__index = function(t, k)
  local c = {_name = k, is_instance = function(a, o) if o == nil then o = a end return type(o) == 'table' and rawget(o, '_t') == k end, find = CLASS[k] or function() end, new = function() return {} end}
  rawset(t, k, c) return c end})

Gates.install_inventory()

-- the scripts, as DFHack loads them: once, each in its own environment -------------------------------------
local loaded = {quickfort = quickfort, ['repeat-util'] = {scheduleEvery = function() end, cancel = function() end}}
function dfhack.findScript(n) local p = DIR .. '/' .. n .. '.lua' local f = io.open(p) if f then f:close() return p end end
function reqscript(n)
  if loaded[n] then return loaded[n] end
  local p = dfhack.findScript(n)
  if not p then error('EMBARK: no script ' .. n, 2) end
  local env = setmetatable({dfhack_flags = {module = true, enable = false}, moduleMode = true}, {__index = _G})
  loaded[n] = env
  dfhack.internal.scripts[p] = {env = env, mtime = 1}
  local f, e = loadfile(p, 't', env)
  if not f then loaded[n] = nil error(e, 0) end
  local ok, e2 = real_pcall(f)
  if not ok then loaded[n] = nil note(e2) error(e2, 0) end
  return env
end
dfhack.reqscript = reqscript
dfhack.script_environment = reqscript
W.loaded = loaded
local PLUG = {['plugins.buildingplan'] = {isPlannedBuilding = function(b) return not b.built_ end, isEnabled = yes, isPlannableBuilding = yes, addPlannedBuilding = function() return true end, scheduleCycle = function() end, doCycle = function() end, getGlobalSettings = function() return {} end, setSetting = function() end, isPlanModeEnabled = yes},
  json = {encode = function() return '{}' end, decode = function() return {} end}, utils = {insert_sorted = function(v, x) v:insert('#', x) end, invert = function(t) local o = {} for k, v in pairs(t) do o[v] = k end return o end, getval = function(v) return v end, clone = function(t) return copyall(t) end},
  ['plugins.stockpiles'] = {import_settings = function(name, opts)
    real_pcall(function()
      if type(name) ~= 'string' or type(opts) ~= 'table' then return end
      local cat = name:match('^cat_([%w_]+)$') or name:match('/cat_([%w_]+)$')
      local flag = cat == 'weapons' and 'weapons_trapcomps' or cat
      if not flag or not PILE_FLAGS[flag] then return end
      local b, mode = df.building.find(opts.id), opts.mode
      if not b or b.kind_ ~= 'Stockpile' then return end
      if mode ~= nil and mode ~= 'set' and mode ~= 'enable' and mode ~= 'disable' then return end
      local flags = b.settings.flags
      if mode == nil or mode == 'set' then for k in pairs(PILE_FLAGS) do flags[k] = false end end
      flags[flag] = mode ~= 'disable'
    end)
  end, export_settings = function() end},
  -- nil means the plugin cannot tell, so the overseer checks the map. True would hide a blocked road.
  ['plugins.pathable'] = {getDepotAccessibleByWagons = function() return nil end},
  gui = {}, ['dfhack.buildings'] = {getFiltersByType = function() return {{}} end}, ['repeat-util'] = loaded['repeat-util']}
function require(n) if PLUG[n] then return PLUG[n] end error('EMBARK: no module ' .. n, 2) end
dfhack.with_temp_object = function(o, f) return f(o) end

-- the dwarves' day ------------------------------------------------------------------------------------------
local SHAPE = {d = 'FLOOR', h = 'EMPTY', u = 'STAIR_UP', j = 'STAIR_DOWN', i = 'STAIR_UPDOWN', r = 'RAMP'}
function W.dig(x, y, z, key)
  local t = own(x, y, z)
  key = key or 'd'
  local s = SHAPE[key]
  if key == 'i' and t.shape == 'STAIR_UP' then s = 'STAIR_UPDOWN' end
  t.dig, t.digkey, t.hidden, t.special, t.aq_was = nil, nil, nil, nil, t.aq
  W.set(x, y, z, s, s == 'EMPTY' and {mat = 'AIR'} or nil)
  if key == 'h' then
    local u = peek(x, y, z - 1)
    if u and u.shape == 'WALL' then W.set(x, y, z - 1, 'RAMP', {hidden = false, outside = t.outside, sub = t.sub}) end
    u = peek(x, y, z - 1)
    if u and u.shape == 'RAMP' then W.set(x, y, z, 'RAMP_TOP', {mat = 'AIR'}) end      -- (as the game: open space over a ramp is its top)
    if t.outside then t.light = true end
  end
  for _, d in real_ipairs(STEP) do local n = peek(x + d[1], y + d[2], z) if n and n.hidden then own(x + d[1], y + d[2], z, true).hidden = false end end
  W.dug = (W.dug or 0) + 1
end
function W.marked()
  local o = {}
  for _, t in pairs(W.idx) do if (t.dig or 0) ~= 0 then o[#o + 1] = t end end
  table.sort(o, function(a, b) if a.z ~= b.z then return a.z > b.z end if a.y ~= b.y then return a.y < b.y end return a.x < b.x end)
  return o
end
function W.home() local u = units[1].pos return W.group(u.x, u.y, u.z) end
local function reachable_digs(list, group)
  local function mine(x, y, z) return walkable(x, y, z) and W.group(x, y, z) == group end
  local todo = {}
  for _, t in real_ipairs(list) do
    local x, y, z = t.x, t.y, t.z
    local ok = false
    for _, d in real_ipairs(STEP) do if mine(x + d[1], y + d[2], z) then ok = true break end end
    if not ok and mine(x, y, z) then ok = true end
    local up, dn = peek(x, y, z + 1), peek(x, y, z - 1)
    if not ok and (t.digkey == 'u' or t.digkey == 'i') and up and (up.shape == 'STAIR_DOWN' or up.shape == 'STAIR_UPDOWN') and mine(x, y, z + 1) then ok = true end
    if not ok and (t.digkey == 'j' or t.digkey == 'i') and dn and (dn.shape == 'STAIR_UP' or dn.shape == 'STAIR_UPDOWN') and mine(x, y, z - 1) then ok = true end
    if ok and not t.warm_stop then todo[#todo + 1] = t end
  end
  return todo
end

local function passage_digs(passage, open_passage, home)
  local list = {}
  -- The plug at index 1 is only worked after the real open action marks it.
  for i = open_passage and 1 or 2, open_passage and 1 or #passage do
    local p = passage[i]
    local t = p and peek(p.x, p.y, p.z)
    if t and (t.dig or 0) ~= 0 then list[#list + 1] = t end
  end
  if #list == 0 then return {}, home end
  local tried = {[home] = true, [0] = true}
  for _, u in real_ipairs(units) do
    local p = u.pos
    local group = W.group(p.x, p.y, p.z)
    if not tried[group] then
      tried[group] = true
      local todo = reachable_digs(list, group)
      if #todo > 0 then return todo, group end
    end
  end
  return {}, home
end

function W.work(only_dig, passage, open_passage)
  local dug = 0
  for _ = 1, 200 do
    local g = W.home()
    local todo = reachable_digs(W.marked(), g)
    -- The raised depot bridge can leave another occupied group beside the marks.
    if #todo == 0 and passage then todo, g = passage_digs(passage, open_passage, g) end
    if #todo == 0 then break end
    -- a dug tile joins the dwarves' area; the whole land is walked again only where that is not all (a hole, another area met)
    local keep, whole = W.groups, false
    for _, t in real_ipairs(todo) do
      local x, y, z = t.x, t.y, t.z
      if t.digkey == 'h' then whole = true end
      W.dig(x, y, z, t.digkey); dug = dug + 1
      if keep and not whole then
        for c = z - 1, z + 1 do for b = y - 1, y + 1 do for a = x - 1, x + 1 do
          local n = keep[(c * Y + b) * X + a]
          if n and n ~= g then whole = true end
        end end end
        if not whole and walkable(x, y, z) and not keep[(z * Y + y) * X + x] then W.flood(x, y, z, g, keep) end
        -- (a stair cut later at its foot or head joins what was flooded before it stood: seen from the tile itself)
      end
    end
    W.groups = not whole and keep or nil
  end
  if not only_dig then for _, b in real_ipairs(W.buildings) do if not b.built_ then b.built_ = true
    local shut = b.kind_ == 'Floodgate' and 'Impassable' or b.kind_ == 'Construction' and 'None' or 'Passable'
    if b.kind_ == 'Floodgate' then b.gate_flags.closed = true end
    for x = b.x1, b.x2 do for y = b.y1, b.y2 do own(x, y, b.z).bocc = df.tile_building_occ[shut]
      if b.kind_ == 'Construction' then W.set(x, y, b.z, b.text_:find('^Cw') and 'WALL' or 'FLOOR', {mat = 'CONSTRUCTION'}) end end end end end end
  if not only_dig then
    for _, b in real_ipairs(W.buildings) do if #b.jobs > 0 then Gates.finish_links(b) end end
  end
  W.tick(1200)
  return dug
end
function W.tick(n)
  W.now = W.now + n
  local t = df.global.cur_year_tick + n
  df.global.cur_year, df.global.cur_year_tick = df.global.cur_year + t // 403200, t % 403200
  for _ = 1, 400 do
    local due = {}
    for i = #W.timers, 1, -1 do if W.timers[i].at <= W.now then due[#due + 1] = table.remove(W.timers, i) end end
    if #due == 0 then break end
    for _, d in real_ipairs(due) do if d.f then pcall(d.f) end end
    W.now = W.now + 1
  end
end
-- what is marked, judged by itself: not by the builder's own words
function W.danger()
  local out = {}
  local function say(t, why) out[#out + 1] = ('%s: %d,%d,%d'):format(why, t.x, t.y, t.z) end
  local marked = {}
  for _, t in pairs(W.idx) do if (t.dig or 0) ~= 0 then marked[#marked + 1] = t end end
  for _, t in real_ipairs(marked) do
    if t.aq then say(t, 'an aquifer tile') end
    if (t.water or 0) > 0 then say(t, t.magma and 'magma itself' or 'water itself') end
    if t.warm then say(t, 'warm stone') end
    if t.x < 1 or t.y < 1 or t.x > X - 2 or t.y > Y - 2 then say(t, 'the map edge') end
    for _, d in real_ipairs(STEP) do
      local n = peek(t.x + d[1], t.y + d[2], t.z)
      if n and (n.water or 0) > 0 then say(t, n.magma and 'magma beside' or 'water beside') end
      if n and n.aq then say(t, 'aquifer beside') end
      if n and n.fg and n.shape ~= 'WALL' then say(t, 'a cavern beside') end
    end
    local up, dn = peek(t.x, t.y, t.z + 1), peek(t.x, t.y, t.z - 1)
    if up and up.aq then say(t, 'aquifer above') end
    if (t.digkey == 'u' or t.digkey == 'i') and up and (up.water or 0) > 0 then say(t, 'liquid above a stair') end
    if (t.digkey == 'h' or t.digkey == 'j' or t.digkey == 'i') and dn and (dn.water or 0) > 0 then say(t, dn.magma and 'magma below a hole' or 'water below a hole') end
    if (t.digkey == 'h' or t.digkey == 'j' or t.digkey == 'i') and dn and dn.fg and dn.shape ~= 'WALL' then say(t, 'a cavern below a hole') end
  end
  table.sort(out)
  return out
end
function W.wagon(x, y)
  local z = col(x, y).h
  if not GROUND then
    W.building('Wagon', x - 1, y - 1, x + 1, y + 1, z, {built_ = true})
    for i, u in real_ipairs(units) do u.pos = {x = x - 4 + i, y = y + 3, z = col(x - 4 + i, y + 3).h} end
    return
  end
  local spots = {}
  for b = 0, Y - 1 do for a = 0, X - 1 do
    local h = col(a, b).h
    if walkable(a, b, h) then
      local dx, dy = a - x, b - y
      spots[#spots + 1] = {x = a, y = b, z = h, distance = dx * dx + dy * dy}
    end
  end end
  table.sort(spots, function(a, b)
    if a.distance ~= b.distance then return a.distance < b.distance end
    if a.y ~= b.y then return a.y < b.y end
    return a.x < b.x
  end)
  assert(#spots >= #units, 'EMBARK: fewer than seven walkable ground tiles')
  W.building('Wagon', math.max(0, x - 1), math.max(0, y - 1), math.min(X - 1, x + 1), math.min(Y - 1, y + 1), z, {built_ = true})
  for i, u in real_ipairs(units) do
    local p = spots[i]
    u.pos = {x = p.x, y = p.y, z = p.z}
  end
  df.global.window_z = z
end
function W.settle(x, y, z)            -- the seven on the walkable tiles nearest to a place inside
  local spots = {}
  for r = 0, 12 do for a = x - r, x + r do for b = y - r, y + r do
    if math.max(math.abs(a - x), math.abs(b - y)) == r and #spots < #units and walkable(a, b, z) then spots[#spots + 1] = {x = a, y = b, z = z} end
  end end end
  if #spots == #units then for i, u in real_ipairs(units) do u.pos = spots[i] end end
end
function W.people(x, y, z) for _, u in real_ipairs(units) do u.pos = {x = x, y = y, z = z} end end
return W
"""

WAGON = {"brook_sand": (72, 70), "winter": (72, 70), "volcano": (50, 100), "shore": (70, 72)}
LUA_PER_S = 15_000_000        # (a DFHack read costs far more than a read here: a "second" is a smaller bite)


def plain(v, depth=0):
    """A Lua value as Python data (functions left out)."""
    from lupa.lua53 import lua_type
    if lua_type(v) != "table":
        return None if lua_type(v) == "function" else v
    if depth > 12:
        return "..."
    d = {k: plain(x, depth + 1) for k, x in v.items()}
    if d and all(isinstance(k, int) for k in d) and sorted(d) == list(range(1, len(d) + 1)):
        return [d[k] for k in sorted(d)]
    return d


class Embark:
    def __init__(self, name: str | Path | dict, wagon=None):
        from lupa.lua53 import LuaRuntime

        packed = None
        if isinstance(name, dict):
            packed = name
        elif isinstance(name, (str, Path)) and str(name).endswith(".embark.json.gz"):
            if str(ROOT / "tools") not in sys.path:             # (tools/first_years.py takes it off the path)
                sys.path.append(str(ROOT / "tools"))
            from pack_ground import load

            packed = load(name)

        ground = None
        if packed is None:
            assert name in MAPS, name
            self.name = map_name = name
            start = WAGON.get(name, (72, 72))
        else:
            if packed["format"] != 1:
                raise ValueError("unknown packed embark format")
            x, y, z = (packed[k] for k in ("x", "y", "z"))
            planes, heights = (lzma.decompress(base64.b64decode(v[3:])) if v.startswith("xz:") else zlib.decompress(base64.b64decode(v))
                               for v in (packed["planes"], packed["ground"]))
            if len(planes) != x * y * z or len(heights) != x * y:
                raise ValueError("packed embark sizes do not match its tile data")
            self.name, map_name = packed["name"], "real"
            start = packed["wagon"]
            ground = {
                "X": x, "Y": y, "Z": z, "codes": packed["codes"], "planes": planes, "ground": heights,
                "deep": packed["deep"], "sand": packed["sand"], "buildings": packed["buildings"],
            }

        # Lupa passes bytes as raw Lua strings and uses UTF-8 for text.
        self.lua = LuaRuntime(encoding="utf-8", unpack_returned_tuples=True)
        types = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))["types"]
        enums = {k: v["v"] for k, v in types.items() if v.get("k") == "enum" and k != "tiletype"}
        gates = Path(__file__).with_name("embark_gates.lua").read_text(encoding="utf-8")
        self.W = self.lua.execute(ENGINE, self.table(enums), str(ROOT / "lua"), map_name, LUA_PER_S, None, self.table(ground), gates)
        self.big = max(1.0, self.W.X * self.W.Y / (144 * 144))         # (a real map is up to four times as wide: so is a search's time)
        self.W.wagon(*(wagon or start))
        if packed is not None and packed.get("home") and not wagon:
            self.W.settle(*packed["home"])
        self.g = self.lua.globals()

    def table(self, v):
        if isinstance(v, dict):
            return self.lua.table_from({k: self.table(x) for k, x in v.items()})
        if isinstance(v, (list, tuple)):
            return self.lua.table_from([self.table(x) for x in v])
        return v

    def mod(self, name: str):
        return self.g.reqscript(name)

    def call(self, fn, *args, seconds=60):
        """A Lua function with at most `seconds` (by instructions); its answer as Python data."""
        self.W.looped = None
        self.W.limit = self.W.steps + int(seconds * self.big * LUA_PER_S)
        t0 = self.W.steps
        try:
            r = fn(*[self.table(a) for a in args])
        finally:
            self.W.limit = 0
            self.seconds = (self.W.steps - t0) / LUA_PER_S
        return tuple(plain(x) for x in r) if isinstance(r, tuple) else plain(r)

    def act(self, action: str, /, seconds=60, **a):
        """The bridge's action as the overseer sends it, answers of the "still looking" kind followed up."""
        B = self.mod("ai-bridge")
        a["type"] = action
        return self.call(B.ACTIONS[action], a, seconds=seconds)

    def inside(self, n=4, z=None):
        """n of the seven stand on dug floor (the level nearest the first stair, or z)."""
        spots = sorted((-t.z, t.y, t.x) for t in self.W.idx.values()
                       if t.shape == "FLOOR" and t.sub is not False and not t.fg and (t.bocc or 0) == 0 and (z is None or t.z == z)
                       and self.W.group(t.x, t.y, t.z) == self.W.home())
        for u, (nz, y, x) in zip(list(self.W.units.values())[3:3 + n], spots):
            u.pos = self.lua.table_from({"x": x, "y": y, "z": -nz})
        return len(spots)

    def finish(self):
        """Every open building project counted as furnished, so that the next may start."""
        B = self.mod("ai-builder")
        d = B.load_projects()
        for p in d.list.values():
            if p.phase in ("dig", "furnish", "decorate"):
                p.phase = "done"
        B.save_projects(d)

    def work(self, days=1, *, passage=None, open_passage=False):
        return sum(self.W.work(False, passage, open_passage) for _ in range(days))

    def danger(self) -> list[str]:
        return list(self.W.danger().values())

    @property
    def errors(self) -> dict:
        return dict(self.W.errors.items())

    def placed(self, kind=None) -> list[dict]:
        return [d for d in (plain(p) for p in self.W.placed.values()) if kind is None or d["kind"] == kind]

    def look(self, z, x1=0, y1=0, x2=None, y2=None) -> str:
        """A level as text: # wall, . floor, ~ water, % magma, < > X stairs, T tree, a aquifer, * marked, B building."""
        x2 = self.W.X - 1 if x2 is None else x2
        y2 = self.W.Y - 1 if y2 is None else y2
        out = []
        for y in range(y1, y2 + 1):
            row = ""
            for x in range(x1, x2 + 1):
                t = self.W.peek(x, y, z)
                row += ("*" if (t.dig or 0) else "%" if t.magma else "~" if (t.water or 0) else "B" if (t.bocc or 0) else "a" if t.aq else "T" if t.mat == "TREE" else
                        {"WALL": "#", "FLOOR": ".", "STAIR_UP": "<", "STAIR_DOWN": ">", "STAIR_UPDOWN": "X", "RAMP": "/", "EMPTY": " "}.get(t.shape, ","))
            out.append(row)
        return "\n".join(out)
