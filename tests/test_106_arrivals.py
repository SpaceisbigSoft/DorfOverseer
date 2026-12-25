"""(0.106) The game's own watch for beasts, the standing work leash, the full moon's curfew.

    python tests/test_106_arrivals.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, skip, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
from digest import normalize  # noqa: E402
import planner_near_gates as NG  # noqa: E402
from features import f_arrivals as FA  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

C = json.loads((ROOT / "tests/fixtures/f106/arrivals_c_cyclops.json").read_text(encoding="utf-8"))
CFG = {**PLANNER_CONFIG, **FA.CONFIG, "arrivals_leash_on": True}
SET = {"watch": True, "curfew": True, "gates": True, "curfew_min": 30, "curfew_radius": 25, "on": True}


def arr(**kw):
    return {**SET, "seen": [], "logs_near": 100, "leash": {"on": False}, "moon": {"phase": 3, "on": False}, **kw}


def st(near=None, a=None, pop=80, year=253, tick=50000, **kw):
    s = {"date": {"year": year, "tick": tick}, "dwarves": {"total": pop}, "settings": {"traits": {}}, "wealth": 1000,
         "others_on_map": {"threats": []}, "military": {"squads": []}, "wall_time": 1e6,
         "near_gates": near or {"on": False, "radius": 25, "far": []}, **kw}
    out = normalize(s)
    if a is not None:
        out["arrivals"] = a
    return out


def run(s, memory=None, cfg=None):
    props, notes = [], []
    NG._near_gates_rule(s, memory if memory is not None else Memory(), cfg or CFG, props, notes)
    return [p.action for p in props], notes


# --- the leash ------------------------------------------------------------------------------

@test("C, autumn 252 (real state): the leash is taken up before the Cyclops; every place its four victims died is past it")
def _():
    s = st(near=C["state"]["near_gates"], a=arr(logs_near=133), pop=C["state"]["dwarves"]["total"],
           wealth=C["state"]["wealth"], year=252, tick=C["state"]["date"]["tick"])
    assert s["date"]["tick"] < C["cyclops"]["tick"]
    a, _n = run(s)
    assert a == [{"type": "arrivals_leash", "on": True, "radius": 40, "wood": False}], a
    g = C["gate"]
    for name, _t, x, y, _z in C["victims"]:
        assert max(abs(x - g["x"]), abs(y - g["y"])) > 40, name


@test("leash: not in a small quiet fort, not without the game's section, not switched off; by citizens; a season after a danger")
def _():
    assert run(st(a=arr(), pop=50))[0] == []
    assert run(st(pop=90))[0] == []
    assert run(st(a=arr(), pop=90), cfg={**CFG, "arrivals_leash_on": False})[0] == []
    assert run(st(a=arr(), pop=70))[0][0]["type"] == "arrivals_leash"
    m = Memory()
    now = 253 * 403200 + 50000
    m.near_gates_seen = {"any_last": now - 80 * 1200}
    assert run(st(a=arr(), pop=50), m)[0][0]["type"] == "arrivals_leash"
    assert run(st(a=arr(), pop=15), m)[0] == []
    m.near_gates_seen = {"any_last": now - 85 * 1200}
    assert run(st(a=arr(), pop=50), m)[0] == []


@test("leash: on as wanted: nothing; three days on, looked over; a danger draws it in to 25")
def _():
    now = 253 * 403200 + 50000
    near = {"on": True, "radius": 40, "far": []}
    lea = {"on": True, "radius": 40, "wood": False, "tick": now - 1000}
    assert run(st(near=near, a=arr(leash=lea)))[0] == []
    assert run(st(near=near, a=arr(leash={**lea, "tick": now - 3601})))[0][0]["type"] == "arrivals_leash"
    titan = {"id": 9, "name": "Titan", "kinds": ["Titan"], "great_danger": True, "layer": "upper_levels",
             "size": 1000000, "can_reach_dwarves": True, "pos": {"x": 1, "y": 1, "z": 170}}
    a, _n = run(st(near=near, a=arr(leash=lea), others_on_map={"threats": [titan]}))
    assert a == [{"type": "near_gates", "on": True, "radius": 25}], a


@test("logs never run out: few within reach, or uncounted -> the cutters free at once; called back only at the higher mark")
def _():
    now = 253 * 403200 + 50000
    near = {"on": True, "radius": 40, "far": []}
    lea = {"on": True, "radius": 40, "wood": False, "tick": now}
    for n in (30, 0, None):
        a, notes = run(st(near=near, a=arr(leash=lea, logs_near=n)))
        assert a and a[0]["wood"] is True, (n, a)
        assert any("wood cutters" in x for x in notes)
    free = {**lea, "wood": True}
    assert run(st(near=near, a=arr(leash=free, logs_near=45)))[0] == []
    assert run(st(near=near, a=arr(leash=free, logs_near=60)))[0][0]["wood"] is False


@test("leash: one that failed in the game is let be for days; the curfew's burrow is never loosened from here")
def _():
    now = 253 * 403200 + 50000
    a, notes = run(st(a=arr(leash={"on": False, "failed": "no rock", "tick": now - 1200})))
    assert a == [] and any("no rock" in n for n in notes)
    assert run(st(a=arr(leash={"on": False, "failed": "no rock", "tick": now - 4000})))[0]
    own = {"on": True, "radius": 25, "far": []}
    assert run(st(near=own, a=arr(moon={"phase": 27, "on": True}), pop=50))[0] == []


@test("settings: told to the game when they differ, and off when the feature is off; the Rules' gates kept")
def _():
    off = {"watch": False, "curfew": False, "on": False, "seen": []}
    a, _n = run(st(a=off, pop=30))
    assert a == [{"type": "arrivals_set", "watch": True, "curfew": True, "gates": True, "curfew_min": 30, "curfew_radius": 25}], a
    assert run(st(a=arr(on=False), pop=30))[0][0]["type"] == "arrivals_set"          # its timer died: started again
    a, _n = run(st(a=arr(), pop=90), cfg={**CFG, "arrivals_on": False})
    assert [x["type"] for x in a] == ["arrivals_set"] and a[0]["watch"] is False and a[0]["curfew"] is False
    assert run(st(a={**arr(), **a[0], "on": False}, pop=90), cfg={**CFG, "arrivals_on": False})[0] == []
    assert run(st(a=arr(), pop=30, settings={"traits": {}, "gate_lever": False}))[0][0]["gates"] is False


@test("the alarm the watch raised is the AI's own; the player's isn't; the journal reads seen, alarm, shut, all inside")
def _():
    m = Memory()
    s = st(a=arr(alarm={"tick": 253 * 403200 + 49000, "name": "Cyclops"}), civ_alert=True)
    assert FA.adopt_alarm(s, m) and m.ai_alert_raised is True and m.alarm_gov["on"]["cause"] == "reach"
    assert not FA.adopt_alarm(s, m)
    m2 = Memory()
    assert not FA.adopt_alarm(st(a=arr(), civ_alert=True), m2) and not m2.ai_alert_raised
    m.ext = {}
    row = {"id": 5, "name": "Cyclops", "kind": "semi-megabeast", "came": 1000, "surface_tick": 1000, "alarm_tick": 1000,
           "alarm_by": "the watch", "outside_at": 3}
    s["arrivals"]["seen"] = [row]
    j = FA.journal(s, m)
    assert len(j) == 1 and j[0]["after"] == {"alarm": 0} and FA.journal(s, m) == []
    row.update(shut_tick=1400, inside_tick=1600)
    j = FA.journal(s, m)
    assert j[0]["after"] == {"alarm": 0, "shut": 400, "inside": 600}, j


# --- the game's side ------------------------------------------------------------------------

FAKE = r"""
local src, gsrc, nsrc, csrc = ...
local W = {site = {}, citizens = {}, units = {}, timers = {}, burrow = nil, tiles = {}, alarms = 0, recalls = 0,
           below = 0, dropped = 0, fill = 0, cmds = {}, rock = true, wood = {}, halted = false, ground = 160}
