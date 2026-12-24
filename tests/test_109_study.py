"""tools/study_save.py, study_export.lua, study_forts.py: a made-up fort with one waterfall, one pump stack,
a levered floodgate, a well and a magma forge, read by the real Lua out of strict fakes of DF's structures,
joined, drawn and explained. And the safety round it: the original untouched, refusals, the game closed.

    python tests/test_109_study.py [--keep FOLDER]      FOLDER: the example's file, pictures and report left there
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, have_lua, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "tools"))
import study_forts as F  # noqa: E402
import study_save as S  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="study-test-"))
X = Y = 48
Z = 12
TYPES = ["OpenSpace:EMPTY:AIR:NORMAL", "StoneWall:WALL:STONE:NORMAL", "StoneFloor1:FLOOR:STONE:NORMAL",
         "GrassLightFloor1:FLOOR:GRASS_LIGHT:NORMAL", "StoneStairUD:STAIR_UPDOWN:STONE:NORMAL", "RiverE:FLOOR:RIVER:NORMAL",
         "MineralWall:WALL:MINERAL:NORMAL", "StoneFloorSmooth:FLOOR:STONE:SMOOTH", "ConstructedFloor:FLOOR:CONSTRUCTION:NORMAL",
         "StoneRamp:RAMP:STONE:NORMAL", "RampTop:RAMP_TOP:AIR:NORMAL"]
OPEN, WALL, FLOOR, GRASS, STAIR, RIVER, VEIN, SMOOTH, BUILT, RAMP, RTOP = range(len(TYPES))
OUT, SUB = F.OUTSIDE | F.LIGHT, F.SUBT


class Made:
    """The example fort, tile by tile."""

    def __init__(self):
        self.t = {}
        self.b = []
        self.machines = []
        for z in range(Z):
            for y in range(Y):
                for x in range(X):
                    self.t[x, y, z] = [WALL, SUB, 0] if z < 8 else [GRASS if z == 8 else OPEN, OUT, 0]
        # a river on the ground's edge
        self.fill(0, 2, 47, 4, 7, RIVER, 7, OUT)
        self.fill(0, 2, 47, 4, 8, OPEN, 0, OUT)
        # a channel from it, a fall of three levels into a pool, a well over the pool
        self.fill(40, 5, 40, 9, 7, FLOOR, 5)
        for z in (7, 6, 5):
            self.fill(40, 10, 40, 10, z, OPEN, 3)
        self.fill(36, 9, 42, 13, 4, SMOOTH, 5)
        self.fill(36, 12, 42, 13, 5, FLOOR)
        self.fill(38, 12, 38, 12, 5, OPEN)
        self.add("Well", 38, 12, 5)
        self.add("Civzone", 36, 9, 4, 42, 13, sub="MeetingHall")
        # a cistern, a stack of three pumps, a channel with a shut floodgate on a lever
        self.fill(10, 20, 14, 22, 2, FLOOR, 7)
        self.fill(12, 20, 12, 20, 3, OPEN)
        self.fill(12, 21, 12, 23, 3, FLOOR)
        self.fill(12, 20, 12, 22, 4, FLOOR)
        self.fill(12, 21, 12, 22, 5, FLOOR)
        self.fill(12, 23, 20, 23, 5, FLOOR, 6)
        self.fill(12, 23, 12, 23, 4, OPEN)
        self.fill(12, 20, 12, 20, 5, OPEN)
        pumps = [self.add("ScrewPump", 12, 21, z, 12, 22, dir=d, machine=1)
                 for z, d in ((3, "FromNorth"), (4, "FromSouth"), (5, "FromNorth"))]
        self.set(12, 23, 3, FLOOR, 7)
        self.set(12, 20, 4, FLOOR, 7)
        gate = self.add("Floodgate", 21, 23, 5, state=["closed"])
        self.fill(21, 23, 26, 23, 5, FLOOR)
        self.fill(27, 23, 27, 23, 5, OPEN)
        self.fill(27, 23, 27, 23, 4, OPEN)
        self.fill(24, 18, 34, 28, 3, FLOOR)                  # the hall it would fall into
        self.fill(35, 23, 47, 23, 3, FLOOR)                  # and its drain, over the map's edge
        for i in range(4):
            self.add("Table", 26 + 2 * i, 20, 3)
        self.fill(12, 21, 12, 21, 6, OPEN)
        self.fill(12, 21, 12, 21, 7, OPEN)
        parts = [self.add("AxleVertical", 12, 21, z, machine=1) for z in (6, 7)]
        parts.append(self.add("Windmill", 11, 20, 9, 13, 22, machine=1))
        parts.append(self.add("GearAssembly", 12, 21, 8, machine=1))
        self.machines.append({"id": 1, "power": 40, "need": 30, "ids": pumps + parts})
        # the stair, three by three, z 2 to 8; a level with a hall, piles and shops, its own mirror image
        self.fill(22, 30, 24, 32, range(2, 9), STAIR)
        self.fill(10, 30, 21, 32, 6, FLOOR)
        self.fill(25, 30, 36, 32, 6, FLOOR)
        for x in (10, 30):
            self.fill(x, 34, x + 6, 40, 6, FLOOR)
            self.fill(x + 3, 33, x + 3, 33, 6, FLOOR)
            self.add("Door", x + 3, 33, 6)
        self.add("Workshop", 11, 35, 6, 13, 37, sub="Carpenters")
        self.add("Stockpile", 14, 38, 6, 16, 40, groups=["wood"], rows=["111", "111", "110"])
        self.add("Stockpile", 11, 39, 6, 12, 40, groups=["stone"])
        self.add("Trap", 23, 35, 6, sub="Lever", targets=[gate], name="hall water")
        self.fill(23, 33, 23, 35, 6, FLOOR)
        # a magma pipe, a channel from it under a forge
        self.fill(2, 40, 6, 44, range(0, 7), OPEN, 7 | F.MAGMA, SUB | F.FEAT_LOCAL)
        self.fill(2, 40, 6, 44, 0, FLOOR, 7 | F.MAGMA, SUB | F.FEAT_LOCAL)
        self.fill(7, 42, 10, 42, 1, FLOOR, 7 | F.MAGMA)
        self.fill(9, 41, 11, 43, 2, FLOOR)
        self.fill(10, 42, 10, 42, 2, OPEN)
        self.add("Furnace", 9, 41, 2, 11, 43, sub="MagmaSmelter")
        self.add("TradeDepot", 28, 14, 8, 32, 18)
        self.fill(30, 40, 40, 40, 9, BUILT, 0, OUT)
        self.set(20, 20, 6, VEIN)

    def set(self, x, y, z, t, l=0, s=SUB):
        self.t[x, y, z] = [t, s, l]

    def fill(self, x1, y1, x2, y2, zs, t, l=0, s=SUB):
        for z in [zs] if isinstance(zs, int) else zs:
            for y in range(y1, y2 + 1):
                for x in range(x1, x2 + 1):
                    self.set(x, y, z, t, l, s)

    def add(self, kind, x, y, z, x2=None, y2=None, **more):
        x2, y2 = x if x2 is None else x2, y if y2 is None else y2
        self.b.append({"id": len(self.b) + 100, "type": kind, "x1": x, "y1": y, "x2": x2, "y2": y2, "z": z,
                       "cx": (x + x2) // 2, "cy": (y + y2) // 2, **more})
        return self.b[-1]["id"]


# DF's structures as DFHack shows them, strict (tests/strict_fakes.py): vectors from 0, a bitfield's `whole`
LUA = r"""
local known, T = ...
-- a type the fields' list lacks: strict too, by the fields the fake itself was given
local function strict(t, f)
  local ok, r = pcall(known, t, f)
  if ok then return r end
  if not tostring(r):find('no df type') then error(r, 2) end
  return setmetatable(f, {__index = function(_, k) error(('Cannot read field %s.%s: not found.'):format(t, tostring(k)), 2) end})
