"""(0.110, packages 2.5 and 5.1) The bench's Lua in one long game, over strict fakes: a field, an enum value or a
flag DFHack 53.17 has not raises here as it does in the game. lua/ai-scenario-dangers.lua, ai-scenario-how.lua, the
parts of ai-scenario-siege.lua a long game needs (resume, end_run, ids, dig_days), and `run --how`.

    python tests/test_110_gauntlet_lua.py
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))

DAY = 1200
NAMES = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))
TYPES = NAMES["types"]
# (of types neither fixture has the fields of: df-structures 53.17-r1, df.event.xml, df.material.xml, df.history.xml)
FIELDS = {"fire": "pos timer inner_temp_cur outer_temp_cur inner_temp_max outer_temp_max", "syndrome": "id syn_class ce",
          "creature_interaction_effect_add_simple_flagst": "tags1 tags2", "incident": "death_cause criminal event_year event_time"}
ENUMS = ("profession", "tiletype_material", "building_type", "death_type")


def borrow(name: str, **more) -> dict:
    """Another test file's helpers without its tests (importing runs those)."""
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f), **more}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return space


def src(name: str) -> str:
    return (ROOT / f"lua/{name}.lua").read_text(encoding="utf-8")


WORLD = r"""
local H, FIELDS, ENUMS, files = ...
local S = H.strict
-- a table of a df type the strict fakes do not hold: its fields by tests/fixtures/df-names.json
local function N(tname, t)
  local f = assert(FIELDS[tname], tname)
  for k in pairs(t) do assert(f[k], ('%s has no field %s'):format(tname, k)) end
  return setmetatable(t, {__index = function(_, k) if not f[k] then error(('Cannot read field %s.%s: not found.'):format(tname, k), 2) end end,
                          __newindex = function(s, k, v) if not f[k] then error(('Cannot write field %s.%s: not found.'):format(tname, k), 2) end rawset(s, k, v) end})
end
-- DF's vectors: from 0, # their length, ipairs from 0
local V = {}
V.__index = function(t, k) if type(k) == 'number' then assert(k >= 0 and k < t.n, 'index out of bounds') return rawget(t, '_')[k] end return V[k] end
V.__len = function(t) return rawget(t, 'n') end
function V.insert(t, at, v)
  assert(at == '#')
  if type(v) == 'table' and rawget(v, 'new') then
    local kind = v.new
    v.new = nil
    v = N(kind.name, v)
  end
  t._[t.n] = v
  rawset(t, 'n', t.n + 1)
end
function V.resize(t, n) for i = t.n, n - 1 do t._[i] = {} end rawset(t, 'n', n) end
local function vec(l)
  local t = setmetatable({_ = {}, n = 0}, V)
  for _, v in ipairs(l or {}) do t:insert('#', v) end
  return t
end
local function enum(name)
  local e = {}
  for i, v in pairs(ENUMS[name]) do e[v], e[i] = i, v end
  return setmetatable(e, {__index = function(_, k) if type(k) == 'string' then error('no value ' .. k .. ' in ' .. name, 2) end end})
end
local env = setmetatable({}, {__index = _G})
local W = {env = env, tick = 5000, timers = {}, units = {}, next = 900, tiles = {}, beds = {}, bld = {}, corpses = vec(), mark = 'm',
           outside_from = 50, shut = {}, said = {}, vec = vec, loaded = true}
env.ipairs = function(t)
  if getmetatable(t) ~= V then return ipairs(t) end
  return function(_, i) i = i + 1 if i < t.n then return i, t._[i] end end, t, -1
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.CR_OK = 0
local active, other = vec(), {CORPSE = W.corpses}
function W.unit(id, x, o)
  o = o or {}
  local u = S('unit', {id = id, race = o.race or 1, caste = 0, civ_id = -1, invasion_id = -1, profession = 0, pos = {x = x, y = o.y or 5, z = 10}, flags1 = {}, flags2 = {}, flags3 = {},
    military = {squad_id = o.squad or -1}, counters = {death_id = -1, unconscious = 0}, counters2 = {thirst_timer = 100}, uwss_add_caste_flag = {},
    body = {body_plan = {body_parts = vec{{}, {}, {}, {}}}}})
  W.units[id] = u
  active:insert('#', u)
  return u
end
local dead, off = {}, {}
W.dead, W.off = dead, off
local plot = {main = {autosave_request = false}, alerts = {list = vec{{burrows = vec{}}, {burrows = vec{3}}}, civ_alert_idx = 0}}
W.plot = plot
W.incidents, W.synd = {}, vec()
local g = {cur_year = 0, plotinfo = plot, world = {units = {active = active}, event = {fires = vec()}, items = {other = other},
           raws = {mat_table = {syndromes = {all = W.synd}}}}}
W.g = setmetatable(g, {__index = function(_, k) if k == 'cur_year_tick' then return W.tick end end})
local simple = {}
function W.syndrome(id, class)
  local tags = class and {NOT_LIVING = true} or {NOT_LIVING = true, OPPOSED_TO_LIFE = true}
  local ce = N('creature_interaction_effect_add_simple_flagst', {tags1 = S('cie_add_tag_mask1', tags)})
  simple[ce] = true
  local other_ce = N('creature_interaction_effect_add_simple_flagst', {tags1 = S('cie_add_tag_mask1', {})})
  W.synd:insert('#', N('syndrome', {id = id, syn_class = vec(class and {{value = class}} or {}), ce = vec{other_ce, ce}}))
end
env.df = {global = g, unit = {find = function(id) return not (off[id] == 'gone') and W.units[id] or nil end}, fire = {name = 'fire'},
  incident = {find = function(id) return W.incidents[id] and N('incident', W.incidents[id]) end}, burrow = {find = function(id) return {id = id} end},
  unit_health_info = {new = function() return S('unit_health_info', {flags = {}, body_part_flags = vec()}) end},
  creature_interaction_effect_add_simple_flagst = {is_instance = function(_, c) return simple[c] == true end},
  tiletype = {attrs = setmetatable({}, {__index = function(_, tt) return {material = env.df.tiletype_material[tt]} end})}}
for k in pairs(ENUMS) do env.df[k] = enum(k) end
function W.building(x, kind, o) W.bld[x] = setmetatable(o or {}, {__index = {getType = function() return env.df.building_type[kind] end}}) end
local U = {}
U.isDead = function(u) return dead[u.id] == true end
U.isActive = function(u) return not off[u.id] end
U.isAdult = function(u) return u.id ~= 1 end
U.isSane = function() return true end
U.isBloodsucker = function(u) return u.uwss_add_caste_flag.BLOODSUCKER == true end
U.isUndead = function(u) return u.uwss_add_caste_flag.OPPOSED_TO_LIFE or u.uwss_add_caste_flag.NOT_LIVING end
U.isDanger = function(u) return u.id >= 900 end
U.isHidden = function(u) return u.flags1.hidden_in_ambush end
U.isCitizen = function(u) return u.id < 900 and not dead[u.id] end
U.isOwnCiv, U.isTame, U.isMerchant, U.isDiplomat = U.isCitizen, function() return false end, function() return false end, function() return false end
U.getNoblePositions = function(u) return W.noble == u.id and {{}} or nil end
U.getCitizens = function() local o = {} for _, u in env.ipairs(active) do if U.isCitizen(u) and not off[u.id] then o[#o + 1] = u end end return o end
env.dfhack = {units = setmetatable(U, {__index = function(_, k) error('no dfhack.units.' .. k, 2) end}), isMapLoaded = function() return W.loaded end,
  timeout = function(n, unit, f) assert(unit == 'ticks') table.insert(W.timers, {at = W.tick + n, f = f}) end,
  maps = {getTileType = function(x) return W.grass(x) and 'GRASS_LIGHT' or 'STONE' end},
  buildings = {findAtTile = function(p) assert(p.x and p.y and p.z) return W.bld[p.x] end},
  items = {getPosition = function(it) local p = W.at[it.id] if p then return p.x, p.y, p.z end end},
  burrows = {isAssignedTile = function(b, p) assert(b.id == 3) return p.x < 12 end},
  run_command_silent = function(c) W.cmd = c if W.save_fails then return 'World and map aren\'t loaded.\n', 1 end plot.main.autosave_request = true return 'ok', 0 end}
W.grass = function(x) return x >= 60 end
W.at = {}
local function vanish(u) off[u.id] = 'gone' W.said[#W.said + 1] = u.id end
local E = {killMethod = {INSTANT = 0, DISINTEGRATE = 5}, killUnit = function(u, how)
  if how == 5 then return vanish(u) end
  assert(how == 0)
  dead[u.id], off[u.id] = true, true
  if not W.no_corpse then
    local it = S('item_corpsest', {id = 5000 + u.id, unit_id = u.id, flags = {}})
    W.at[it.id] = {x = u.pos.x, y = 5, z = 10}
    W.corpses:insert('#', it)
  end
end}
local SP = {spawn_tiles = function() local o = {} for i = 1, W.room or 40 do o[i] = {x = i, y = 0, z = 0} end return o end}
function SP.spawn_units(o)
  W.asked = o
  local ids = {}
  for i = 1, W.fewer or o.count do
    W.next = W.next + 1
    local u = W.unit(W.next, o.pos.x + i, {race = 2})
    if o.profession and not W.no_profession then u.profession = o.profession end
    for _, f in ipairs(o.flags) do u.flags1[f] = true end
    ids[i] = u.id
  end
  return ids, #ids == 0 and 'nothing' or nil, {}
end
W.military = {spawn_test_threat = function(n, race, dry) assert(dry == true) return {ok = true, civ = 294} end}
local util = {}
local mods = {['ai-util'] = util, ['ai-spawn'] = SP, exterminate = E, ['ai-military'] = W.military,
              ['ai-feat-muster'] = {soldier_state = function(u) return {held = W.armed[u.id] ~= nil, ranged = W.armed[u.id] == 'bow'} end},
              ['ai-scenario-siege'] = {end_run = function() W.siege_ended = true end}}
W.armed = {}
env.reqscript = function(n) return mods[n] or error('no script ' .. n) end
env.require = function(n)
  assert(n == 'syndrome-util', n)
  return {ResetPolicy = {DoNothing = 1}, isValidTarget = function() return not W.immune end,
          infectWithSyndrome = function(u, s, p) assert(p == 1) W.infected = s.id if W.immediate then u.uwss_add_caste_flag.BLOODSUCKER = true end end}
end
local function group(p) return p.x >= W.outside_from and 2 or 1 end
W.T = {plain_name = function(u) return 'unit ' .. u.id end, interior_group = function() return 1 end, outside = function(p) return p.x >= W.outside_from end,
  group = group, were_cursed = function(u) return W.were == u.id end, edge_place = function() if W.no_edge then return nil, 'no edge' end return {x = 100, y = 5, z = 10} end,
  danger_about = function() for _, u in env.ipairs(active) do if u.id >= 900 and not off[u.id] and not u.flags1.hidden_in_ambush then return u end end end,
  read_back = function(ids) local o = {} for _, id in ipairs(ids or {}) do if not off[id] and id ~= W.lost then o[#o + 1] = id end end return o end,
  surface_spot = function() if W.no_spot then return nil, 'no open ground' end return {x = 70, y = 70, z = 10} end,
  drop_job = function(u) W.dropped = u.id return true end, alarm_on = function() return W.alarm == true end,
  gates = function() return W.gt end, entrances = function() return W.rows end,
  shut_all = function(_, l) for i, e in ipairs(l) do if W.stuck == e.id then return e end W.shut[e.id] = true end end,
  open_all_of = function(_, l) for _, e in ipairs(l) do W.shut[e.id] = false end end}
W.gt = {GATES = {scanned = true, entrances = {{id = 1, kind = 'stair', equipment = {{id = 50}}}, {id = 2, kind = 'cavern', equipment = {{id = 51}}},
                                              {id = 3, kind = 'surface', equipment = {}}, {id = 4, kind = 'surface', equipment = {{id = 52}}}}},
        gates_persist = function() W.kept = true end}
local function load_as(name)
  local e = setmetatable({}, {__index = env})
  assert(load(files[name], name, 't', e))()
  mods[name] = e
  return e
end
W.D, W.How = load_as('ai-scenario-dangers'), load_as('ai-scenario-how')
W.reload = function() W.D = load_as('ai-scenario-dangers') end
function W.run(ticks)
  local stop = W.tick + ticks
  while true do
    table.sort(W.timers, function(a, b) return a.at < b.at end)
    if not W.timers[1] or W.timers[1].at > stop then break end
    local t = table.remove(W.timers, 1)
    W.tick = t.at
    t.f()
  end
  W.tick = stop
end
function W.ask(op, a, dry) return W.D.stage(op, a, dry == true, W.T) end
function W.start(ids) return W.How.begin(ids, W.T) end
return W
"""