local env = setmetatable({}, {__index = _G})
W.env = env
env._G = env
env.CR_OK = 0
env.COLOR_YELLOW, env.COLOR_GREEN = 1, 2
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {
  unit = {find = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end},
  building = {find = function(id) return W.b[id] end},
  building_type = {TradeDepot = 5, Well = 6, Civzone = 8}, civzone_type = {WaterSource = 3}, announcement_type = {CANCEL_JOB = 4},
  job_type_class = {Digging = 1},
  job_type = {[1] = 'GatherPlants', [2] = 'Rest', [3] = 'DrinkItem', PullLever = 9, attrs = {[1] = {type = 0}, [7] = {type = 1}}}, unit_labor = {CUTWOOD = 'cut', HAUL_WOOD = 'haul'},
  global = {cur_year = 252, cur_year_tick = 0, plotinfo = {alerts = {civ_alert_idx = 0}},
            world = {status = {announcements = {}}, jobs = {list = {}}, units = {active = W.units}, buildings = {all = {}}, items = {other = {CORPSE = {}, WOOD = W.wood}}}}}
W.b = {[7] = {id = 7, door_flags = {closed = false, forbidden = false}, jobs = {}}}
local function k(p) return p.x .. ',' .. p.y .. ',' .. p.z end
-- (burrow.cpp get_burrow: userdata is the burrow, any text or number that reads as text a NAME)
local function plugin_burrow(b)
  if type(b) == 'table' and b == W.burrow then return b end
  if (type(b) == 'string' or type(b) == 'number') and W.burrow and W.burrow.name == tostring(b) then return W.burrow end
  error("bad argument #1 to '?' (invalid burrow specifier or burrow not found)")
end
local PB = {
  burrow_tiles_add = function(b, t) plugin_burrow(b); W.rock_in = W.rock; table.insert(W.cmds, 'add ' .. table.concat(t, ' ')) end,
  burrow_tiles_remove = function(b, t) plugin_burrow(b); table.insert(W.cmds, 'remove ' .. table.concat(t, ' ')) end,
  burrow_tiles_box_add = function(b, r) plugin_burrow(b)
    for z = r.z1, r.z2 do for y = r.y1, r.y2 do for x = r.x1, r.x2 do W.tiles[k({x = x, y = y, z = z})] = true end end end end,
}
env.require = function(n)
  if n == 'plugins.burrow' then if W.no_plugin then error('no plugin') end return PB end
  if n == 'utils' then return {listpairs = function(l) return ipairs(l) end} end
  error('no ' .. n)
