"""(0.110) A small strict made-up fort for tools/probes/*.lua: every object is a strict fake (tests/strict_fakes.py, with the
types of df_probe_fields_53_17.json beside them), DF's vectors count from 0, an unknown df or dfhack name raises, a global
set raises, and every write to the fort raises. `World().run("probe-encrust.lua")` gives the decoded answer."""

from __future__ import annotations

import json
from pathlib import Path

import strict_fakes

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "tools" / "probes"
FIX = ROOT / "tests" / "fixtures"

WORLD = r"""
local H, NAMES, API = ...
local S = H.strict
local VEC = setmetatable({}, {__mode = 'k'})
local function vec(t)                       -- DF's vectors: 0-based, #, ipairs from 0; reading past the end raises
    local n = #t
    local v = setmetatable({}, {__len = function() return n end, __index = function(_, i)
        if math.type(i) ~= 'integer' or i < 0 or i >= n then error('index out of bounds: ' .. tostring(i), 2) end
        return t[i + 1] end, __newindex = function() error('a write to a vector', 2) end})
    VEC[v] = n
    return v
end
H.vec = vec
local G = {}
local function named(t, what) return setmetatable(t, {__index = function(_, k) error('no ' .. what .. '.' .. tostring(k), 2) end}) end

-- df: enums both ways, is_instance by the types' parents, find
local df = {}
local function enum(name)
    local e = {}
    for i, v in ipairs(NAMES.enums[name]) do e[v] = i - 1 - NAMES.first[name]; e[i - 1 - NAMES.first[name]] = v end
    return e
end
for name in pairs(NAMES.enums) do df[name] = enum(name) end
local function is(tname, obj)
    local t = H.strict_type(obj)
    while t do if t == tname then return true end t = NAMES.parent[t] end
    return false
end
for _, n in ipairs({'building_workshopst', 'building_furnacest', 'building_bridgest', 'building_hatchst', 'building_trapst', 'itemimprovement_coveredst'}) do
    df[n] = {is_instance = function(_, o) return is(n, o) end}
end
local CLASS = {DumpItem = 'Hauling', Eat = 'LifeSupport'}
rawset(df.job_type, 'attrs', setmetatable({}, {__index = function(_, i) return {type = df.job_type_class[CLASS[df.job_type[i]] or 'Manufacture']} end}))
df = named(df, 'df')

-- the ground: every tile a floor of walk group 1 unless told otherwise
local tiles, blocks = {}, {}
local function k3(x, y, z) return x .. ',' .. y .. ',' .. z end
local function tile(x, y, z, t) tiles[k3(x, y, z)] = t end
local function at(x, y, z) return tiles[k3(x, y, z)] or {} end
H.tile, H.G = tile, G
local SH = {}
df.tiletype = {attrs = setmetatable({}, {__index = function(_, tt) return {shape = df.tiletype_shape[SH[tt]], material = df.tiletype_material.STONE} end})}
for i, n in ipairs({'FLOOR', 'WALL', 'EMPTY', 'STAIR_UPDOWN', 'STAIR_UP', 'STAIR_DOWN'}) do SH[i] = n SH[n] = i end
local M = {}
function M.getTileType(x, y, z) assert(z, 'getTileType needs x, y, z') if z < 0 then return nil end return SH[at(x, y, z).shape or 'FLOOR'] end
function M.getTileFlags(x, y, z)
    assert(z, 'getTileFlags needs x, y, z')
    if z < 0 then return nil end
    local t = at(x, y, z)
    return S('tile_designation', {flow_size = t.water or 0, liquid_type = t.magma == true, dig = df.tile_dig_designation[t.dig or 'No'], hidden = t.hidden == true,
             outside = t.outside == true, pile = t.pile == true, water_table = t.aquifer == true}),
        S('tile_occupancy', {item = t.item == true, building = t.building and 1 or 0})
end
function M.getWalkableGroup(p) assert(type(p) == 'table' and p.z, 'getWalkableGroup needs a pos') local t = at(p.x, p.y, p.z)
    return t.group or ((t.shape == 'WALL' or t.shape == 'EMPTY') and 0 or 1) end
function M.getTileBlock() return S('map_block', {temperature_1 = setmetatable({}, {__index = function() return setmetatable({}, {__index = function() return 10000 end}) end})}) end

-- things
local function item(kind, t)
    local x = {ty = kind}
    t.flags = t.flags or {}
    t.general_refs, t.specific_refs = t.general_refs or vec{}, t.specific_refs or vec{}
    x.o = t
    function t.getType() return df.item_type[kind] end
    function t.getStackSize() return 1 end
    function t.getMaterial() return 0 end
    local tname = NAMES.item[kind]
    local mat, where = t._mat, t._at
    t._mat, t._at = nil, nil
    local idx = 0
    function t.getMaterialIndex() return mat and mat.index or idx end
    local o = S(tname, t)
    G.mat[o], G.at[o] = mat, where
    G.items[#G.items + 1] = {kind = kind, o = o}
    return o
end
G.mat, G.at, G.items, G.units, G.buildings, G.jobs, G.worker, G.citizen, G.contents, G.holder, G.inside = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
H.item = item
function H.unit(t)
    t.flags1, t.burrows, t.inventory = {}, t.burrows or vec{}, t.inventory or vec{}
    local at_ = t._at or {5, 5, 10}
    local labors, job, citizen = t._labors or {}, t._job, t._citizen ~= false
    t._at, t._labors, t._job, t._citizen = nil, nil, nil, nil
    t.pos = {x = at_[1], y = at_[2], z = at_[3]}
    t.military = t.military or {squad_id = -1, squad_position = -1}
    t.status = {labors = setmetatable(labors, {__index = function(_, k) assert(df.unit_labor[k], 'no labour ' .. tostring(k)) return false end})}
    t.job = {current_job = job}
    t.training_level = t.training_level or 0
    local u = S('unit', t)
    G.units[#G.units + 1], G.citizen[u] = u, citizen or nil
    return u
end
function H.building(tname, t)
    local kind, stage = t._kind, t._stage or 3
    t._kind, t._stage = nil, nil
    t.x2, t.y2 = t.x2 or t.x1, t.y2 or t.y1
    t.jobs = t.jobs or vec{}
    function t.getType() return df.building_type[kind] end
    function t.getSubtype() return t.type end
    function t.getBuildStage() return stage end
    function t.getMaxBuildStage() return 3 end
    local b = S(tname, t)
    G.buildings[#G.buildings + 1] = {kind = kind, o = b}
    return b
end
function H.job(t)
    local w, off = t._worker, t._off
    t._worker, t._off = nil, nil
    t.items, t.flags = t.items or vec{}, t.flags or {}
    t.job_type = df.job_type[t.job_type]
    local j = S('job', t)
    G.worker[j] = w
    if not off then G.jobs[#G.jobs + 1] = j end
    return j
end
H.df, H.S = df, S

local function mat(index, id, gem, ore)
    local m = {index = index}
    m.type = 0
    m.getToken = function() return 'INORGANIC:' .. id end
    m.material = {flags = {IS_GEM = gem == true, ITEMS_HARD = not gem}}
    m.inorganic = S('inorganic_raw', {id = id, metal_ore = {mat_index = vec(ore and {1} or {})}})
    return m
end
G.mats = {}
function H.mat(id, gem, ore) local m = mat(#G.mats, id, gem, ore) G.mats[#G.mats + 1] = m return m end

local function group_of(b, x, y) return x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 end
local dfhack = {
    df2utf = function(s) return s end,
    maps = named(M, 'dfhack.maps'),
    persistent = named({getSiteData = function(k, d) return G.site and G.site[k] or d end}, 'dfhack.persistent'),
    burrows = named({isAssignedTile = function(b, p) return b.id == p.x end}, 'dfhack.burrows'),
    matinfo = named({decode = function(a, b)
        if b then return G.mats[b + 1] end
        return G.mat[a]
    end}, 'dfhack.matinfo'),
    job = named({getWorker = function(j) return G.worker[j] end}, 'dfhack.job'),
    items = named({getDescription = function(it) return 'a caf\195\169 ring' end,
        getPosition = function(it) local p = G.at[it] if p then return p[1], p[2], p[3] end end,
        getContainer = function(it) return G.inside[it] end, getHolderBuilding = function(it) return G.holder[it] end,
        getSpecificRef = function(it, t) assert(t, 'getSpecificRef needs a type') end}, 'dfhack.items'),
    units = named({isCitizen = function(u) return G.citizen[u] == true end, isOwnGroup = function(u) return G.citizen[u] == true end,
        getCitizens = function() local l = {} for _, u in ipairs(G.units) do if G.citizen[u] then l[#l + 1] = u end end return l end,
        getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end, isAdult = function() return true end, isBaby = function() return false end,
        isDead = function() return false end, isActive = function() return true end, getNominalSkill = function() return 0 end}, 'dfhack.units'),
    buildings = named({containsTile = function(b, x, y) return group_of(b, x, y) end,
        findAtTile = function(p) for _, r in ipairs(G.buildings) do local b = r.o if b.z == p.z and group_of(b, p.x, p.y) and r.kind ~= 'Civzone' then return b end end end},
        'dfhack.buildings'),
}
H.dfhack = named(dfhack, 'dfhack')

-- the fort as the probes find it: made once all is placed
function H.close()
    local function of(kind) local l = {} for _, r in ipairs(G.items) do if r.kind == kind then l[#l + 1] = r.o end end return vec(l) end
    local all, zones, piles, jewel, bs = {}, {}, {}, {}, {}
    for _, r in ipairs(G.items) do all[#all + 1] = r.o end
    for _, r in ipairs(G.buildings) do
        bs[#bs + 1] = r.o
        if r.kind == 'Civzone' then zones[#zones + 1] = r.o elseif r.kind == 'Stockpile' then piles[#piles + 1] = r.o
        elseif r.kind == 'Workshop' and r.o.type == df.workshop_type.Jewelers then jewel[#jewel + 1] = r.o end
    end
    local head = named({next = false}, 'job_list_link')
    local prev = head
    for _, j in ipairs(G.jobs) do local l = named({item = j, next = false}, 'job_list_link') prev.next = l prev = l end
    local reports = {}
    for i, t in ipairs(G.reports or {}) do reports[i] = S('report', {text = t, year = 105, time = 1600, repeat_count = 0}) end
    local other = setmetatable({}, {__index = function(_, k) if k == 'IN_PLAY' then return vec(all) end return of(k) end})
    df.global = named({cur_year = 105, cur_year_tick = 4000, pause_state = true,
        standing_orders_gather_refuse = 1, standing_orders_gather_refuse_outside = 0, standing_orders_dump_corpses = 1, standing_orders_dump_bones = 1,
        plotinfo = named({group_id = 1, alerts = named({routines = vec(G.routines or {})}, 'alerts'), burrows = named({list = vec(G.burrows or {})}, 'burrows'), economic_stone = vec(G.econ or {}),
                          training = named({training_assignments = vec(G.training or {})}, 'training')}, 'plotinfo'),
        world = named({activities = named({all = vec(G.activities or {})}, 'activities'), units = named({all = vec(G.units)}, 'units'), items = named({all = vec(all), other = other}, 'items'),
            buildings = named({all = vec(bs), other = named({WORKSHOP_JEWELER = vec(jewel), STOCKPILE = vec(piles), ANY_ZONE = vec(zones)}, 'buildings.other')}, 'buildings'),
            manager_orders = named({all = vec(G.orders or {})}, 'manager_orders'), jobs = named({list = head}, 'jobs'),
            status = named({reports = vec(reports)}, 'status'), map = named({map_blocks = vec(G.blocks or {})}, 'map'),
            raws = named({reactions = named({reactions = vec(G.reactions or {})}, 'reactions')}, 'raws')}, 'world')}, 'df.global')
end
df.squad = {find = function(id) return G.squads and G.squads[id] end}
df.historical_entity = {find = function() return named({squads = vec(G.fort_squads or {})}, 'historical_entity') end}
df.historical_figure = {find = function(id) for _, u in ipairs(G.units) do if u.hist_figure_id == id then return named({unit_id = u.id}, 'historical_figure') end end end}
df.unit = {find = function(id) for _, u in ipairs(G.units) do if u.id == id then return u end end end}

-- the probe's own world: nothing but what DFHack's console gives, no global set, one line printed
function H.run(src, name, tojson, ...)
    local said = {}
    local env = {df = df, dfhack = H.dfhack, print = function(...) said[#said + 1] = table.concat({...}, '\t') end,
        require = function(m) assert(m == 'json', 'no module ' .. tostring(m)) return {encode = function(t, o)
            assert(type(o) == 'table' and o.pretty == false, 'json.encode writes many lines unless pretty = false') return tojson(t) end} end,
        xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
        ipairs = function(t)
            if not VEC[t] then assert(type(t) == 'table', 'ipairs of ' .. type(t)) return ipairs(t) end
            local n = VEC[t]
            return function(_, i) i = i + 1 if i < n then return i, t[i] end end, t, -1
        end}
    for _, k in ipairs({'pairs', 'pcall', 'type', 'tostring', 'tonumber', 'next', 'table', 'math', 'string', 'error', 'assert', 'select'}) do env[k] = _G[k] end
    setmetatable(env, {__index = function(_, k) error('no global ' .. tostring(k), 2) end, __newindex = function(_, k) error('sets the global ' .. k, 2) end})
    local f = assert(load(src, '@' .. name, 't', env))
    f(...)
    assert(#said == 1, 'one line, not ' .. #said)
    return said[1]
end

-- everything in the fort, written out: the same before and after a probe
function H.snapshot()
    local seen, out, n = {}, {}, 0
    local function walk(v)
        if type(v) ~= 'table' then out[#out + 1] = tostring(v):gsub('^function.*', 'f') return end
        if seen[v] then out[#out + 1] = '^' .. seen[v] return end
        n = n + 1
        seen[v] = n
        local ks = {}
        for k in next, v do ks[#ks + 1] = k end
        table.sort(ks, function(a, b) return tostring(a) < tostring(b) end)
        out[#out + 1] = '{'
        for _, k in ipairs(ks) do if type(k) ~= 'table' then out[#out + 1] = tostring(k) .. '=' walk(rawget(v, k)) end end
        out[#out + 1] = '}'
    end
    walk(rawget(df, 'global'))
    for _, r in ipairs(G.items) do walk(r.o) end
    for _, r in ipairs(G.buildings) do walk(r.o) end
    for _, u in ipairs(G.units) do walk(u) end
    for _, j in ipairs(G.jobs) do walk(j) end
    if G.site then walk(G.site) end
    for _, o in ipairs(G.orders or {}) do walk(o) end
    return table.concat(out, ' ')
end
"""