def py(v):
    if not hasattr(v, "items"):
        return v
    d = {k: py(x) for k, x in v.items()}
    return [d[i] for i in sorted(d)] if d and all(isinstance(k, int) for k in d) else d


class Game:
    def __init__(self, folk=6):
        need_lua()
        from lupa.lua53 import LuaRuntime
        from strict_fakes import install
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        H = self.lua.table()
        install(self.lua, H)
        fields = {t: dict.fromkeys(f.split(), 1) for t, f in FIELDS.items()}
        enums = {e: dict(enumerate(TYPES[e]["v"])) for e in ENUMS}
        self.W = self.lua.execute(WORLD, H, self.to(fields), self.to(enums), self.to({n: src(n) for n in ("ai-scenario-dangers", "ai-scenario-how")}))
        self.men = [self.W.unit(i, 9 + i) for i in range(1, folk + 1)]        # (1 is a child)

    def to(self, v):
        if isinstance(v, dict):
            return self.lua.table_from({k: self.to(x) for k, x in v.items()})
        return self.lua.table_from([self.to(x) for x in v]) if isinstance(v, (list, tuple)) else v

    def ask(self, op, dry=False, **a):
        return py(self.W.ask(op, self.to(a), dry))

    def told(self):
        return py(self.W.D.facts())

    def how(self):
        return py(self.W.How.facts())

    def gone(self):
        return py(self.W.said) or []