end
env.dfhack = {
  isMapLoaded = function() return W.unloaded ~= true end,
  timeout = function(n, _, f) table.insert(W.timers, {at = env.df.global.cur_year_tick + n, f = f}); return #W.timers end,
  timeout_active = function(id, ...)
    if select('#', ...) > 0 and W.timers[id] then W.timers[id].f = nil end
    return W.timers[id] and W.timers[id].f or nil
  end,
  gui = {showAnnouncement = function() end},
  -- (as DFHack's Job.cpp: removeWorker answers false for a job with no building, as gathering is)
  job = {removeJob = function(j)
           j.gone = true
           for _, u in ipairs(W.units) do if u.job.current_job == j then u.job.current_job = nil; W.dropped = W.dropped + 1 end end
           return true end,
         removeWorker = function(j) return false end},
  persistent = {getSiteData = function(key, d) local v = W.site[key]; if v == nil then return d end return v end,
                saveSiteData = function(key, v) W.site[key] = v end},
  items = {getPosition = function(it) return it.pos.x, it.pos.y, it.pos.z end},
  maps = {getTileSize = function() return 288, 288, 190 end,
          getTileFlags = function(p) return {outside = p.z >= W.ground, light = p.z >= W.ground, feature_global = p.z >= 114 and p.z <= 146} end},
  burrows = {clearTiles = function() W.tiles, W.rock_in = {}, false end,
             setAssignedTile = function(_, p, on) W.tiles[k(p)] = on or nil end,
             isAssignedTile = function(_, p) return W.tiles[k(p)] or W.rock_in or false end,
             setAssignedUnit = function(b, u, on)
               u.burrows = on and {b.id} or {}
               for i = #(b.units or {}), 1, -1 do if b.units[i] == u.id then table.remove(b.units, i) end end
               if on and b.units then table.insert(b.units, u.id) end end},
  units = {},
}
local D = env.dfhack.units
D.getCitizens = function() return W.citizens end
D.isCitizen = function(u) return u.citizen == true end
D.getReadableName = function(u) return u.name or 'a unit' end
for _, n in ipairs({'isDead', 'isFortControlled', 'isTame', 'isForgottenBeast', 'isTitan', 'isMegabeast', 'isGreatDanger', 'isDemon',
                    'isDanger', 'isSemiMegabeast', 'isNightCreature', 'isHidden', 'isChild', 'isBaby', 'isOwnCiv', 'isAnimal'}) do
  D[n] = function(u) return u[n] == true end
end
D.isSane = function(u) return u.mad ~= true end
local function load_mod(text, name)
  local e = setmetatable({}, {__index = env})
  assert(load(text, name, 't', e))()
  return e
end
local mods = {}
env.reqscript = function(n) if mods[n] then return mods[n] end error('no ' .. n) end
mods['ai-society'] = {find_burrow = function() return W.burrow end,
  new_burrow = function(name) W.burrow = {id = 3, name = name, block_x = {1}, units = {}}; return W.burrow end, is_patient = function(u) return u.sick == true end,
  fill_shelter = function() W.fill = W.fill + 1; return 500 end,
  ai_alarm_mine = function() return env.df.global.plotinfo.alerts.civ_alert_idx ~= 0 end}
mods['ai-status'] = {is_halted = function() if W.unread then error('unread') end return W.halted end}
mods['ai-killers'] = {is_held = function() return false end}
mods['ai-mission-way'] = {mission_held = function() if W.no_mission then error('unread') end return false end}
mods['ai-threats'] = {were_cursed = function() return false end, citizens_in_caverns = function() local t = {}; for i = 1, W.below do t[i] = W.citizens[i] or {id = -i} end return t end}
mods['ai-bridge'] = {
  layers_summary = function() return {{name = 'Cavern1', z_top = 146, z_bottom = 123}, {name = 'Cavern2', z_top = 118, z_bottom = 114},
                                      {name = 'Underworld', z_top = 4, z_bottom = 0}} end,
  act_civ_alert = function() W.alarms = W.alarms + 1; env.df.global.plotinfo.alerts.civ_alert_idx = 1; return {ok = true, on = true} end,
  act_seal_cavern = function(a) W.recalls = W.recalls + 1; W.recall = a; return {ok = true, below = W.below} end}
local M = load_mod(gsrc, 'ai-gates')
mods['ai-gates'] = M
M.ai_halted = function() return W.halted end
M.brain_away = function() return false end
M.lure_holds = function() return {} end
M.seal_holds = function() return {ids = {}, levers = {}} end
M.entrance_gate_ids = function() return {[7] = true} end
M.gates_restore = function() end
M.gates_persist = function() end
M.check = function() end
M.piece_shut = function(g, b) return b.door_flags.forbidden end
M.lock_gate = function(b, on) b.door_flags.forbidden = on; return true end
M.GATES = {scanned = true, armed = false, closed = {}, opening = {}, inside = {}, clear_looks = {},
  entrances = {{id = 1, kind = 'surface', x = 108, y = 149, z = 170, outs = {}, equipment = {{id = 7, kind = 'hatch'}}}}}
W.G = M
mods['ai-near-gates'] = load_mod(nsrc, 'ai-near-gates')
W.N = mods['ai-near-gates']
mods['ai-gate-call'] = load_mod(csrc, 'ai-gate-call')
W.F = load_mod(src, 'ai-feat-arrivals')
function W.reload() W.F = load_mod(src, 'ai-feat-arrivals'); W.F.FEATURE.on_load() end
function W.unit(t)
  t.pos = {x = t.x, y = t.y, z = t.z}
  t.flags1 = {caged = t.caged or false, chained = false}
  t.enemy = {normal_race = t.were and 5 or -1}
  t.race, t.mood, t.burrows = 1, -1, {}
  t.counters2 = {thirst_timer = 0, hunger_timer = 0}
  t.military = {squad_id = t.squad or -1}
  t.job = {current_job = t.busy and {job_type = 1, pos = {x = t.x, y = t.y, z = t.z}} or nil}
  t.status = {labors = {cut = t.cut or false, haul = t.haul or false}}
  table.insert(W.units, t)
  if t.citizen then table.insert(W.citizens, t) end
  return t
end
function W.home(u)
  W.G.GATES.inside[(100 * 4096 + 1) * 4096 + 1] = true
  u.pos.x, u.pos.y, u.pos.z = 1, 1, 100
end
function W.run(to)
  while true do
    local best
    for _, t in ipairs(W.timers) do if t.f and t.at <= to and (not best or t.at < best.at) then best = t end end
    if not best then break end
    env.df.global.cur_year_tick = best.at
    local f = best.f
    best.f = nil
    f()
  end
  env.df.global.cur_year_tick = to
end
function W.live() local n = 0; for _, t in ipairs(W.timers) do if t.f then n = n + 1 end end return n end
function W.arm(o)
  o = o or {}
  return W.F.FEATURE.actions.arrivals_set({watch = o.watch ~= false, curfew = o.curfew == true, gates = o.gates ~= false,
                                          curfew_min = 1, curfew_radius = 25})
end
return W
"""


def world(tick=281000):
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L = LuaRuntime(unpack_returned_tuples=True)
    W = L.execute(FAKE, module_src("ai-feat-arrivals.lua"), module_src("ai-gates.lua"), module_src("ai-near-gates.lua"),
                  module_src("ai-gate-call.lua"))
    W.env.df["global"].cur_year_tick = tick
    return L, W, (lambda **kw: W.unit(L.table_from(kw)))


def rep(W):
    return W.F.FEATURE.sections.arrivals(None)


Y = 252 * 403200


@test("C's Cyclops replayed in the game's side: alarm within one look of its coming (the brain's first decision: 65 ticks), "
      "jobs far outside dropped, the gate watcher armed, a semi-megabeast's gates left to it, all inside logged")
def _():
    L, W, unit = world()
    c = C["cyclops"]
    men = [unit(id=100 + i, citizen=True, busy=True, x=x, y=y, z=z) for i, (_n, _t, x, y, z) in enumerate(C["victims"])]
    assert W.arm().ok
    W.run(c["tick"] - 1)
    assert W.alarms == 0
    unit(id=c["id"], isDanger=True, isSemiMegabeast=True, x=c["x"], y=c["y"], z=c["z"], name="Cyclops")
    W.run(c["tick"] + 50)
    r = rep(W).seen[1]
    assert W.alarms == 1 and r.alarm_by == "the watch" and 0 <= r.alarm_tick - Y - c["tick"] <= 50, r.alarm_tick
    assert W.dropped == 4 and r.outside_at == 4 and W.G.GATES.armed and r.gates_over == "left to the gate watcher"
    assert not W.b[7].door_flags.forbidden
    for m in men:
        W.home(m)
    W.run(c["tick"] + 200)
    r = rep(W).seen[1]
    assert r.inside_tick and r.civilians_tick and W.alarms == 1 and len(list(rep(W).seen.values())) == 1


@test("a titan: the gate shut on arrival with nobody near; with one 60 tiles out it waits until she is in; one too far to "
      "make it doesn't hold it; opened again by the planner it is left open")
def _():
    L, W, unit = world(1000)
    W.arm()
    W.run(1100)
    unit(id=9, isTitan=True, isGreatDanger=True, isDanger=True, x=0, y=149, z=170, name="Titan")
    W.run(1200)
    assert W.b[7].door_flags.forbidden and rep(W).seen[1].shut_tick
    L, W, unit = world(1000)
    W.arm()
    her = unit(id=1, citizen=True, x=168, y=149, z=170)
    W.run(1100)
    unit(id=9, isTitan=True, isGreatDanger=True, isDanger=True, x=0, y=149, z=170, name="Titan")
    W.run(1600)
    assert not W.b[7].door_flags.forbidden and rep(W).seen[1].waited_for == 1
    o = rep(W).seen[1].open_for                       # (0.109.2) whom the open gate waits for
    assert o.civilians == 1 and o.soldiers == 0 and o.civilians_until >= 400 and o.soldiers_until is None
    W.home(her)
    W.run(1700)
    r = rep(W).seen[1]
    assert W.b[7].door_flags.forbidden and r.shut_tick and r.inside_tick and r.gates[1].beast == 108
    W.G.GATES.closed = L.table()
    W.b[7].door_flags.forbidden = False
    W.run(4000)
    assert not W.b[7].door_flags.forbidden
    m = W.F.may_shut
    row = lambda d: L.table_from([L.table_from({"d": d})])  # noqa: E731
    assert m(row(90), 108, 0) and not m(row(60), 108, 0) and m(row(60), 108, 1501) and not m(row(20), 108, 9000)


@test("cavern beasts: recall alone, no alarm, no gate; the underworld's demons: nothing; hidden on the surface: once it shows")
def _():
    L, W, unit = world(1000)
    W.arm()
    W.run(1100)
    W.below = 3
    unit(id=5, isDemon=True, isGreatDanger=True, isDanger=True, isHidden=True, x=5, y=5, z=1)
    W.env.dfhack.maps.getTileFlags = L.eval("function(p) return {outside = p.z >= 160, light = p.z >= 160, "
                                          "feature_global = p.z <= 4 or (p.z >= 114 and p.z <= 146)} end")
    W.run(1300)
    assert W.recalls == 0 and W.alarms == 0
    unit(id=6, isForgottenBeast=True, isGreatDanger=True, isDanger=True, isHidden=True, x=5, y=5, z=116)
    W.run(1400)
    assert W.recalls == 1 and W.recall.recall_only and W.recall.z1 == 114 and W.recall.z2 == 146 and W.alarms == 0
    t = unit(id=7, isTitan=True, isGreatDanger=True, isDanger=True, isHidden=True, x=5, y=5, z=165)
    W.run(1500)
    assert W.alarms == 0 and not W.G.GATES.armed
    t.isHidden = False
    W.run(1550)
    assert W.alarms == 1 and W.recalls == 1


@test("a were hidden at the edge, and a guest who turns at the full moon: the alarm; a caged beast, one already here at the start: none")
def _():
    L, W, unit = world(278000)
    unit(id=1, isDanger=True, isSemiMegabeast=True, x=9, y=9, z=170)
    W.arm()
    guest = unit(id=2, x=100, y=149, z=170)
    unit(id=3, isDanger=True, isSemiMegabeast=True, caged=True, x=9, y=9, z=170)
    W.run(278040)
    W.run(278100)
    assert W.alarms == 0
    guest.isDanger, guest.enemy.normal_race = True, 5
    W.run(278350)
    assert W.alarms == 1
    L, W, unit = world(278000)
    W.arm()
    W.run(278050)
    unit(id=4, isDanger=True, isNightCreature=True, isHidden=True, x=0, y=60, z=164)
    W.run(278100)
    assert W.alarms == 1


@test("halted: nothing begun; a reload of the file keeps one timer; unload stops it; switched off, no timer")
def _():
    L, W, unit = world(1000)
    W.arm(L.table_from({"gates": False}))              # (the gate watcher's own timer not counted)
    W.run(1100)
    W.halted = True
    unit(id=1, isDanger=True, isSemiMegabeast=True, x=9, y=9, z=170)
    W.run(1300)
    assert W.alarms == 0
    W.reload()
    W.F.FEATURE.on_load()
    W.run(1400)
    assert W.live() == 1
    W.halted = False
    W.run(1500)
    assert W.alarms == 1                              # the beast still new to it
    W.F.FEATURE.on_unload()
    W.run(1700)
    assert W.live() == 0
    W.reload()
    assert W.live() == 1
    W.arm(L.table_from({"watch": False}))
    W.run(1900)
    assert W.live() == 0


@test("the moon: the 13 full moons and the 8 wild weres of the run by the formula")
def _():
    L, W, unit = world()
    starts = [29908, 60923, 91938, 122954, 153969, 184985, 216000, 247015, 278031, 309046, 340062, 371077, 402092]
    for t in starts:
        assert W.F.moon_phase(t + 1) == 27 and W.F.moon_phase(t - 2) == 26, t
    for t in (185000, 340100, 278045, 278079, 309079, 278050, 278067):
        assert W.F.moon_phase(t) == 27


@test("curfew with the leash on: past 25 tiles of open ground out of the burrow from phase 26, back at phase 2; the underground "
      "untouched, the freed cutters in and out again, the gate open, the leash refused meanwhile")
def _():
    L, W, unit = world(270000)
    cutter = unit(id=1, citizen=True, cut=True, x=140, y=149, z=170, busy=True)
    other = unit(id=2, citizen=True, x=140, y=149, z=170, busy=True)
    W.arm(L.table_from({"curfew": True}))
    r = W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40, "wood": True}))
    assert r.ok and r.exempt == 1 and len(cutter.burrows) == 0 and len(other.burrows) == 1, r.error
    assert list(W.cmds.values()) == ["add INSIDE", "remove LIGHT"] and W.burrow.name == "AI near gates"
    before = dict(W.tiles.items())
    assert len(before) > 81 * 81
    assert W.tiles["148,149,170"] and not W.tiles["149,149,170"]
    W.run(276000)
    assert dict(W.tiles.items()) == before
    W.run(277200)                                       # phase 26 from 276923
    assert rep(W).moon.on and not W.tiles["148,149,170"] and W.tiles["133,149,170"] and len(cutter.burrows) == 1
    assert W.dropped == 2 and not W.b[7].door_flags.forbidden and W.fill == 0
    assert W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40})).waiting
    W.run(281400)                                       # phase 2 from 281354
    mo = rep(W).moon
    assert not mo.on and mo.last.mode == "ring" and dict(W.tiles.items()) == before and len(cutter.burrows) == 0 and rep(W).leash.on


@test("curfew without a leash: its own burrow, let go after; the leash let go when halted; one the rock won't join is refused")
def _():
    L, W, unit = world(276000)
    a = unit(id=1, citizen=True, x=108, y=149, z=170)
    W.arm(L.table_from({"curfew": True}))
    W.run(277200)
    assert len(a.burrows) == 1 and W.site["ai-overseer/near-gates"].on
    W.run(281500)
    assert len(a.burrows) == 0 and not W.site["ai-overseer/near-gates"].on
    leash = W.F.FEATURE.actions.arrivals_leash
    assert leash(L.table_from({"on": True, "radius": 40, "dry_run": True})).ok and not W.site["ai-overseer/near-gates"].on
    assert leash(L.table_from({"on": True, "radius": 40})).ok and len(a.burrows) == 1
    W.halted = True
    W.run(281700)
    assert len(a.burrows) == 0 and rep(W).leash.let_go == "the AI is halted"
    W.halted, W.rock = False, False
    r = leash(L.table_from({"on": True, "radius": 40}))
    assert not r.ok and "rock" in r.error and len(a.burrows) == 0 and rep(W).leash.failed


@test("the leash lets go within 200 ticks of the sick, the moody, whoever another burrow has, and those below under a great "
      "beast (the recall takes nobody who is in another burrow)")
def _():
    L, W, unit = world(1000)
    man = [unit(id=i, citizen=True, x=108, y=149, z=170) for i in range(1, 6)]
    W.arm()
    assert W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40})).ok
    W.run(1300)
    assert all(len(m.burrows) == 1 for m in man)
    man[1].sick, man[2].mood, man[3].burrows = True, 0, L.table_from([3, 8])
    W.run(1500)
    assert [len(m.burrows) for m in man] == [1, 0, 0, 0, 1]
    W.below = 1
    unit(id=60, isForgottenBeast=True, isGreatDanger=True, isDanger=True, isHidden=True, x=5, y=5, z=116)
    W.run(1600)
    assert W.recalls == 1 and len(man[0].burrows) == 0 and len(man[4].burrows) == 1


@test("one in the burrow who is not on its list (a cell's give-back): fit for it, onto the list; a soldier, let out; the leash "
      "off empties it of both; held and forget")
def _():
    L, W, unit = world(1000)
    a, b, c = (unit(id=i, citizen=True, x=108, y=149, z=170, squad=q) for i, q in ((1, None), (2, None), (3, 5)))
    W.arm()
    go = W.F.FEATURE.actions.arrivals_leash
    on = L.table_from({"on": True, "radius": 40})
    assert go(on).ok
    W.N.forget(L.table_from([a]))
    assert len(a.burrows) == 0 and W.N.held() == 1
    put = W.env.dfhack.burrows.setAssignedUnit
    put(W.burrow, a, True)
    put(W.burrow, c, True)
    assert W.N.held() == 3 and go(on).ok
    assert [len(u.burrows) for u in (a, b, c)] == [1, 1, 0] and W.site["ai-overseer/near-gates"].members["1"]
    put(W.burrow, c, True)
    assert W.N.set(False).ok and [len(u.burrows) for u in (a, b, c)] == [0, 0, 0]
    put(W.burrow, a, True)                                    # the leash off already
    assert W.N.set(False).released == 1 and len(a.burrows) == 0 and W.N.set(False).rejected


@test("a wounded dwarf (a soldier too) lying outside the leash: his place joins within 200 ticks, and is out again once he is home")
def _():
    L, W, unit = world(1000)
    unit(id=1, citizen=True, x=108, y=149, z=170)
    him = unit(id=2, citizen=True, squad=5, x=208, y=149, z=170)
    W.arm()
    go = lambda: W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))  # noqa: E731
    assert go().ok and not W.tiles["208,149,170"]
    W.env.dfhack.burrows.isAssignedTile = L.eval("function(W) return function(_, p) "
                                                 "return W.tiles[p.x .. ',' .. p.y .. ',' .. p.z] or p.z < 160 end end")(W)
    him.flags1.on_ground, him.health = True, L.eval("{flags = {needs_healthcare = true}}")
    W.run(1300)
    assert W.tiles["208,149,170"] and W.tiles["206,147,170"]
    assert go().reasons == 1 and W.tiles["208,149,170"]       # the look over the leash keeps it
    him.flags1.on_ground = False
    assert go().reasons == 0 and not W.tiles["208,149,170"]


def titan(unit, **kw):
    return unit(**{**dict(id=9, isTitan=True, isGreatDanger=True, isDanger=True, x=0, y=149, z=170, name="Titan"), **kw})


@test("unknown shuts nothing: a dwarf whose way home can't be measured, a mission's hold unread; a beast tamed meanwhile is let be")
def _():
    L, W, unit = world(1000)
    m = W.F.may_shut
    assert not m(L.table_from([L.table()]), 108, 9000) and not m(L.table(), None, 0) and m(L.table(), 108, 0)
    W.arm()
    W.run(1100)
    W.no_mission = True
    titan(unit)
    W.run(1300)
    assert not W.b[7].door_flags.forbidden and W.alarms == 1
    W.no_mission = False
    W.run(1350)
    assert W.b[7].door_flags.forbidden
    L, W, unit = world(1000)
    W.arm()
    her = unit(id=1, citizen=True, x=168, y=149, z=170)
    W.run(1100)
    t = titan(unit)
    W.run(1200)
    t.isTame = True
    W.home(her)
    W.run(1400)
    assert not W.b[7].door_flags.forbidden and rep(W).seen[1].over_why == "no longer hostile"


@test("two gates: the one shut first and opened again by the planner is not shut again while the other still waits")
def _():
    L, W, unit = world(1000)
    W.b[8] = L.eval("{id = 8, door_flags = {closed = false, forbidden = false}, jobs = {}}")
    W.G.GATES.entrances[2] = L.eval("{id = 2, kind = 'surface', x = 20, y = 149, z = 170, outs = {}, equipment = {{id = 8, kind = 'hatch'}}}")
    W.arm()
    her = unit(id=1, citizen=True, x=128, y=149, z=170)          # 20 from gate 1; the titan 20 from gate 2
    W.run(1100)
    titan(unit)
    W.run(1200)
    assert W.b[8].door_flags.forbidden and not W.b[7].door_flags.forbidden
    W.G.GATES.closed[2] = None
    W.b[8].door_flags.forbidden = False
    W.run(1400)
    assert not W.b[8].door_flags.forbidden
    W.home(her)
    W.run(1500)
    assert W.b[7].door_flags.forbidden and not W.b[8].door_flags.forbidden and rep(W).seen[1].shut_tick


@test("whether the AI is halted unread: nothing begun, nothing let go")
def _():
    L, W, unit = world(1000)
    a = unit(id=1, citizen=True, x=108, y=149, z=170)
    W.arm()
    W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))
    W.run(1100)
    W.unread = True
    titan(unit)
    W.run(1400)
    assert W.alarms == 0 and len(a.burrows) == 1 and "halted" in rep(W).off
    W.unread = False
    W.run(1500)
    assert W.alarms == 1


@test("the leash alone keeps the looks going (after a map load too): the sick let go, all let go when halted, then no timer")
def _():
    L, W, unit = world(1000)
    a, b = unit(id=1, citizen=True, x=108, y=149, z=170), unit(id=2, citizen=True, x=108, y=149, z=170)
    W.arm(L.table_from({"watch": False}))
    assert W.live() == 0
    assert W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40})).ok and W.live() == 1
    W.unloaded = True
    W.F.FEATURE.on_unload()
    W.unloaded = False
    W.reload()
    assert W.live() == 1
    a.sick = True
    W.run(1300)
    assert len(a.burrows) == 0 and len(b.burrows) == 1
    W.halted = True
    W.run(1500)
    assert len(b.burrows) == 0 and W.live() == 0


@test("the danger's own burrow is the planner's: its members neither swept nor let go; a curfew's drawn anew by it is left")
def _():
    L, W, unit = world(1000)
    a = unit(id=1, citizen=True, x=108, y=149, z=170)
    W.arm()
    W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))
    assert W.N.set(True, 25, False).ok
    a.sick = True
    W.run(1300)
    assert len(a.burrows) == 1
    W.halted = True
    W.run(1500)
    assert len(a.burrows) == 1 and W.site["ai-overseer/near-gates"].on
    L, W, unit = world(276000)
    unit(id=1, citizen=True, x=108, y=149, z=170)
    W.F.FEATURE.actions.arrivals_set(L.table_from({"watch": False, "curfew": True, "gates": True, "curfew_min": 1, "curfew_radius": 30}))
    W.run(277200)
    assert W.N.set(True, 25, False).ok
    W.run(281500)
    assert not rep(W).moon.on and W.site["ai-overseer/near-gates"].on


@test("logs under far trees are not within the leash; a legacy 40-tile burrow is not redrawn; the two radii never meet")
def _():
    L, W, unit = world(1000)
    mk = L.eval("function(x, z) return {flags = {}, pos = {x = x, y = 149, z = z}, getStackSize = function() return 1 end} end")
    W.env.dfhack.maps.getTileFlags = L.eval("function(p) return {outside = false, light = p.z >= 160, feature_global = false} end")
    for i, (x, z) in enumerate([(110, 170), (250, 170), (250, 100)], 1):
        W.wood[i] = mk(x, z)
    assert W.F.logs_near(40) == 2
    t = {"id": 9, "name": "Titan", "kinds": ["Titan"], "great_danger": True, "layer": "upper_levels",
         "size": 1000000, "can_reach_dwarves": True, "pos": {"x": 1, "y": 1, "z": 170}}
    near = {"on": True, "radius": 40, "far": []}
    assert run(st(near=near, others_on_map={"threats": [t]}))[0] == []
    assert run(st(near=near, a={**SET, "watch": False, "curfew": False, "on": False, "leash": {"on": False}},
                  others_on_map={"threats": [t]}), cfg={**CFG, "arrivals_on": False})[0] == []
    assert FA.leash_radius({**CFG, "arrivals_leash_radius": 25}) == 26


@test("a titan comes while the watcher is opening a bridge (still up, the pull on its way): the pull is taken away and the gate "
      "stays shut; with a dwarf near the way in the opening goes on until she is in")
def _():
    for near in (False, True):
        L, W, unit = world(1000)
        pull = L.eval("{job_type = 9}")
        W.b[20] = L.eval("function(j) return {id = 20, jobs = {j}} end")(pull)
        W.b[8] = L.eval("{id = 8, x1 = 108, x2 = 108, y1 = 149, y2 = 149, z = 170, jobs = {}, "
                        "gate_flags = {raised = true, raising = false, lowering = false}}")
        W.G.piece_shut = L.eval("function(g, b) return b.gate_flags.raised end")
        W.G.GATES.entrances[1].equipment = L.eval("{{id = 8, kind = 'bridge', lever_id = 20}}")
        W.G.GATES.armed = True
        W.G.GATES.closed[1] = W.G.GATES.opening[1] = True
        W.G.GATES.mine = L.table_from({8: True})
        her = unit(id=1, citizen=True, x=128, y=149, z=170) if near else None
        W.arm()
        W.run(1100)
        titan(unit)
        W.run(1200)
        if near:
            assert not pull.gone and W.G.GATES.opening[1]
            W.home(her)
            W.run(1300)
        assert pull.gone and W.G.GATES.closed[1] and not W.G.GATES.opening[1] and rep(W).seen[1].shut_tick


@test("the cutters the moon's ring took in are let go like the members: one in a mood, one below under a great beast")
def _():
    L, W, unit = world(276000)
    cut = [unit(id=i, citizen=True, cut=True, x=108, y=149, z=170) for i in (1, 2, 3)]
    W.arm(L.table_from({"curfew": True}))
    r = W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40, "wood": True}))
    assert r.exempt == 3
    W.run(277200)
    assert rep(W).moon.on and [len(c.burrows) for c in cut] == [1, 1, 1]
    cut[1].mood = 0
    W.run(277500)
    assert [len(c.burrows) for c in cut] == [1, 0, 1]
    W.below = 1
    unit(id=60, isForgottenBeast=True, isGreatDanger=True, isDanger=True, isHidden=True, x=5, y=5, z=116)
    W.run(277600)
    assert W.recalls == 1 and [len(c.burrows) for c in cut] == [0, 0, 1]
    W.run(281500)
    assert not rep(W).moon.on and [len(c.burrows) for c in cut] == [0, 0, 0]


@test("the file taken away on a live map: the curfew's tiles back, the leash let go; a new load of it keeps both; a map unload too")
def _():
    for how in ("gone", "replaced", "unloaded"):
        L, W, unit = world(276000)
        a = unit(id=1, citizen=True, x=108, y=149, z=170)
        W.arm(L.table_from({"curfew": True}))
        W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))
        W.run(277200)
        assert rep(W).moon.on
        W.unloaded = how == "unloaded"
        W.F.FEATURE.on_unload()
        if how == "replaced":
            W.reload()
        W.run(277400)
        kept = how != "gone"
        assert (len(a.burrows) == 1) == kept and (W.site["ai-overseer/arrivals"].cur is not None) == kept, how
        assert bool(W.site["ai-overseer/near-gates"].on) == kept, how


@test("a danger under the full moon: its burrow no wider than the curfew's, drawn out to its own when the moon is over")
def _():
    t = {"id": 9, "name": "Titan", "kinds": ["Titan"], "great_danger": True, "layer": "upper_levels",
         "size": 1000000, "can_reach_dwarves": True, "pos": {"x": 1, "y": 1, "z": 170}}
    o = {"others_on_map": {"threats": [t]}}
    cfg = {**CFG, "arrivals_curfew_radius": 15}
    moon = {"phase": 27, "on": True, "now": {"since": 1, "radius": 15}}
    a = arr(curfew_radius=15, moon=moon, leash={"on": True, "radius": 40})
    at = lambda r: {"on": True, "radius": r, "far": []}  # noqa: E731
    assert run(st(near=at(40), a=a, **o), cfg=cfg)[0] == [{"type": "near_gates", "on": True, "radius": 15}]
    assert run(st(near={"on": False, "radius": 25, "far": []}, a=a, **o), cfg=cfg)[0][0]["radius"] == 15
    a = arr(curfew_radius=15, moon=moon)
    assert run(st(near=at(15), a=a, **o), cfg=cfg)[0] == []
    assert run(st(near=at(15), a=arr(curfew_radius=15), **o), cfg=cfg)[0] == [{"type": "near_gates", "on": True, "radius": 25}]


@test("leash: children taken in, soldiers not; a leash that can't be drawn holds nobody and leaves no tiles (no plugin, an error "
      "half way), one on before it too")
def _():
    L, W, unit = world(1000)
    kid = unit(id=1, citizen=True, isChild=True, x=250, y=149, z=170)
    unit(id=2, citizen=True, squad=4, x=108, y=149, z=170)
    W.arm()
    go = lambda: W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))  # noqa: E731
    assert go().ok and [len(u.burrows) for u in W.units.values()] == [1, 0]
    W.G.GATES.entrances[1].x = 110                       # drawn anew, and the plugin gone
    W.no_plugin = True
    r = go()
    assert not r.ok and "plugin" in r.error and len(kid.burrows) == 0 and not dict(W.tiles.items()) and "plugin" in rep(W).leash.failed
    W.no_plugin = False
    assert go().ok and len(kid.burrows) == 1
    W.env.df["global"].world["buildings"] = None         # the reasons can't be read
    r = go()
    assert not r.ok and len(kid.burrows) == 0 and not dict(W.tiles.items()) and not W.site["ai-overseer/near-gates"].on


@test("leash: a far well, water zone and dig stay in reach; a reason gone takes no tile of the inside with it")
def _():
    L, W, unit = world(1000)
    unit(id=1, citizen=True, x=108, y=149, z=170)
    W.env.dfhack.maps.getTileFlags = L.eval("function(p) local o = p.z >= 160 and p.x ~= 201; return {outside = o, light = o} end")
    bld = L.eval("function(t, x, sub, stage) return {type = sub, x1 = x, x2 = x, y1 = 149, y2 = 149, z = 170, getType = function() return t end, "
                 "getBuildStage = function() return stage end, getMaxBuildStage = function() return 3 end} end")
    al = W.env.df["global"].world.buildings.all
    for i, b in enumerate([bld(6, 200, 0, 3), bld(8, 220, 3, 3), bld(8, 240, 1, 3), bld(9, 260, 0, 1)], 1):
        al[i] = b
    W.env.df["global"].world.jobs.list[1] = L.eval("{job_type = 7, pos = {x = 280, y = 149, z = 170}}")
    W.env.df["global"].world.jobs.list[2] = L.eval("{job_type = 1, pos = {x = 20, y = 149, z = 170}}")
    W.arm()
    go = lambda: W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))  # noqa: E731
    assert go().reasons == 4
    at = lambda x: bool(W.tiles[f"{x},149,170"])  # noqa: E731
    assert [at(x) for x in (200, 201, 220, 240, 260, 280, 20)] == [True, True, True, False, True, True, False]
    al[1] = bld(9, 200, 0, 3)
    assert go().ok and not at(200) and at(201) and at(220)


@test("leash: a member far gone in thirst or hunger is let out at once and counted, not one at his drink; a day's cancelled jobs "
      "counted, those for want of a material too, not by an enemy")
def _():
    L, W, unit = world(5000)
    man = [unit(id=i, citizen=True, x=108, y=149, z=170) for i in range(1, 6)]
    W.arm()
    assert W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40})).ok
    man[0].counters2.thirst_timer, man[1].counters2.hunger_timer = 36000, 61000
    man[2].counters2.thirst_timer = 36000
    man[2].job.current_job = L.eval("{job_type = 3}")
    man[3].counters2.thirst_timer, man[3].mad = 36000, True
    ann = L.eval("function(t, text, n) return {type = 4, year = 252, time = t, text = text, repeat_count = n, flags = {}} end")
    W.env.df["global"].world.status.announcements = L.eval("function(...) local t = {...}; return setmetatable({}, {__len = function() "
                                                           "return #t end, __index = function(_, i) return t[i + 1] end}) end")(
        ann(3000, "x cancels Store Item: Forbidden area.", 0), ann(4900, "x cancels Brew: Needs plants.", 0),
        ann(4950, "x cancels Fish: Interrupted by Raven.", 0), ann(4990, "x cancels Store Item: Item inaccessible.", 2))
    W.run(5300)
    assert [len(m.burrows) for m in man] == [0, 0, 1, 1, 1]
    r = rep(W).leash
    assert r.parched == 2 and r.cancels == 4, (r.parched, r.cancels)


@test("the brain's guard: three let out thirsty -> off at once and left off a month; jobs called off three times as often on two "
      "days -> off; as before -> on; its switch")
def _():
    now = 253 * 403200 + 50000
    near = {"on": True, "radius": 40, "far": [], "since": now - 9000}
    lea = {"on": True, "radius": 40, "wood": False, "tick": now, "parched": 2, "cancels": 20}
    m = Memory()
    assert run(st(near=near, a=arr(leash=lea)), m)[0] == []
    a, notes = run(st(near=near, a=arr(leash={**lea, "parched": 3})), m)
    assert a == [{"type": "near_gates", "on": False}] and any("thirsty" in n for n in notes)
    for days, out in ((20, []), (29, ["arrivals_leash"])):
        a, notes = run(st(a=arr(), tick=50000 + days * 1200), m)
        assert [x["type"] for x in a] == out, (days, a)
    assert run(st(near=near, a=arr(leash={**lea, "parched": 9})), cfg={**CFG, "arrivals_leash_guard_on": False})[0] == []
    m = Memory()
    run(st(a=arr(leash={"on": False, "cancels": 15})), m)
    assert m.near_gates_seen["leash_cancels"] == 15
    run(st(near=near, a=arr(leash={**lea, "cancels": 60})), m)
    assert run(st(near=near, a=arr(leash={**lea, "cancels": 44}), tick=50600), m)[0] == []       # under the mark: begun anew
    assert run(st(near=near, a=arr(leash={**lea, "cancels": 60}), tick=51300), m)[0] == []
    a, notes = run(st(near=near, a=arr(leash={**lea, "cancels": 60}), tick=52600), m)
    assert a == [{"type": "near_gates", "on": False}] and any("60 jobs" in n for n in notes)


@test("on as shipped (0.110, with arrivals_birds_on); config.json's true or false decides, nothing else does; the curfew is kept as it was")
def _():
    import dfhack
    raven = {"id": 5, "name": "Agitated Raven", "agitated": True, "flier": True, "layer": "upper_levels"}
    shipped = {k: v for k, v in CFG.items() if k != "arrivals_leash_on"}
    real = dfhack.read_config
    try:
        for word, want in ((None, False), (True, True), (False, False), ("yes", False), (1, False)):
            dfhack.read_config = lambda path=None, w=word: {} if w is None else {"arrivals_leash_on": w}
            assert FA._own_word({"arrivals_leash_on": False})["arrivals_leash_on"] is want, word
        dfhack.read_config = lambda path=None: {"arrivals_leash_on": False}
        assert FA._own_word({"arrivals_leash_on": True})["arrivals_leash_on"] is False
    finally:
        dfhack.read_config = real
    src = (ROOT / "brain/features/f_arrivals.py").read_text(encoding="utf-8")
    assert '"arrivals_leash_on": True' in src and FA.FEATURE["config"] is FA.CONFIG
    assert FA.leash_asked({}) and not FA.leash_asked({"arrivals_birds_on": False})
    assert FA.leash_asked({"arrivals_birds_on": False, "arrivals_leash_own": True})
    off = {**shipped, "arrivals_leash_on": False}
    assert run(st(a=arr(), pop=90, others_on_map={"threats": [raven]}), cfg=off)[0] == []
    assert run(st(a={"watch": False, "curfew": False, "on": False, "seen": []}, pop=30), cfg=off)[0][0]["curfew"] is True


@test("drink or brewable plants under the planner's low marks: the leash is not taken up, one on is ended and left off a month")
def _():
    now = 253 * 403200 + 50000
    near = {"on": True, "radius": 40, "far": [], "since": now - 9000}
    lea = {"on": True, "radius": 40, "wood": False, "tick": now}
    dry = {"stocks": {"drink": 100}}                                                       # 80 dwarves, two each: 160
    bare = {"stocks": {"drink": 400}, "supplies": {"brewable_plants": 10, "brewable_growths": 0}}
    full = {"stocks": {"drink": 900}, "supplies": {"brewable_plants": 10, "brewable_growths": 0}}
    for low, word in ((dry, "drink"), (bare, "plants")):
        a, notes = run(st(a=arr(), **low))
        assert a == [] and any(word in n for n in notes), (a, notes)
        m = Memory()
        a, notes = run(st(near=near, a=arr(leash=lea), **low), m)
        assert a == [{"type": "near_gates", "on": False}] and any(word in n for n in notes), a
        assert run(st(a=arr(), tick=50000 + 20 * 1200, **full), m)[0] == []
        assert run(st(a=arr(), tick=50000 + 29 * 1200, **full), m)[0][0]["type"] == "arrivals_leash"
    assert run(st(a=arr(), **full))[0][0]["type"] == "arrivals_leash"
    assert run(st(a=arr()))[0][0]["type"] == "arrivals_leash"                              # unread: no reason


@test("the leash is on while an agitated flier is about and a week after; not for a caged-in one below, not switched off")
def _():
    raven = {"id": 5, "name": "Agitated Raven", "agitated": True, "flier": True, "animal": True, "layer": "upper_levels"}
    o = lambda t: {"others_on_map": {"threats": [t]}}  # noqa: E731
    m = Memory()
    a, _n = run(st(a=arr(), pop=40, **o(raven)), m)
    assert a[0]["type"] == "arrivals_leash", a
    assert run(st(a=arr(), pop=40, tick=50000 + 6 * 1200), m)[0][0]["type"] == "arrivals_leash"
    assert run(st(a=arr(), pop=40, tick=50000 + 8 * 1200), m)[0] == []
    assert run(st(a=arr(), pop=40, **o({**raven, "layer": "Cavern1"})))[0] == []
    assert run(st(a=arr(), pop=40, **o({**raven, "flier": None})))[0] == []
    assert run(st(a=arr(), pop=40, **o(raven)), cfg={**CFG, "arrivals_leash_fliers_on": False})[0] == []


GIANT = {"id": 5, "name": "Agitated Giant Cardinal", "agitated": True, "flier": True, "animal": True, "layer": "upper_levels",
         "size": 20000, "flier_hover": True, "distance_to_nearest_dwarf": 20}
OFFCFG = {**CFG, "arrivals_leash_on": False}
NEAR0 = {"on": False, "radius": 25, "far": []}
BIRDS = {"type": "arrivals_leash", "on": True, "radius": 25, "wood": False, "birds": True}


def birds_live(day, rows=(GIANT,), leash=None, near=None, m=None, cfg=None, pop=60, **kw):
    """One cycle on `day`, birds about, the leash's switch off."""
    y, d = divmod(50 + day, 336)
    s = st(near=near or NEAR0, a=arr(leash=leash or {"on": False}, **kw.pop("arrkw", {})), pop=pop, year=253 + y, tick=d * 1200,
           others_on_map={"threats": [dict(r) for r in rows]}, **kw)
    s["wall_time"] = 1e6 + day * 30
    return run(s, m, cfg or OFFCFG)


@test("birds: the burrow is drawn as the leash's, its switch off, at the danger's 25 tiles; on so, nothing; three days on, looked "
      "over; few logs -> the cutters free; the leash itself is never asked for")
def _():
    now = (253 * 336 + 50) * 1200
    assert birds_live(0)[0] == [BIRDS]
    on = {"on": True, "radius": 25, "far": [], "since": now}
    live = {"on": False, "birds": True, "wood": False, "tick": now}
    assert birds_live(1, near=on, leash=live)[0] == []
    assert birds_live(4, near=on, leash=live)[0] == [BIRDS]
    assert birds_live(1, near=on, leash=live, arrkw={"logs_near": 20})[0] == [{**BIRDS, "wood": True}]
    assert birds_live(1, near=on, leash={"on": False})[0] == [BIRDS]                   # the old drawing on: drawn anew
    assert birds_live(0, near=on, arrkw={"moon": {"phase": 27, "on": True}})[0] == []   # the curfew holds it: after it
    old = birds_live(0, cfg={**OFFCFG, "near_gates_standing_on": False})[0]
    assert old == [{"type": "near_gates", "on": True, "radius": 25}], old


@test("birds: drink low, or three let out thirsty: off, and left off a week; a great danger draws the old burrow again")
def _():
    now = (253 * 336 + 50) * 1200
    on = {"on": True, "radius": 25, "far": [], "since": now - 5000}
    live = {"on": False, "birds": True, "wood": False, "tick": now, "parched": 0}
    for why in ({"stocks": {"drink": 50}}, {}):
        m = Memory()
        a, notes = birds_live(0, near=on, leash=live if why else {**live, "parched": 3}, m=m, **why)
        assert a == [{"type": "near_gates", "on": False}] and any("anywhere for a while" in n for n in notes), (a, notes)
        assert birds_live(5, m=m)[0] == [] and birds_live(8, m=m)[0] == [BIRDS]
    assert birds_live(0, stocks={"drink": 50})[0] == []
    titan = {"id": 9, "name": "Titan", "kinds": ["Titan"], "great_danger": True, "layer": "upper_levels",
             "size": 1000000, "can_reach_dwarves": True, "pos": {"x": 1, "y": 1, "z": 170}}
    a = birds_live(1, rows=(GIANT, titan), near=on, leash=live)[0]
    assert a == [{"type": "near_gates", "on": True, "radius": 25}], a
    assert birds_live(1, rows=(GIANT, titan), near=on, stocks={"drink": 50})[0] == []       # his burrow stays, drink or not


@test("birds for 110 days: the drawing fails -> the old one, 14 days on and 7 off, tried again after; it works -> on throughout")
def _():
    for works in (False, True):
        m, ng, lea, days, tries = Memory(), dict(NEAR0), {"on": False}, [], 0
        for day in range(110):
            now = (253 * 336 + 50 + day) * 1200
            for a in birds_live(day, near=ng, leash=lea, m=m)[0]:
                if a["type"] == "arrivals_leash":
                    assert a["birds"] is True
                    tries += 1
                    lea = {"on": False, "birds": True, "wood": a["wood"], "tick": now} if works else \
                        {"on": False, "failed": "no plugin", "tick": now}
                    ng = {**NEAR0, "on": works, "since": now}
                elif a["type"] == "near_gates":
                    ng = {**NEAR0, "on": a["on"], "since": now}
            days.append(ng["on"])
        runs = "".join("x" if d else "." for d in days)
        if works:
            assert all(days)
        else:
            assert max(map(len, runs.split("."))) <= 15 and max(map(len, runs.split("x"))) <= 9 and 4 <= tries <= 6, (runs, tries)
            assert 0.55 < sum(days) / len(days) < 0.75, runs
    m = Memory()                                                    # no such part on the game's side
    s = st(near=NEAR0, pop=60, others_on_map={"threats": [dict(GIANT)]})
    assert run(s, m, OFFCFG)[0] == [{"type": "near_gates", "on": True, "radius": 25}]


@test("a stalker: the short drawing as ever for its few days, the standing one after; with birds and drink low its few days are kept")
def _():
    were = {"id": 8, "name": "Weregoat", "transformed": True, "hostile": True, "layer": "upper_levels", "can_reach_dwarves": True,
            "distance_to_nearest_dwarf": 40, "size": 70000}
    from planner_hostile_arrivals import stalker
    assert stalker(were)
    old = {"type": "near_gates", "on": True, "radius": 25}
    m = Memory()
    assert birds_live(0, rows=(were,), m=m)[0] == [old]
    on = {"on": True, "radius": 25, "far": [], "since": 1}
    for d in (1, 2, 3, 4):
        assert birds_live(d, rows=(were,), near=on, m=m)[0] == [], d
    assert birds_live(5, rows=(were,), near=on, m=m)[0] == [BIRDS]
    assert birds_live(0, rows=(were, GIANT), stocks={"drink": 50})[0] == [old]


@test("lua, birds: the leash's drawing and exceptions at 25 tiles, told apart in the report (leash.on false); a danger's set draws the "
      "old fill at the same radius and it is the leash's no more; free cutters in on the full moon's nights and out again")
def _():
    L, W, unit = world(270000)
    cutter = unit(id=1, citizen=True, cut=True, x=108, y=149, z=170)
    other = unit(id=2, citizen=True, x=108, y=149, z=170)
    W.arm(L.table_from({"curfew": True}))
    go = lambda: W.F.FEATURE.actions.arrivals_leash(L.table_from(dict(BIRDS, wood=True)))  # noqa: E731
    r = go()
    lea = rep(W).leash
    assert r.ok and r.exempt == 1 and W.fill == 0 and lea.birds is True and lea.on is False and lea.wood is True
    assert len(cutter.burrows) == 0 and len(other.burrows) == 1
    W.run(277200)
    assert rep(W).moon.now.mode == "as it is" and len(cutter.burrows) == 1
    W.run(281500)
    assert not rep(W).moon.on and len(cutter.burrows) == 0 and rep(W).leash.birds is True
    assert W.N.set(True, 25, False).drawn and W.fill == 1 and rep(W).leash.birds is None and rep(W).leash.on is False
    assert len(cutter.burrows) == 1
    assert go().drawn and W.fill == 1 and rep(W).leash.birds is True
    W.halted = True
    W.run(281800)
    assert len(other.burrows) == 0 and not W.site["ai-overseer/near-gates"].on


@test("cost: a look over 600 quiet units is a small part of a millisecond")
def _():
    L, W, unit = world(1000)
    for i in range(600):
        unit(id=1000 + i, x=50, y=50, z=150)
    W.arm()
    W.run(1050)
    c = time.process_time()
    W.run(1050 + 50 * 400)
    ms = (time.process_time() - c) * 1000 / 400
    print(f"    {ms:.3f} ms a look, {rep(W).ms_max} ms the longest (600 units, faked DF reads)")
    assert ms < 5


if __name__ == "__main__":
    finish()