end
local VEC = {}
function ipairs(t)
  if getmetatable(t) == VEC then
    return function(v, i) i = i + 1 if i < #v then return i, v[i] end end, t, -1
  end
  local i = 0
  return function() i = i + 1 if t[i] ~= nil then return i, t[i] end end
end
VEC.__len = function(v) return rawget(v, 'n') end
VEC.__index = function(v, i) error('vector index out of bounds: ' .. tostring(i), 2) end
local function vec(list)
  local v = {n = #list}
  for i, x in next, list do v[i - 1] = x end
  return setmetatable(v, VEC)
end
local function enum(names, first)
  local e = {}
  for i, n in next, names do e[i - 1 + (first or 0)] = n e[n] = i - 1 + (first or 0) end
  return e
end
local function list(py) local out = {} for i = 1, #py do out[i] = py[i] end return out end
local function split(s) local out = {} for w in s:gmatch('[^:]+') do out[#out + 1] = w end return out end

df = {global = {}}
df.tiletype = {attrs = {}}
local shapes, mats, specials = {}, {}, {}
df.tiletype_shape, df.tiletype_material, df.tiletype_special = {}, {}, {}
local names = {}
for i = 1, #T.types do
  local w = split(T.types[i])
  names[i] = w[1]
  df.tiletype.attrs[i - 1] = {shape = w[2], material = w[3], special = w[4], direction = 'NONE'}
  df.tiletype_shape[w[2]], df.tiletype_material[w[3]], df.tiletype_special[w[4]] = w[2], w[3], w[4]
end
local base = ipairs
function ipairs(t)
  if t == df.tiletype then
    local i = -1
    return function() i = i + 1 if names[i + 1] then return i, names[i + 1] end end
  end
  return base(t)
end
df.building_type = enum(list(T.building_types), 0)
df.trap_type = enum({'Lever', 'PressurePlate', 'CageTrap'})
df.workshop_type = enum({'Carpenters', 'Custom'})
df.furnace_type = enum({'Smelter', 'MagmaSmelter'})
df.civzone_type = enum({'MeetingHall'})
df.screw_pump_direction = enum({'FromNorth', 'FromEast', 'FromSouth', 'FromWest'})
df.general_ref_type = enum({'BUILDING_HOLDER', 'BUILDING_TRIGGERTARGET'})
df.building_extents_type = enum({'None', 'Stockpile'})
df.d_init_autosave = enum({'NONE', 'SEASONAL'})
df.feature_type = enum({'cave', 'volcano'})
df.layer_type = enum({'Surface', 'Cavern1'})
df.block_square_event_mineralst = {is_instance = function(_, e) return e.kind == 'mineral' end}
df.world_geo_biome = {find = function(i)
  if i == 7 then return {layers = vec({{mat_index = 0}, {mat_index = 1}})} end end}
df.historical_entity = {find = function() error('no such entity in this save') end}
df.unit = {find = function() return nil end}

local blocks = {}
for i = 1, #T.blocks do
  local s = T.blocks[i]
  local tt, des, lf = {}, {}, {}
  for x = 0, 15 do
    tt[x], des[x], lf[x] = {}, {}, {}
    for y = 0, 15 do
      local k = y * 16 + x + 1
      local w = s.d[k] | (1 << 10)          -- geolayer 1
      local d = strict('tile_designation', {})
      for name, bit in pairs({hidden = 9, light = 14, subterranean = 15, outside = 16, liquid_type = 21, water_table = 22,
                              flow_forbid = 26, liquid_static = 27, feature_local = 28, feature_global = 29,
                              water_stagnant = 30, water_salt = 31}) do rawset(d, name, (w >> bit) & 1 == 1) end
      rawset(d, 'whole', w) rawset(d, 'flow_size', w & 7) rawset(d, 'geolayer_index', 1) rawset(d, 'biome', 0)
      tt[x][y], des[x][y], lf[x][y] = s.t[k], d, {whole = 3}
    end
  end
  local rows = {}
  for r = 0, 15 do rows[r] = 0xffff end
  blocks[i] = strict('map_block', {map_pos = {x = s.x, y = s.y, z = s.z}, tiletype = tt, designation = des,
    liquid_flow = lf, flags = {}, local_feature = -1, global_feature = -1,
    block_events = vec({{kind = 'mineral', inorganic_mat = 2, tile_bitmask = {bits = rows}}, {kind = 'grass'}})})
end

local buildings = {}
local CLASS = {ScrewPump = 'building_screw_pumpst', Trap = 'building_trapst', Floodgate = 'building_floodgatest',
  Door = 'building_doorst', Well = 'building_wellst', Workshop = 'building_workshopst', Furnace = 'building_furnacest',
  Stockpile = 'building_stockpilest', Civzone = 'building_civzonest', GearAssembly = 'building_gear_assemblyst',
  AxleVertical = 'building_axle_verticalst', Windmill = 'building_windmillst', Table = 'building_tablest',
  TradeDepot = 'building_tradedepotst'}
for i = 1, #T.b do
  local r = T.b[i]
  local f = {id = r.id, x1 = r.x1, y1 = r.y1, x2 = r.x2, y2 = r.y2, z = r.z, centerx = r.cx, centery = r.cy,
             mat_type = 0, mat_index = 1, name = r.name or '', relations = vec({}), room = {}}
  local kind = r.type
  if r.machine then f.machine = {machine_id = r.machine} end
  if kind == 'ScrewPump' then f.direction, f.pump_manually, f.pump_energy = df.screw_pump_direction[r.dir], false, 100 end
  if kind == 'Floodgate' then f.gate_flags = {closed = true} end
  if kind == 'Door' then f.door_flags = {closed = true} end
  if kind == 'Well' then f.bucket_z = r.z end
  if kind == 'Workshop' then f.type, f.times_used = df.workshop_type[r.sub], 9 end
  if kind == 'Furnace' then f.type, f.times_used = df.furnace_type[r.sub], 9 end
  if kind == 'GearAssembly' then f.gear_flags = {} end
  if kind == 'Windmill' then f.orient_x, f.orient_y, f.is_working = 0, 1, 1 end
  if kind == 'Trap' then
    f.trap_type, f.state = df.trap_type[r.sub], 0
    local links = {}
    for k = 1, #r.targets do
      local id = r.targets[k]
      links[k] = {general_refs = vec({{getType = function() return 0 end, building_id = id}})}
    end
    f.linked_mechanisms = vec(links)
  end
  if kind == 'Civzone' then
    f.type, f.zone_num, f.location_id, f.assigned_unit_id = 0, 1, -1, -1
    f.assigned_units, f.spec_sub_flag = vec({}), {active = true}
  end
  if kind == 'Stockpile' then
    local g = {}
    for k = 1, #r.groups do g[r.groups[k]] = true end
    f.stockpile_number, f.settings, f.storage = 1, {flags = g}, {max_barrels = 0, max_bins = 0, max_wheelbarrows = 1}
    f.links = {give_to_pile = vec({}), take_from_pile = vec({}), give_to_workshop = vec({}), take_from_workshop = vec({})}
    f.stockpile_flag = {}
    if r.rows then
      local e, w = {}, #r.rows[1]
      for y = 1, #r.rows do for x = 1, w do e[(y - 1) * w + x - 1] = tonumber(r.rows[y]:sub(x, x)) end end
      f.room = {x = r.x1, y = r.y1, width = w, height = #r.rows, extents = e}
    end
  end
  local b = strict(CLASS[kind], f)
  rawset(b, 'getType', function() return df.building_type[kind] end)
  rawset(b, 'getBuildStage', function() return 3 end)
  rawset(b, 'getMaxBuildStage', function() return 3 end)
  buildings[i] = b
end
local machines = {}
for i = 1, #T.machines do
  local m, parts = T.machines[i], {}
  for k = 1, #m.ids do parts[k] = {building_id = m.ids[k], connections = vec({})} end
  machines[i] = {id = m.id, cur_power = m.power, min_power = m.need, components = vec(parts), flags = {active = true, frozen = false}}
end
local constructions = {}
for x = 30, 40 do constructions[#constructions + 1] = strict('construction', {pos = {x = x, y = 40, z = 9}, mat_type = 0,
  mat_index = 2, item_type = 4, flags = {}, original_tile = 0}) end

local g = df.global
g.cur_year, g.cur_year_tick, g.pause_state = 105, 5000, false
g.d_init = {feature = {autosave = 1}}
g.world = {cur_savegame = {save_dir = T.save}, map = {map_blocks = vec(blocks), x_count = 48, y_count = 48, z_count = 12, region_z = 100},
  raws = {inorganics = {all = vec({{id = 'GRANITE'}, {id = 'MARBLE'}, {id = 'HEMATITE'}})}},
  buildings = {all = vec(buildings)}, machines = {all = vec(machines)}, world_data = {name = {}},
  event = {constructions = vec(constructions), engravings = vec({{pos = {x = 37, y = 10, z = 4}, flags = {floor = true}, quality = 5}})},
  features = {map_features = vec({{getType = function() return 1 end, start_depth = 0, flags = {Discovered = true}}}),
    feature_x = vec({0}), feature_y = vec({0}), feature_local_idx = vec({-1}), feature_global_idx = vec({-1})}}
g.plotinfo = {group_id = 1, tasks = {wealth = {total = 1234, architecture = 99}, num_artifacts = 2, excavated_tiles = 777},
  burrows = {list = vec({})}, hauling = {routes = vec({})}}
local clock = 0
dfhack = {df2utf = function(s) return s end, isMapLoaded = function() return true end, DF_VERSION = 'v0.53.17', VERSION = '53.17-r1',
  getDFPath = function() return 'D:/DF-B' end, getTickCount = function() clock = clock + T.step return clock end,
  matinfo = {decode = function(_, i) return {getToken = function() return ({[1] = 'INORGANIC:MARBLE', [2] = 'INORGANIC:HEMATITE'})[i] end} end},
  translation = {translateName = function(_, english) return english and 'Watergate' or 'Kolrith' end},
  world = {isFortressMode = function() return true end, getCurrentSite = function() return {name = {}, buildings = vec({})} end},
  units = {getCitizens = function() return {{}, {}, {}} end, isAdult = function() return true end},
  maps = {getTileBiomeRgn = function() return 3, 4 end, getRegionBiome = function() return {geo_index = 7} end}}
T.G = g
"""


def lua_game(fort: Made, step=40):
    """The Lua side over the made fort; -> call(request) as study_save's Slot.call."""
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    strict = install(lua)
    t = lua.table_from
    blocks = []
    for z in range(Z - 1):                      # (the top level has no blocks: plain sky)
        for by in range(0, Y, 16):
            for bx in range(0, X, 16):
                cells = [fort.t[bx + x, by + y, z] for y in range(16) for x in range(16)]
                blocks.append(t({"x": bx, "y": by, "z": z, "t": t([c[0] for c in cells]), "d": t([c[1] | c[2] for c in cells])}))

    def table(d):
        return t({k: t(v) if isinstance(v, list) else v for k, v in d.items()})
    data = t({"types": t(TYPES), "blocks": t(blocks), "b": t([table({"targets": [], **b}) for b in fort.b]),
              "machines": t([table(m) for m in fort.machines]), "save": "AI Run study x", "step": step,
              "building_types": t(sorted({b["type"] for b in fort.b}))})
    lua.execute(LUA, strict, data)
    out = []
    g = lua.globals()
    g.print = lambda s: out.append(s)

    def plain(v):
        if hasattr(v, "keys"):
            keys = list(v.keys())
            return [plain(v[i]) for i in range(1, len(keys) + 1)] if keys and keys == list(range(1, len(keys) + 1)) \
                else {k: plain(x) for k, x in v.items()}
        return v
    js = t({"encode": lambda v, _=None: json.dumps(plain(v)),
            "decode": lambda s: t(json.loads(s))})
    g.require = lambda name: js
    code = (ROOT / "tools" / "study_export.lua").read_text(encoding="utf-8")
    run = lua.eval("function(code, path) return assert(load(code, 'study_export'))(path) end")

    def call(q):
        p = TMP / "request.json"
        p.write_text(json.dumps(dict(q, save="AI Run study x")), encoding="utf-8")
        run(code, str(p))
        return json.loads(out.pop())
    call.game = data.G
    return call


def by_hand(fort: Made) -> dict:
    """The same export without Lua."""
    blocks = []
    for z in range(Z):
        for by in range(0, Y, 16):
            for bx in range(0, X, 16):
                c = [fort.t[bx + x, by + y, z] for y in range(16) for x in range(16)]
                pack = lambda v: [a for x in v for a in (x, 1)]  # noqa: E731
                blocks.append([bx, by, z, pack([k[0] for k in c]), pack([k[1] for k in c]), pack([k[2] for k in c]), 0, 0, 0, -1, -1])
    b = [dict(r) for r in fort.b]
    for r in b:
        if "rows" in r:
            r["shape"] = {"x": r["x1"], "y": r["y1"], "rows": r.pop("rows")}
    return {"format": 1, "blocks": blocks, "legend": [], "buildings": b, "constructions": [], "engravings": [], "features": [],
            "machines": [{"id": m["id"], "power": m["power"], "need": m["need"], "state": ["active"]} for m in fort.machines],
            "meta": {"size": {"x": X, "y": Y, "z": Z}, "tiletypes": {str(i): w.split(":") for i, w in enumerate(TYPES)}}}


FORT = Made()
SHARED = {}


@test("the works are found by links and flow: river to fall to well; the pump stack; the lever's gate and its drain")
def _():
    f = F.Fort(by_hand(FORT))
    s = SHARED["study"] = F.study(f)
    SHARED["fort"] = f
    text = "\n".join("\n".join(x["text"]) for x in s["systems"])
    kinds = [set(x["looks_like"]) for x in s["systems"]]
    assert any({"waterfall", "well supply"} <= k for k in kinds), kinds
    assert any({"pump stack", "a drain"} <= k for k in kinds), kinds
    assert any("magma for forges and smelters" in k for k in kinds), kinds
    falls = [x for y in s["systems"] for x in y["falls"]]
    assert len(falls) == 1 and falls[0]["z"] == [4, 7] and falls[0]["near"][0] == "MeetingHall", falls
    assert s["pump_stacks"] == [{"pumps": 3, "z": [3, 5]}], s["pump_stacks"]
    assert "a stack of 3 pumps (z 3-5) [1 Windmill over 3 axles and gears, power 40 of 30 needed]" in text, text
    assert "floodgate at 21,23,5 (closed) by lever hall water at 23,35,6" in text, text
    assert "water of the river" in text and "drains over the map's edge" in text, text
    assert s["obsidian_casting"] == []


@test("no works where there are none: bare rock and a pond nobody touched")
def _():
    bare = Made()
    bare.b, bare.machines = [], []
    for k in list(bare.t):
        bare.t[k] = [WALL, SUB, 0] if k[2] < 8 else [GRASS if k[2] == 8 else OPEN, OUT, 0]
    bare.fill(5, 5, 9, 9, 7, RIVER, 7, OUT)
    s = F.study(F.Fort(by_hand(bare)))
    assert s["systems"] == [] and s["rooms"]["n"] == 0 and s["stairs"]["main"] is None, s["systems"]
    assert F.report(s)


@test("water and magma gates over one basin: told as casting; a trap on the way in")
def _():
    m = Made()
    m.fill(20, 6, 30, 12, 7, FLOOR)                       # a basin
    m.fill(18, 5, 18, 8, 7, FLOOR, 7)
    m.fill(19, 8, 19, 8, 7, FLOOR)
    m.fill(31, 8, 31, 8, 7, FLOOR)
    m.fill(32, 8, 34, 8, 7, FLOOR, 7 | F.MAGMA)
    a, b = m.add("Floodgate", 19, 8, 7, state=["closed"]), m.add("Floodgate", 31, 8, 7, state=["closed"])
    # a ramp from the meadow into the basin: strangers can walk there
    m.fill(25, 13, 25, 13, 7, RAMP)
    m.fill(25, 13, 25, 13, 8, RTOP, 0, OUT)
    m.add("Trap", 23, 34, 6, sub="Lever", targets=[a, b])
    s = F.study(F.Fort(by_hand(m)))
    assert len(s["obsidian_casting"]) == 1 and s["obsidian_casting"][0]["tiles"] >= 77, s["obsidian_casting"]
    likes = " ".join(k for x in s["systems"] for k in x["looks_like"])
    assert "a water trap on the way in" in likes and "a magma trap on the way in" in likes, likes


@test("the layout in numbers: the stair, corridor widths, the nearest fitting pile, symmetry, the depot")
def _():
    s = SHARED["study"]
    main = s["stairs"]["main"]
    assert main["foot"] == "3x3" and main["z"] == [2, 8] and (main["x"], main["y"]) == (23, 31), main
    assert s["corridor_width_tiles"].get("3", 0) >= 60, s["corridor_width_tiles"]
    near, fit = s["shop_to_nearest_pile"]["Carpenters"]["middle"], s["shop_to_fitting_pile"]["Carpenters"]["middle"]
    assert (near, fit) == (2, 1) or near <= fit <= 4, (near, fit)
    six = [r for r in s["symmetry"] if r["z"] == 6][0]
    assert six["mirrored left-right"] > 0.95 > six["mirrored top-bottom"], six
    d = s["depots"][0]
    assert d["under_a_roof"] is False and d["wagon_way_to_the_edge"] is not None, d
    assert s["entrances"] and s["entrances"][0]["at"][2] in (7, 8), s["entrances"]


@test("the real Lua reads it out of strict fakes: tiles, stone, links, shapes, liquids, machines")
def _():
    need_lua()
    call = lua_game(FORT)
    got = SHARED["export"] = S.export(call, TMP)
    assert call.game.pause_state is True and call.game.d_init.feature.autosave == 0
    assert got["stood_still"] is True and got["meta"]["bits_wrong"] in ([], {}), got["meta"]["bits_wrong"]
    assert len(got["blocks"]) == 9 * (Z - 1), len(got["blocks"])
    assert set(got["errors"]) == {"list squads"}, got["errors"]          # what this save lacks is said, nothing else
    a, b = F.Fort(got), SHARED["fort"]
    for z in range(Z - 1):
        assert [a.tname[t] for t in a.tt[z]] == [b.tname[t] for t in b.tt[z]], z
        assert a.lq[z] == b.lq[z] and a.st[z] == b.st[z], z
    assert a.material(a.n(20, 20, 6)) == "HEMATITE" and a.material(a.n(0, 40, 3)) == "MARBLE"
    lever = [r for r in got["buildings"] if r.get("sub") == "Lever"][0]
    gate = [r for r in got["buildings"] if r["type"] == "Floodgate"][0]
    assert lever["targets"] == [gate["id"]] and gate["state"] == ["closed"]
    pile = [r for r in got["buildings"] if r.get("groups") == ["wood"]][0]
    assert pile["shape"]["rows"] == ["111", "111", "110"], pile
    assert got["constructions"][0][:3] == [30, 40, 9] and got["legend"][got["constructions"][0][3] - 1] == "INORGANIC:HEMATITE"
    s = F.study(a)
    assert [x["looks_like"] for x in s["systems"]] == [x["looks_like"] for x in SHARED["study"]["systems"]]
    assert s["fort"]["fort_english"] == "Watergate" and s["fort"]["wealth"]["total"] == 1234


@test("the Lua stops: another save loaded, or the game running on")
def _():
    need_lua()
    call = lua_game(FORT)
    assert "not paused" in call({"op": "tiles", "out": str(TMP / "x")})["error"]
    call({"op": "calm"})
    call.game.world.cur_savegame.save_dir = "region1"
    assert "another save" in call({"op": "tiles", "out": str(TMP / "x")})["error"]


@test("every df field the Lua reads is one DF 53.17 has")
def _():
    import re
    names = json.loads((ROOT / "tests" / "fixtures" / "df-names.json").read_text(encoding="utf-8"))
    known = set(json.dumps(names).replace('"', " ").replace(".", " ").replace(",", " ").replace(":", " ").split())
    known |= set(json.dumps(json.loads((ROOT / "tests" / "fixtures" / "df_fields_53_17.json").read_text(encoding="utf-8")))
                 .replace('"', " ").replace(".", " ").split())
    code = re.sub(r"--[^\n]*", "", (ROOT / "tools" / "study_export.lua").read_text(encoding="utf-8"))
    code = re.sub(r"'[^'\n]*'", "''", code)
    used = {w for w in re.findall(r"(?<=[\w\])])\.([a-zA-Z_]\w*)", code)}
    ours = set("""n first ok loaded df dfhack df_path save_dir fort tick paused blocks autosave flow_size sub custom plate stop on
        groups links boxes links_only active owner units fill place mat name unbuilt machine shape zones men rooms value tier
        stops piles go versions saved_by size date fort_english world citizens adults age wealth excavated artifacts bits_wrong
        tiletypes lists next total unread legend id code rows insert concat sub out op save kind cursor ms gsub format min max
        open write close read encode decode getToken f i fs""".split())
    # inside structures the lists of names leave out; each looked up in df-structures 53.17's XML
    ours |= set("""feature_x feature_y feature_local_idx feature_global_idx map_features tile_bitmask bits inorganic_mat layers
        mat_index building_id mode stops conditions load_percent timeout direction vehicle_ids stockpiles occupant plant_id building_ids location_tier location_value attrs TranslateName
        components connections cur_power min_power getType""".split())
    assert not sorted(used - known - ours), sorted(used - known - ours)


@test("the pictures: right size, water blue, the hidden dark, an index that names each")
def _():
    need = Path(sys.argv[sys.argv.index("--keep") + 1]) if "--keep" in sys.argv else TMP / "keep"
    data = SHARED.get("export") or by_hand(FORT)
    S.write_gz(TMP / "example.json.gz", data)
    f = F.Fort.load(TMP / "example.json.gz")
    f.st[6][0] |= F.HIDDEN
    index = F.draw_all(f, need / "example")
    raw = (need / "example" / "z004.png").read_bytes()
    assert raw[16:24] == (X * F.S).to_bytes(4, "big") + (Y * F.S).to_bytes(4, "big")
    inks = F.tile_inks(f)
    assert F.ink_at(f, inks, 4, 10 * X + 37) == F.INK["water 5"] and F.ink_at(f, inks, 6, 0) == F.INK["rock"] + F.DARK
    text = index.read_text(encoding="utf-8")
    assert all((need / "example" / p).is_file() and p in text for p in ("side-we.png", "side-ns.png", "side-all-we.png", "z006.png"))
    if "--keep" in sys.argv:
        F.main([str(TMP / "example.json.gz"), "--out-dir", str(need)])


@test("a slice that fails is asked again; a walk that gives up says so and keeps the rest; a wrong save ends it")
def _():
    n = {"calls": 0}

    def call(q):
        if q["op"] == "calm":
            return {"ok": True, "paused": True, "autosave": "off", "tick": 5}
        if q["op"] == "check":
            return {"ok": True, "tick": 6}
        rows = []
        if q["op"] == "tiles":
            n["calls"] += 1
            if n["calls"] == 1:
                raise RuntimeError("no answer")
            rows = [[0, 0, q["cursor"], [7, 256], 1, 0, [0, 1, 1, 255], 0, 0, -1, -1]]
        elif q["op"] == "list" and q["kind"] == "burrows":
            return {"ok": False, "error": "broken"}
        legend = ["B"] if q.get("cursor") else ["A"]
        Path(q["out"]).write_text("\n".join(json.dumps(r) for r in [*([{}] if q["op"] == "meta" else rows), {"errors": {}, "legend": legend}]))
        return {"ok": True, "next": 1 if q["op"] == "tiles" and q["cursor"] == 0 else None}
    got = S.export(call, TMP)
    assert [b[6] for b in got["blocks"]] == [[0, 1, 1, 255], [0, 1, 2, 255]] and got["legend"] == ["A", "B"]
    assert "broken" in got["errors"]["list burrows"]["first"] and got["stood_still"] is False
    try:
        S.export(lambda q: call(q) if q["op"] != "tiles" else {"ok": False, "error": "another save is loaded: x"}, TMP)
    except S.Failed as e:
        assert "another save" in str(e)
    else:
        raise AssertionError("it went on")


# --- the run round it, with the bench's own Slot and a made-up game -------------------------------------

def stage(name="Obsidian Fortress"):
    base = Path(tempfile.mkdtemp(dir=TMP))
    old, slot, game = base / "old-saves-2023", base / "DF-AI-B", base / "DF-B"
    (old / name / "raw").mkdir(parents=True)
    (old / name / "world.sav").write_bytes(b"\1fort" * 999)
    (old / name / "raw" / "a.txt").write_text("x")
    (slot / "logs").mkdir(parents=True)
    (game / "save" / "autosave 1").mkdir(parents=True)
    (game / "save" / "autosave 1" / "world.sav").write_bytes(b"\2" * 50)
    (game / "prefs").mkdir()
    (game / "prefs" / "portable.txt").write_text("")
    (slot / "config.json").write_text(json.dumps({"dfhack_port": 5001, "df_launch": str(game / "Dwarf Fortress.exe"),
                                                  "dfhack_run": str(game / "dfhack-run.exe")}))
    shutil.copytree(ROOT / "brain", slot / "brain", ignore=shutil.ignore_patterns("__pycache__"))
    out = base / "out"
    (out / "work").mkdir(parents=True)
    return NS(old=old, slot=slot, game=game, out=out, src=old / name)


def slot_of(s):
    for m in [k for k, v in sys.modules.items() if getattr(v, "__file__", None) and "/brain/" in Path(v.__file__).as_posix()]:
        del sys.modules[m]                       # (each stage has its own brain folder, as the slot on the PC)
    sys.path[:] = [p for p in sys.path if not Path(p).as_posix().endswith("/brain")]
    Slot, bench = S.slot_class(s.slot)
    x = Slot(s.slot, s.game, s.src, s.out / "work")
    log = []

    class Proc:
        pid, gone = 77, False

        def poll(self):
            return 0 if self.gone else None

        def kill(self):
            log.append("kill")
            self.gone = True

        def wait(self, *_a):
            return 0

    def launch():
        log.append("launch")
        x.proc = Proc()
    x.pids = lambda: [] if x.proc is None or x.proc.gone else [77]
    x.listener = lambda: 77
    x.launch = launch
    x.load = lambda: log.append("load")
    x.log = log
    x.call = lambda q: {"ok": True}
    return x, bench


@test("a whole run: the original unchanged and hashed, a marked copy, the bench's `clean` knows it, the game closed")
def _():
    s = stage()
    before = S.hashes(s.src)
    x, bench = slot_of(s)
    x.prepare()
    old, S.export = S.export, lambda call, work: {**by_hand(FORT), "errors": {}, "stood_still": True, "seconds": 1}
    try:
        r = S.study_one(x, s.out)
    finally:
        S.export = old
        x.release()
    assert r["ok"] and r["closed"] and r["original_untouched"] is True, r
    assert x.log == ["launch", "load", "kill"], x.log
    assert S.hashes(s.src) == before
    copy = Path(r["copy"])
    assert copy.parent == s.game / "save" and copy.name.startswith("AI Run study ")
    import scenario_clean
    assert scenario_clean.mark(copy)[0], scenario_clean.mark(copy)
    assert not list(s.slot.rglob("scenario-runs")), "nothing of the run lies in the slot"
    S.pictures(r, s.out)
    assert Path(r["pictures"]).is_file(), r


@test("whatever breaks, its game is closed and the original looked at; a changed original stands out")
def _():
    s = stage()
    x, _b = slot_of(s)
    x.prepare()

    def broken():
        (s.src / "world.sav").write_bytes(b"other")
        raise RuntimeError("the copy did not load")
    x.load = broken
    r = S.study_one(x, s.out)
    x.release()
    assert not r["ok"] and "did not load" in r["why"] and x.log[-1] == "kill" and r["original_untouched"] is False, r


@test("refused: a save in the slot's own folder, a keeper's lock, a game or a keeper at work, or not known")
def _():
    s = stage()
    x, _b = slot_of(s)
    x.source = s.game / "save" / "autosave 1"
    r = S.study_one(x, s.out)
    assert not r["ok"] and "own save folder" in r["why"] and "launch" not in x.log, r
    from util import folder_lock
    held = folder_lock(s.slot / "logs")
    y, _b = slot_of(s)
    try:
        y.prepare()
    except S.Refused as e:
        assert "keeper" in str(e)
    else:
        raise AssertionError("went past the lock")
    held.close()
    me = f"{os.getpid()}|1|python study_save.py"
    ps = lambda *rows: lambda *a, **k: NS(stdout="\n".join([me, *rows, "END"]), returncode=0)  # noqa: E731
    S.all_quiet(lambda: False, ps("900|1|python other.py"))
    for df, run in ((lambda: True, ps()), (lambda: None, ps()), (lambda: False, ps(r'900|1|python "C:\DF-AI\brain\keeper.py" --revive')),
                    (lambda: False, ps("900|1|python -u scenario_bench.py _overseer")),
                    (lambda: False, lambda *a, **k: NS(stdout="END", returncode=0)), (lambda: False, lambda *a, **k: NS(stdout="", returncode=1))):
        try:
            S.all_quiet(df, run)
        except S.Refused:
            continue
        raise AssertionError("not refused")


@test("saves picked by name: loosely, but never by a guess between two")
def _():
    s = stage()
    for n in ("G-Volcano", "waterfallpyramid", "waterfallpyramid old"):
        (s.old / n).mkdir()
        (s.old / n / "world.sav").write_bytes(b"1")
    found = S.saves_in(s.old)
    assert S.pick("G-volcano", found).name == "G-Volcano" and S.pick("obsidianfortress", found).name == "Obsidian Fortress"
    assert S.pick("waterfallpyramid", found).name == "waterfallpyramid"
    for bad in ("waterfall", "layout"):
        try:
            S.pick(bad, found)
        except S.Refused:
            continue
        raise AssertionError(bad)
    assert S.main(["--saves-dir", str(s.old), "--list"]) == 0
    assert S.main(["--saves-dir", str(s.old), "--saves", "x", "--slot-dir", str(s.slot), "--game-dir", str(s.game),
                   "--out-dir", str(s.old / "out")]) == 2


if __name__ == "__main__":
    have_lua()
    try:
        finish()
    finally:
        shutil.rmtree(TMP, True)