# --- names -------------------------------------------------------------------------------------------------

@test("names: the values reached by a string (professions, flags, causes of death, tags) are DFHack 53.17's too")
def _():
    d, h, s = src("ai-scenario-dangers"), src("ai-scenario-how"), src("ai-scenario-siege")
    has = lambda t, *names: [n for n in names if n not in TYPES[t].get("v", [])]  # noqa: E731
    prof = re.findall(r"profession = '(\w+)'", d)
    assert sorted(prof) == ["SNATCHER", "THIEF"] and not has("profession", *prof)
    for block in re.findall(r"flags = \{('[^}]*)\}", d):
        flags = re.findall(r"'(\w+)'", block)
        assert flags and not has("unit_flags1", *flags), flags
    traps = re.findall(r"(\w+) = true", re.search(r"^TRAP = \{(.*)\}", h, re.M)[1])
    assert len(traps) == 5 and not has("death_type", *traps, "SHOT"), traps
    keys = re.findall(r"'(\w+)'", re.search(r"for _, k in ipairs\(\{('rq_diagnosis'.*?)\}\)", d)[1])
    assert len(keys) == 3 and not has("unit_health_flags", *keys)
    assert not has("cie_add_tag_mask1", *re.findall(r"(?:tags1|uwss_add_caste_flag)\.(\w+)", d)) and "OPPOSED_TO_LIFE" in d
    assert not has("building_type", "Bed", "Coffin", "Stockpile") and not has("stockpile_group_set", "corpses", "refuse")
    assert not has("plot_invasion_flag", "siege", "active", "want_parley")
    bans = re.findall(r"'(\w+)'", re.search(r"^local BANS = \{(.*)\}", s, re.M)[1])
    flags = next(x for k, x in {**TYPES, **NAMES["nested"]}.items() if "no_digging_invaders" in x.get("v", []))
    assert len(bans) == 5 and not [b for b in bans if b not in flags["v"]], bans