ENUMS = ("item_type", "job_type", "building_type", "workshop_type", "furnace_type", "civzone_type", "tiletype_shape", "tiletype_material",
         "tile_dig_designation", "tile_building_occ", "tile_liquid", "specific_ref_type", "general_ref_type", "inv_item_role_type",
         "uniform_category", "animal_training_level", "unit_labor", "job_type_class", "activity_event_type", "squad_order_type",
         "squad_civilian_uniform_type", "squad_sleep_option_type", "squad_water_level_type", "job_skill")


def plain(t):
    """A Lua table as json.encode sees it; a table with both kinds of keys is an error here (DFHack turns its numbers to text)."""
    from lupa.lua53 import lua_type
    if lua_type(t) != "table":
        return t
    keys = list(t.keys())
    if not keys:
        return []
    if all(isinstance(k, int) for k in keys):
        assert sorted(keys) == list(range(1, len(keys) + 1)), f"a list with holes: {keys}"
        return [plain(t[k]) for k in sorted(keys)]
    assert all(isinstance(k, str) for k in keys), f"a table with mixed keys: {keys}"
    return {k: plain(t[k]) for k in keys}


class World:
    """`build`: a Lua chunk that gets H and fills the fort."""

    def __init__(self, build: str = ""):
        from lupa.lua53 import LuaRuntime
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        more = json.loads((FIX / "df_probe_fields_53_17.json").read_text(encoding="utf-8"))["types"]
        base = json.loads((FIX / "df_fields_53_17.json").read_text(encoding="utf-8"))
        names = json.loads((FIX / "df-names.json").read_text(encoding="utf-8"))["types"]
        types = {**more, **base["types"]}
        real = strict_fakes.data
        strict_fakes.data = lambda: {**base, "types": types}
        strict_fakes.lua_types.cache_clear()
        try:
            self.H = self.lua.table()
            strict_fakes.install(self.lua, self.H)
        finally:
            strict_fakes.data = real
            strict_fakes.lua_types.cache_clear()
        t = self.lua.table_from
        enums = {n: [v for v in names[n]["v"]] for n in ENUMS}
        items = {k: f"item_{k.lower().replace('_', '')}st" for k in enums["item_type"]}
        items = {k: v if v in types else "item_actual" for k, v in items.items()}
        N = t({"enums": t({k: t(v) for k, v in enums.items()}), "first": t({k: 1 if v[0] == "NONE" or k.startswith("squad_") else 0 for k, v in enums.items()}),
               "parent": t({k: v["p"] for k, v in types.items() if v.get("p")}), "item": t(items)})
        self.lua.execute(WORLD, self.H, N)
        if build:
            self.lua.execute("local H = ...; local G, S, vec, df = H.G, H.S, H.vec, H.df\n" + build, self.H)
        self.H.close()

    def do(self, code: str):
        return self.lua.execute("local H = ...; local G, S, vec, df = H.G, H.S, H.vec, H.df\n" + code, self.H)

    def run(self, probe: str, *args) -> dict:
        src = (PROBES / probe).read_text(encoding="utf-8")
        before = self.H.snapshot()
        line = self.H.run(src, probe, lambda t: json.dumps(plain(t)), *args)
        assert self.H.snapshot() == before, f"{probe} changed the fort"
        assert "\n" not in line
        line.encode("ascii")
        return json.loads(line)