@test("names: every tool the three files ask of ai-feat-scenario is handed to them, and `tidy` and `stage` reach real functions")
def _():
    f = src("ai-feat-scenario")
    tools = set(re.findall(r"(\w+) = \w+", f[f.index("TOOLS = {"):f.index("}", f.index("TOOLS = {"))]))
    used = set(re.findall(r"\bT\.(\w+)", re.sub(r"--[^\n]*", "", src("ai-scenario-dangers") + src("ai-scenario-how"))))
    assert used - {"vanish"} <= tools, used - tools
    ops = set(re.findall(r"(\w+) = \w+", re.search(r"^OPS = \{(.*?)\}", src("ai-scenario-dangers"), re.M | re.S)[1]))
    asked = set(re.findall(r"'(\w+)'", re.search(r"ipairs\(\{('vampire'.*?)\}\)", f)[1]))
    assert ops == asked, ops ^ asked
    assert "\nfunction end_run()" in src("ai-scenario-siege") and "\nfunction end_run()" in src("ai-scenario-how")
    assert "\nfunction ids()" in src("ai-scenario-siege") and "\nfunction resume(f, tools, counted)" in src("ai-scenario-siege")


# --- the stagings ----------------------------------------------------------------------------------------------

@test("dry: every staging says what it would do and changes nothing; with a threat about each is refused")
def _():
    ops = ("vampire", "walking_dead", "surface_fire", "thief", "patient", "bodies", "tidy", "save", "gates")
    g = Game()
    g.W.syndrome(7, "VAMPCURSE")
    for op in ops:
        r = g.ask(op, dry=True)
        assert r["ok"] is True and r["dry_run"] is True, (op, r)
    assert g.W.g.world.units.active.n == 6 and g.W.g.world.event.fires.n == 0 and g.W.cmd is None and g.W.infected is None
    assert py(g.W.shut) == {} and g.told() is None and g.men[1].counters.unconscious == 0 and not g.W.siege_ended
    g.W.unit(950, 80)
    for op in ("walking_dead", "surface_fire", "thief", "patient", "bodies"):
        r = g.ask(op)
        assert r["rejected"] and "already a threat" in r["error"], (op, r)


@test("vampire: a grown civilian without an office, read back as one; none in the raws, or all immune: not ok")
def _():
    g = Game()
    assert "no VAMPCURSE" in g.ask("vampire")["error"]
    g.W.syndrome(6, "WERECURSE")
    g.W.syndrome(7, "VAMPCURSE")
    g.W.noble, g.men[2].military.squad_id = 2, 5
    r = g.ask("vampire")
    assert r["ok"] and r["units"] == [4] and r["syndrome"] == 7 and g.W.infected == 7, r       # (1 a child, 2 a noble, 3 a soldier)
    assert g.men[3].uwss_add_caste_flag.BLOODSUCKER is True
    g = Game()
    g.W.syndrome(7, "VAMPCURSE")
    g.W.immune = True
    assert g.ask("vampire")["rejected"]


@test("walking dead: all five on the map and read as undead, by the raws' own syndrome; fewer: taken off again, not ok")
def _():
    g = Game()
    g.W.syndrome(7, "VAMPCURSE")
    g.W.syndrome(8, None)
    r = g.ask("walking_dead", count=5)
    assert r["ok"] and len(r["units"]) == 5 and r["syndrome"] == 8, r
    assert g.W.units[r["units"][0]].flags1.marauder is True and g.W.units[r["units"][4]].uwss_add_caste_flag.OPPOSED_TO_LIFE is True
    g = Game()
    g.W.fewer = 1
    r = g.ask("walking_dead", count=5)
    assert r["ok"] is False and "5 asked for, 1 on the map" in r["error"] and g.gone() == r["units"] and len(r["units"]) == 1, r
    assert g.ask("walking_dead", count=21)["rejected"]
    g.W.no_spot = True
    assert g.ask("walking_dead")["error"] == "no open ground"


@test("fire: six grass tiles outside alight, DF's own fields; counted until it is out, and again if it flares up; no grass: refused")
def _():
    g = Game()
    r = g.ask("surface_fire", count=6)
    fires = g.W.g.world.event.fires
    assert r["ok"] and r["what"] == "fire" and fires.n == 6, r
    spots = {(fires[i].pos.x, fires[i].pos.y) for i in range(6)}
    assert len(spots) == 6 and all(x >= 60 for x, _y in spots) and fires[0].timer < 32768 and fires[0].inner_temp_cur < 65536, spots
    fires.resize(fires, 30)
    g.W.run(100)
    fires.resize(fires, 0)
    g.W.run(100)
    f = g.told()["fire"]
    assert f["most"] == 30 and f["now"] == 0 and f["out_at"] <= g.W.tick, f
    at = f["out_at"]
    g.W.run(500)
    assert g.told()["fire"]["out_at"] == at
    fires.resize(fires, 2)
    g.W.run(50)
    assert "out_at" not in g.told()["fire"] and g.told().get("broken") is None
    assert g.ask("surface_fire")["rejected"], "something burns already"
    g = Game()
    g.W.grass = g.lua.eval("function(x) return x == 70 end")
    r = g.ask("surface_fire", count=30)
    assert r["rejected"] and "tiles of grass" in r["error"] and g.W.g.world.event.fires.n == 0, r


@test("thief: a snatcher of a goblin civilisation, sneaking, or a kobold thief; how far he went; one that is none: not ok")
def _():
    g = Game()
    r = g.ask("thief", kind="snatcher")
    u = g.W.units[r["units"][0]]
    assert r["ok"] and u.flags1.hidden_in_ambush is True and u.flags1.invader_origin is True and g.W.asked.civ_id == 294, r
    assert u.profession == TYPES["profession"]["v"].index("SNATCHER") and u.flags1.marauder is False
    u.pos.x = 60
    g.W.run(100)
    u.pos.x = 90
    g.W.run(100)
    assert g.told()["thief"]["moved"] == 41, g.told()
    g = Game()
    r = g.ask("thief", kind="thief")
    assert r["race"] == "KOBOLD" and g.W.asked.civ_id == -1, r
    assert g.ask("thief", kind="burglar")["rejected"]


@test("patient: struck down within an int16, a flag set for every body part, his thirst and his bed followed; woken by tidy")
def _():
    g = Game()
    g.W.building(11, "Bed")                       # (2 lies in one)
    r = g.ask("patient", ticks=30000, thirst=50000)
    u = g.men[2]
    assert r["ok"] and r["units"] == [3] and g.W.dropped == 3, r
    assert u.counters.unconscious == 30000 and u.counters2.thirst_timer == 50000 and u.health.unit_id == 3
    assert u.health.body_part_flags.n == 4, "DF reads these by the part's number"
    assert u.health.flags.needs_healthcare is True and u.health.flags.rq_diagnosis is True
    g.W.building(30, "Bed")
    u.pos.x, u.counters2.thirst_timer = 30, 52000
    g.W.run(100)
    p = g.told()["patient"]
    assert p["bed"] is True and p["bed_at"] and "water_at" not in p and p["most"] == 52000, p
    u.counters2.thirst_timer = 300
    g.W.run(50)
    p = g.told()["patient"]
    assert p["water_at"] and p["water_from"] == 52000, p
    assert g.ask("tidy", ids=[], wake=[3])["ok"] and u.counters.unconscious == 0 and u.health.flags.should_not_move is False
    assert g.ask("patient", ticks=32768)["rejected"], "unit.counters.unconscious is an int16"
    g = Game()
    g.ask("patient")
    g.W.dead[2] = True
    g.W.run(50)
    assert g.told()["patient"]["dead"] is True


@test("bodies: five corpses inside, each followed to a pile, a coffin, outside or gone; none laid: 0, no test; too few: taken off")
def _():
    g = Game()
    r = g.ask("bodies", count=5)
    assert r["ok"] and r["what"] == "bodies" and r.get("units") in ([], {}) and len(r["bodies"]) == 5, r
    g.W.run(50)
    b = g.told()["bodies"]
    assert (b["laid"], b["left"], b["n"]) == (5, 5, 5) and "clear_at" not in b, b
    ids = [5000 + i for i in r["bodies"]]
    g.W.building(31, "Stockpile", g.to({"settings": {"flags": {"corpses": False, "refuse": True}}}))
    g.W.building(32, "Coffin")
    g.W.building(33, "Stockpile", g.to({"settings": {"flags": {"corpses": False, "refuse": False}}}))
    for i, x in zip(ids, (31, 32, 33, 80), strict=False):
        g.W.at[i].x = x
    g.W.corpses[4].flags.garbage_collect = True
    g.W.run(50)
    b = g.told()["bodies"]
    assert (b["stored"], b["buried"], b["left"], b["outside"], b["gone"]) == (1, 1, 1, 1, 1) and "clear_at" not in b, b
    g.W.at[ids[2]].x = 31
    g.W.run(50)
    assert g.told()["bodies"]["clear_at"] and g.told()["bodies"]["laid"] == 5
    g = Game()
    g.W.no_corpse = True
    g.ask("bodies")
    g.W.run(100)
    assert g.told()["bodies"]["laid"] == 0
    g = Game()
    g.W.fewer = 3
    r = g.ask("bodies", count=5)
    assert r["ok"] is False and len(g.gone()) == 3, r


@test("a look that breaks: twenty in a row, then no more of them, and told; one that worked in between counts anew")
def _():
    g = Game()
    r = g.ask("thief")
    u = g.W.units[r["units"][0]]
    real = g.W.env.dfhack.units.isActive
    g.lua.execute("local W = ... W.good = W.env.dfhack.units.isActive W.env.dfhack.units.isActive = function() error('no such field') end", g.W)
    g.W.run(19 * 50)
    assert "no such field" in g.told()["error"] and g.told().get("broken") is None
    g.W.env.dfhack.units.isActive = real
    u.pos.x += 3
    g.W.run(50)
    assert g.told()["thief"]["moved"] == 3
    g.lua.execute("local W = ... W.env.dfhack.units.isActive = function() error('no such field') end", g.W)
    g.W.run(20 * 50)
    assert g.told()["broken"] is True and len(py(g.W.timers) or []) == 0, "no more looks"
    import scenario_defs as SD
    import scenario_dangers as SDA
    from types import SimpleNamespace as NS
    for kind in ("fire", "thief", "patient", "bodies"):
        tr = NS(last={"dangers_told": g.told()}, staged=[1], over={}, day=lambda *_a: 20)
        assert SDA.KINDS[kind](tr, SD.SCENARIOS["patient"]["rule"], True)[0] == "void", kind


# --- between two dangers -------------------------------------------------------------------------------------------

@test("tidy: the named ones off the map, the dead left alone; all: what is loose too, not the hidden, the caged or what is sealed below")
def _():
    g = Game()
    a, b, hid, caged, below = (g.W.unit(i, 80) for i in (950, 951, 952, 953, 954))
    hid.flags1.hidden_in_ambush = caged.flags1.caged = True
    below.pos.x = 30
    g.W.T.group = g.lua.eval("function(p) return p.x == 30 and 9 or p.x < 50 and 1 or 2 end")
    g.W.dead[951] = True
    r = g.ask("tidy", ids=[950, 951, 3, 12345])
    assert r["ok"] and [x["id"] for x in r["removed"]] == [950, 3] and r["n"] == 2 and g.gone() == [950, 3], r
    assert g.W.siege_ended is True
    g.W.unit(960, 81)
    r = g.ask("tidy", ids=[], all=True)
    assert [x["id"] for x in r["removed"]] == [960], r
    assert g.ask("tidy", ids=[952, 953])["n"] == 2, "by name: whatever it is"


@test("tidy ends the danger's looks and those of `how`: nothing is polled through the quiet season after")
def _():
    g = Game()
    g.ask("thief")
    g.W.start(g.to([907]))
    g.W.run(200)
    assert g.how()["ticks"] == 200 and g.told()
    g.ask("tidy", ids=[], dry=True)
    assert g.how(), "dry changes nothing"
    g.ask("tidy", ids=[])
    assert g.how() is None and g.told() is None
    g.W.run(200)
    assert not py(g.W.timers), "no timer left"


@test("save: DFHack's quicksave asked for, once; while the game saves, or refuses: told")
def _():
    g = Game()
    assert g.ask("save") == {"ok": True, "requested": True} and g.W.cmd == "quicksave"
    assert "is saving" in g.ask("save")["error"]
    g = Game()
    g.W.save_fails = True
    assert g.ask("save")["error"] == "quicksave: World and map aren't loaded."


@test("gates: every gated surface way in, never a cavern's; one that sticks is told; not mapped, or no gate: refused")
def _():
    g = Game()
    r = g.ask("gates", shut=True)
    assert r["ok"] and r["entrances"] == [1, 4] and dict(g.W.shut.items()) == {1: True, 4: True} and g.W.kept, r
    assert g.ask("gates", shut=False)["ok"] and dict(g.W.shut.items()) == {1: False, 4: False}
    assert g.ask("gates", shut=True, ids=[4, 2])["entrances"] == [4] and dict(g.W.shut.items()) == {1: False, 4: True}
    g.W.stuck = 4
    assert "entrance 4 did not shut" in g.ask("gates", shut=True)["error"]
    g.W.gt.GATES.entrances = g.to([{"id": 2, "kind": "cavern", "equipment": [{"id": 5}]}])
    assert "no gate" in g.ask("gates")["error"]
    g.W.gt.GATES.scanned = False
    assert "not mapped" in g.ask("gates")["error"]


@test("facts: none before anything is staged, none from another save's future; no look once the fort is left")
def _():
    g = Game()
    assert g.told() is None and g.how() is None
    g.ask("thief")
    g.W.start(g.to([901]))
    g.W.run(100)
    g.W.tick = 4000
    assert g.told() is None and g.how() is None
    g.W.tick, g.W.loaded = 6000, False
    g.W.run(100)
    assert not py(g.W.timers)


# --- how -----------------------------------------------------------------------------------------------------------

@test("how: the first blow (together, armed, squads, foes, civilians), the most, the ticks alone, the alarm, the refuge, the shut gates")
def _():
    g = Game(8)
    W = g.W
    for i, sq in ((5, 1), (6, 1), (7, 2)):
        g.men[i - 1].military.squad_id = sq
    W.armed[5] = W.armed[6] = "axe"
    foe, foe2 = W.unit(950, 45), W.unit(951, 47)
    W.rows = g.to([{"id": 1, "kind": "stair", "shut": False}, {"id": 2, "kind": "cavern", "shut": False}])
    W.start(g.to([950, 951]))
    W.run(60)
    h = g.how()
    assert h["nearest"] == 45 - 17 and "contact" not in h and h["shut"] == 0 and h["ends"] in ([], {}), h
    W.alarm = True
    W.rows[1].shut = True
    g.men[7].pos.x = 55                                # (one civilian outside when it sounds)
    W.run(20)
    h = g.how()
    assert h["alarm"]["outside"] == 1 and 60 <= h["alarm"]["after"] <= 80 and h["refuge"] == {"most": 2, "of": 5}, h
    g.men[7].pos.x = 17
    g.men[4].pos.x = 44                                # one alone against him
    W.run(50)
    alone = g.how()
    assert alone["contact"]["together"] == 1 and 40 <= alone["alone"] <= 60, alone
    g.men[5].pos.x, g.men[6].pos.x = 43, 42
    W.run(50)
    h = g.how()
    assert h["most"] == 3 and h["alone"] <= alone["alone"] + 10 and h["contact"] == alone["contact"], h
    assert h["contact"] == {"after": h["contact"]["after"], "together": 1, "armed": 1, "squads": 1, "foes": 2, "civilians": 0}, h
    foe2.pos.x = 11                                    # among the civilians, no soldier near
    W.run(20)
    assert g.how()["civilian"]["soldiers"] == 0
    W.rows[1].shut = False
    W.run(20)
    h = g.how()
    assert h["opened"] == 1 and h["shut"] >= 100 and h.get("errors") is None, h
    assert foe.id == 950 and json.dumps(h)


@test("how: who ended each: a soldier's axe, an archer, a trap, the cage, a citizen, a bolt without a name, a stranger, nobody known")
def _():
    g = Game(8)
    W = g.W
    g.men[4].military.squad_id = g.men[5].military.squad_id = 1
    W.armed[5], W.armed[6] = "axe", "bow"
    cause = {n: i for i, n in enumerate(TYPES["death_type"]["v"])}
    fates = [("STRUCK_DOWN", 5, "soldier"), ("STRUCK_DOWN", 6, "archer"), ("SHOT", 5, "archer"), ("TRAP", -1, "trap"), ("SPIKE", 5, "trap"),
             ("STRUCK_DOWN", 3, "citizen"), ("SHOT", -1, "archer"), ("STRUCK_DOWN", 990, "other"), ("STRUCK_DOWN", -1, "unknown"), (None, -1, "unknown")]
    W.unit(990, 200)
    want: dict = {}
    for i, (c, who, how) in enumerate(fates):
        u = W.unit(950 + i, 80)
        if c:
            W.incidents[i] = g.to({"death_cause": cause[c], "criminal": who})
            u.counters.death_id = i
        W.dead[950 + i] = True
        want[how] = want.get(how, 0) + 1
    W.unit(970, 80).flags1.caged = True
    W.start(g.to([*range(950, 960), 970]))
    W.run(100)
    h = g.how()
    assert h["ends"] == {**want, "caged": 1} and h["causes"]["STRUCK_DOWN"] == 5, h
    W.run(1000)
    assert g.how()["ends"] == h["ends"], "each once"


@test("how: a list that grows (a siege's ids); a staged citizen is an enemy, not one of the fort; looks that break stop after twenty")
def _():
    g = Game()
    W = g.W
    W.list = g.to([])
    W.How.begin(g.lua.eval("function(W) return function() return W.list end end")(W), W.T)
    W.run(100)
    assert "nearest" not in g.how()
    g.men[2].pos.x = 13
    W.list = g.to([3])                                 # (as a berserk one: beside 2, 4 and 5)
    g.men[1].pos.x = 14
    W.run(60)
    h = g.how()
    assert h["nearest"] == 0 or h["nearest"] == 1, h
    assert h["civilian"] and "contact" not in h, h
    g.lua.execute("local W = ... W.T.outside = nil W.T.entrances = function() error('gone') end", W)
    W.run(3000)
    h = g.how()
    assert h["errors"] == 20 and "gone" in h["error"] and not py(W.timers), h


# --- the siege's parts for a long game -----------------------------------------------------------------------------------

SIEGE = borrow("test_1092_real_siege")


def siege():
    lua, W, stage = SIEGE["world"]()
    lua.execute("local W = ... W.env.dfhack.isMapLoaded = function() return true end", W)
    return lua, W, stage


@test("siege: dig_days is written and the old one told; not a number: refused; unasked, the save's own stays")
def _():
    need_lua()
    _lua, W, stage = siege()
    W.diff.invader_vertical_dig_day_delay = 30
    assert stage(dig_days="soon")["rejected"] and stage(dig_days=-1)["rejected"] and W.diff.siege_frequency == 25
    r = stage(dig_days=0)
    assert r["ok"] and r["was"]["dig"]["down_after_days"] == 30 and W.diff.invader_vertical_dig_day_delay == 0, r
    _lua, W, stage = siege()
    W.diff.invader_vertical_dig_day_delay = 30
    assert stage()["ok"] and W.diff.invader_vertical_dig_day_delay == 30


@test("siege: ids are the besiegers seen; end_run ends it, whatever stands, and another can be asked for once they are gone")
def _():
    need_lua()
    lua, W, stage = siege()
    assert not py(W.env.ids())
    W.env.end_run()                                    # (nothing under way: no error)
    assert stage()["ok"]
    W.invade(True)
    W.unit(1, 2, 1), W.unit(2, 5, 2)
    W.g.world.units.active.insert(W.g.world.units.active, "#", lua.eval("{id = 99, race = 5, invasion_id = -1, pos = {x=1,y=0,z=0}, flags1 = {}}"))
    W.run(100)
    assert sorted(py(W.env.ids())) == [1, 2]
    assert stage()["rejected"]
    W.env.end_run()
    assert py(W.env.facts())["state"] == "over"
    assert "under way" in stage()["error"], "they still stand there"
    W.run(300)
    assert not [t for t in py(W.timers) or []], "no look any more"
    for i in range(2):
        W.g.world.units.active[i].active = False
    assert stage()["ok"], "DF's own record may stay marked as active: nobody of it is here"


@test("siege: end_run lets the hold go at once")
def _():
    need_lua()
    _lua, W, stage, kill, held = SIEGE["hold_world"]()
    assert stage(hold="inside")["ok"]
    W.invade(True)
    W.unit(1, 2, 1)
    W.run(100)
    assert not kill(1)["ok"]
    W.env.end_run()
    assert kill(1)["ok"] and held() == {21} and W.back() == (True, True)


@test("siege: after a load it goes on with what was counted, only with somebody of it alive on the map; the dead and other invasions are none")
def _():
    need_lua()
    lua, W, stage = siege()
    assert stage()["ok"]
    W.invade(True)
    W.unit(1, 2, 1), W.unit(2, 5, 2)
    W.alarm = True
    W.run(300)
    f = py(W.env.facts())
    assert f["total"] == 2 and f["arrived"], f

    def opened(alive):
        lua2, W2, _s = siege()
        W2.tick = W.tick
        W2.invade(True)
        for i in alive:
            W2.unit(i, 2, 1)
        W2.g.world.units.active.insert(W2.g.world.units.active, "#", lua2.eval("{id = 99, race = 5, invasion_id = 8, pos = {x=1,y=0,z=0}, flags1 = {}}"))
        to = lambda v: lua2.table_from({k: to(x) for k, x in v.items()} if isinstance(v, dict) else [to(x) for x in v]) if isinstance(v, (dict, list)) else v  # noqa: E731
        return W2, W2.env.resume(to(json.loads(json.dumps(f))), W2.tools)
    W2, r = opened([1, 2])
    assert r.ok and r.alive == 2 and r.what == "siege" and py(W2.env.facts())["sieges"] == 1, py(r)
    W2.unit(3, 5, 2)
    W2.run(100)
    f2 = py(W2.env.facts())
    assert f2["total"] == 3 and f2["state"] == "here" and f2["arrived"] == f["arrived"] and f2["alarm_at"] == f["alarm_at"] and "errors" not in f2, f2
    W2, r = opened([])
    assert r.ok is False and r.alive == 0 and "none of the army" in r.error and W2.env.facts() is None, py(r)
    assert W.env.resume(lua.table_from({"state": "waiting"}), W.tools).rejected


@test("siege: the inside not known for long while the army is here is counted; before it came it is not")
def _():
    need_lua()
    _lua, W, stage = siege()
    G = W.gates.GATES
    G.scanned, G.inside, there = False, None, G.inside        # (0.119: just loaded, no map yet; an old one would hold)
    assert stage()["ok"]
    W.run(500)
    assert py(W.env.facts())["unread_for"] == 0
    W.invade(True)
    W.unit(1, 2, 1)
    W.run(300)
    G.scanned, G.inside = True, there
    W.run(300)
    f = py(W.env.facts())
    assert f["unread_for"] == 300 and f["total"] == 1 and "errors" not in f, f


# --- run --how --------------------------------------------------------------------------------------------------------------

@test("run --how: every look and the staging ask for it, the numbers are in the result; without it nothing is asked")
def _():
    import scenario_bench as SB
    long = borrow("test_110_gauntlet_long")
    NS, SF = long["NS"], long["SF"]
    for how in (True, False):
        with NS["World"]() as w, contextlib.redirect_stdout(io.StringIO()):
            w.story = SF.LongFake()
            w.story.begin_part("goblins")
            old, stop, real = SB.ROOT, NS["FakeProc"].kill, SB.Play

            def kill(p):
                stop(p)
                if p.pid == 4242:
                    w.running = []            # noqa: B023
            SB.ROOT, NS["FakeProc"].kill = w.slot.resolve(), kill
            SB.Play = lambda *a: real(*a, sleep=lambda _s: None, log=long["quiet"])            # noqa: B023
            try:
                code = SB.main(["run", "--scenario", "goblins", "--slot-dir", str(w.slot), "--game-dir", str(w.game), "--save", "region4",
                                "--out", str(w.dir / "o.json"), *(["--how"] if how else [])])
            finally:
                SB.ROOT, NS["FakeProc"].kill, SB.Play = old, stop, real
            r = json.loads((w.dir / "o.json").read_text(encoding="utf-8"))
            assert code == 0 and r["outcome"] == "pass", (r["reasons"], r.get("trouble"))
            asked = [q.get("how") for op, q in w.story.said if op in ("goblins", "watch")]
            assert all(asked[:-1]) if how else not any(asked), asked
            assert not how or r["how"]["contact"]["together"] == 3 and r["how"]["ends"], r.get("how")


@test("the feature: `how` begins with the staging, follows a siege by its growing list, and is told only when asked")
def _():
    need_lua()
    ask, w, _to = borrow("test_1071_bench", WORLD=None)["lua_world"]()
    w.run(r"""local env = ... local old = env.reqscript
      local how = {begin = function(ids, T) env.began = {ids = ids, T = T} end, facts = function() return {ticks = 5} end}
      local siege = {stage = function() return {ok = true, what = 'siege', units = {}} end, ids = function() return {1} end, facts = function() end,
                     resume = function(f, tools) env.resumed = {f = f, tools = tools} return {ok = true, what = 'siege', units = {}, alive = 3} end}
      local dang = {stage = function(op, a, dry, T) env.asked = {op = op, a = a, dry = dry, T = T} return {ok = true, units = {7}} end, facts = function() return {op = 'thief'} end}
      env.reqscript = function(n) return ({['ai-scenario-how'] = how, ['ai-scenario-siege'] = siege, ['ai-scenario-dangers'] = dang})[n] or old(n) end""", w.env)
    e = w.env
    assert ask("goblins", args={"count": 2})["ok"] and e.began is None
    w.danger[901] = w.danger[902] = False
    r = ask("thief", args={"kind": "thief"}, how=True)
    assert r["ok"] and e.asked.op == "thief" and e.asked.a.kind == "thief" and e.began.ids[1] == 7 and e.began.T.entrances, r
    assert ask("tidy", args={"ids": [1]}, dry=True)["ok"] and e.asked.dry is True
    r = ask("siege_resume", args={"siege": {"first_id": 7}}, how=True)
    assert r["ok"] and r["alive"] == 3 and e.resumed.f.first_id == 7 and e.resumed.tools.mark and callable(e.began.ids), r
    r = ask("watch", units=[], how=True, dangers=True)
    assert r["how"] == {"ticks": 5} and r["dangers_told"] == {"op": "thief"}
    assert "how" not in ask("watch", units=[])


if __name__ == "__main__":
    finish()
