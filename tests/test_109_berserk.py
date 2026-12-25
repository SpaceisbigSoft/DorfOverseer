"""(0.109) A berserk dwarf of the fort's own is killed (the owner, 23 Dec 21:39); no other
insane one is. The map, the dwarves and the ticks are the bench run's of 23 Dec 20:28
(scn-20261223202853-550e): the bookkeeper 16782 berserk at x116 y148 z169, a stair at x108
y149, a fort of 11 with two soldiers (16786, 16990), first blow 96 ticks after, alarm 135,
first death 333, five dead by 740.

    python tests/test_109_berserk.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, test, finish  # noqa: E402

import planner_military_threats as T  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
from features import f_safety as F  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402
from test_1071_bench import GOOD, go, play, track  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def need():
    assert LuaRuntime is not None, "lupa is not installed"


lua_test = make_test(before=need)
MAD, MIL, POT = 16782, 16786, 16990

WORLD = r"""
local src, duty = ...
W = {former = {}, t = 3374, units = {}, floor = {}, stairs = {}, doors = {}, burrow = {}, orders = {}, site = {}, log = {}, alarm = 0}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
local env = setmetatable({}, {__index = _G})
env._G = env
W.env = env
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local kill = {is_instance = function(_, o) return o.units ~= nil end}
function kill:new()
  local o = {units = {}}
  o.units.insert = function(t, _, v) table.insert(t, v) end
  o.delete = function() end
  return o
end
env.qerror = error
W.squads = {}
env.df = {mood_type = {Fey = 0, Fell = 4, Melancholy = 5, Raving = 6, Berserk = 7, Traumatized = 9}, squad_order_kill_listst = kill,
  building_type = {Door = 1}, item_type = {WEAPON = 1}, inv_item_role_type = {Weapon = 1, Strapped = 5}, job_skill = setmetatable({}, {__index = function(_, n) return n end}),
  unit = {find = function(id) return W.units[id] end}, building = {find = function(id) return W.doors[id] end},
  historical_figure = {find = function(id) return {unit_id = id, entity_links = W.former[id] and {{entity_id = 50, getType = function() return 1 end}} or {}} end},
  histfig_entity_link_type = {MEMBER = 0, FORMER_MEMBER = 1},
  tiletype = {attrs = {FLOOR = {shape = 'f'}, STAIR = {shape = 's'}}}, tiletype_shape = {attrs = {f = {basic_shape = 0}, s = {basic_shape = 1}}},
  tiletype_shape_basic = {Floor = 0},
  global = {cur_year = 251, world = {units = {active = {}}}, plotinfo = {civ_id = 3, group_id = 50, alerts = {civ_alert_idx = 0, list = {[1] = {burrows = {1}}}}}}}
setmetatable(env.df.global, {__index = function(_, n) if n == 'cur_year_tick' then return W.t end end})
-- walk groups: the floor joined through its 8 neighbours, a stair joins levels, a locked door parts
local function groups()
  local g, n = {}, 0
  for key, p in pairs(W.floor) do
    if not g[key] and not W.locked(p) then
      n = n + 1
      local q = {p}
      g[key] = n
      while #q > 0 do
        local c = table.remove(q)
        local function step(x, y, z)
          local kk = k(x, y, z)
          if W.floor[kk] and not g[kk] and not W.locked(W.floor[kk]) then g[kk] = n; table.insert(q, W.floor[kk]) end
        end
        for dx = -1, 1 do for dy = -1, 1 do step(c.x + dx, c.y + dy, c.z) end end
        if W.stairs[k(c.x, c.y, c.z)] then step(c.x, c.y, c.z - 1); step(c.x, c.y, c.z + 1) end
      end
    end
  end
  return g
end
function W.locked(p) for _, d in pairs(W.doors) do if d.x == p.x and d.y == p.y and d.z == p.z then return d.door_flags.forbidden end end end
local function has(n) return function(u) return u[n] == true end end
env.dfhack = {df2utf = function(s) return s end,
  units = {getReadableName = function(u) return u.name end, isDead = has('dead'), isMerchant = has('merchant'), isDiplomat = has('diplomat'),
    isTame = has('tame'), isDanger = has('danger'), isInvader = has('invader'), isAdult = function(u) return not u.child end, isOwnGroup = has('own'),
    isCitizen = function(u, mad) return u.own == true and (mad or u.mood == -1) end,
    getNominalSkill = function(u, s) return s == 'AXE' and u.axe or 0 end,
    getCitizens = function() local o = {} for _, u in pairs(W.units) do if u.own and not u.dead then table.insert(o, u) end end
                             table.sort(o, function(a, b) return a.id < b.id end) return o end},
  maps = {getWalkableGroup = function(p)
      local kk = k(p.x, p.y, p.z)
      if W.floor[kk] and W.locked(W.floor[kk]) then return 9999 end        -- (a locked door is a tile of its own)
      return groups()[kk] or 0 end,
    getTileType = function(x, y, z) return W.stairs[k(x, y, z)] and 'STAIR' or 'FLOOR' end, isValidTilePos = function() return true end},
  buildings = {findAtTile = function(p) for _, d in pairs(W.doors) do if d.x == p.x and d.y == p.y and d.z == p.z then return d end end end},
  burrows = {isAssignedTile = function(_, p) return W.burrow[k(p.x, p.y, p.z)] ~= nil end,
             setAssignedTile = function(_, p, v) W.burrow[k(p.x, p.y, p.z)] = v and p or nil end},
  military = {addToSquad = function(id, sid, i) W.units[id].military.squad_id = sid; W.units[id].military.squad_position = i
                W.squads[sid].positions[i].occupant = id return true end}}
function W.squad(id, places)
  local pos = {}
  for i = 0, 9 do pos[i] = {occupant = places[i + 1] or -1} end
  setmetatable(pos, {__len = function() return 10 end, __ipairs = nil, __index = nil})
  for i, uid in ipairs(places) do W.units[uid].military.squad_id = id; W.units[uid].military.squad_position = i - 1 end
  W.squads[id] = {id = id, positions = pos, orders = {}}
  W.squads[id].orders.insert = function(t, _, v) table.insert(t, v) end
end
-- DF's vectors count from 0
env.ipairs = function(t)
  if type(t) == 'table' and rawget(t, 0) ~= nil then
    local i = -1
    return function() i = i + 1; if t[i] ~= nil then return i, t[i] end end
  end
  return ipairs(t)
end
-- the real order-maker (ai-military-duty) in a hub of its own
local M = setmetatable({}, {__index = env})
M._G = M
M.MILITARY_PART_LOCALS = {U = {}, is_ai_order = function(o) return o.title == 'AI overseer' end}
M.AI_ORDER_TITLE = 'AI overseer'
M.fort_squad = function(id) return W.squads[id] end
M.ai_order = function(o) return o.title == 'AI overseer' end
M.drop_orders = function(sq, pick) local n = 0 for i = #sq.orders, 1, -1 do if pick(sq.orders[i]) then table.remove(sq.orders, i); n = n + 1 end end return n, 0 end
M.squad_power = function(s) local u = W.units[s.positions[1].occupant] return {ranged = u.bow and 1 or 0} end
M.nursing_mothers = function() return {} end
M.draft_bar = function(u) return u.sad and 'miserable' or nil end
M.make_squad = function(dry, txt, opts) if W.no_office then return {ok = false, error = 'no military office'} end W.squad(192, {opts.leader.id}) return {ok = true, squad_id = 192} end
M.release = function(id, dry, txt, mother, tantrum, force)
  if W.units[id].longs and not force then return {ok = false, rejected = true, error = 'longs to fight or train'} end
  W.units[id].military.squad_id = -1; table.insert(W.log, 'home ' .. id) return {ok = true} end
local mods = {['ai-military'] = M,
  ['ai-util'] = {fort_entity = function() local o = {} for id in pairs(W.squads) do table.insert(o, id) end table.sort(o) return {squads = o} end,
    site_get = function(key, d) return W.site[key] or d end, site_put = function(key, v) W.site[key] = v return true end, abs_tick = function() return W.t end,
    name_of = function(u, conv) return conv(env.dfhack.units.getReadableName(u)) end,
    lock_door = function(b, on, why) if W.stuck then return false, false end b.door_flags.forbidden = on return true, true end},
  ['ai-bridge'] = {act_civ_alert = function(a) if W.no_shelter then return {ok = false, error = 'no shelter'} end
      env.df.global.plotinfo.alerts.civ_alert_idx = 1; W.alarm_at = W.t return {ok = true, on = true} end},
  ['ai-society'] = {SHELTER_NAME = 'AI shelter', find_burrow = function() return {id = 1} end, ai_alarm_mine = function() return true end,
    shelter_snapshot = function() local o = {} for _, p in pairs(W.burrow) do table.insert(o, p) end return o end},
  ['ai-killers'] = {is_held = function(u) return u.killer == true end, let_berserk_go = function(u) W.freed = u.id end},
  ['ai-threats'] = {were_cursed = has('cursed')},
  ['ai-feat-muster'] = {stays_for = function(sq, id, at) W.stay = at return {n = 1, put = function() return true end} end}}
W.mods = mods
env.reqscript = function(n) if not mods[n] then error('no ' .. n) end return mods[n] end
local B = setmetatable({}, {__index = env})
assert(load(src, 'ai-berserk', 't', B))()
mods['ai-berserk'] = B
assert(load(duty, 'duty', 't', M))()
W.B, W.M = B, M
function W.tile(x, y, z, stair) W.floor[k(x, y, z)] = {x = x, y = y, z = z}; if stair then W.stairs[k(x, y, z)] = true end; W.burrow[k(x, y, z)] = {x = x, y = y, z = z} end
function W.door(id, x, y, z) W.tile(x, y, z); W.doors[id] = {id = id, x = x, y = y, z = z, centerx = x, centery = y, door_flags = {forbidden = false}, getType = function() return 1 end} end
function W.unit(id, name, x, y, z, o)
  local u = {id = id, name = name, own = true, hist_figure_id = id, mood = -1, race = 1, civ_id = 3, enemy = {normal_race = -1}, pos = {x = x, y = y, z = z},
    military = {squad_id = -1, squad_position = -1}, flags1 = {caged = false, chained = false, inactive = false}, counters = {unconscious = 0}, inventory = {}}
  for kk, v in pairs(o or {}) do u[kk] = v end
  if u.arm then u.inventory = {{mode = 1, item = {subtype = {id = u.arm}, getType = function() return 1 end}}} end
  W.units[id] = u
  table.insert(env.df.global.world.units.active, u)
  return u
end
function W.look(n, halted) for _ = 1, n or 1 do W.t = W.t + 25; B.look(halted == true) end end
return W
"""


class World:
    def __init__(self, soldiers="ITEM_WEAPON_AXE_BATTLE", room=False):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        from lua_modules_util import hub_src as read   # (0.112) a hub's parts with it
        self.W = self.lua.execute(WORLD, read("ai-berserk.lua"), read("ai-military-duty.lua"))
        W = self.W
        for z in (169, 168, 167, 166):
            W.tile(108, 149, z, True)
            for x in range(109, 118):
                for y in (148, 149):
                    W.tile(x, y, z)
        for x in range(60, 109):                  # the rest of the fort, out of his way
            W.tile(x, 149, 167)
        o = self.lua.table_from
        W.unit(MAD, "Prophettongs", 116, 148, 169)
        for i, (uid, name, x, y, z) in enumerate((
                (16783, "Cometmirrored", 108, 149, 167), (16784, "Diamondlenses", 112, 148, 169), (16785, "Brassdivine", 111, 149, 166),
                (16787, "Summitboot", 113, 149, 168), (16788, "Oarzeal", 108, 149, 168), (16964, "Cobaltfaith", 115, 148, 169),
                (16965, "Flaxspear", 110, 149, 166), (16989, "Lancedkisses", 113, 149, 166))):
            W.unit(uid, name, x, y, z, o({"arm": "ITEM_WEAPON_PICK"} if uid == 16787 else {}))
        gear = o({"arm": soldiers} if soldiers else {})
        W.unit(MIL, "Staticlabor", 110, 149, 169, gear)
        W.unit(POT, "Wheelspraised", 111, 149, 167, gear)
        if room:                                  # he in a bedroom off the corridor, its door at x116 y147
            W.door(59, 116, 147, 169)
            for x in (115, 116, 117):
                for y in (144, 145, 146):
                    W.tile(x, y, 169)
            self.move(MAD, 116, 145, 169)
        self.B = W.B

    def move(self, uid, x, y, z):
        self.W.units[uid].pos = self.lua.table_from({"x": x, "y": y, "z": z})

    def squad(self, *places, id=192):
        self.W.squad(id, self.lua.table_from(list(places)))

    def mad(self, uid=MAD, mood=7):
        # (a real one: DF ends a berserk dwarf's membership of the fort, his civ stays)
        self.W.units[uid].mood = mood
        self.W.units[uid].own, self.W.former[uid] = mood != 7, mood == 7

    def targets(self, sid=192):
        return [list(x.units.values())[:] if False else [x.units[i] for i in range(1, len(x.units) + 1)]
                for x in (self.W.squads[sid].orders[i] for i in range(1, len(self.W.squads[sid].orders) + 1))]

    def row(self):
        return self.B.report().rows[1]


@lua_test("lua, the bench: alarm at the first look (25 ticks, 135 then), the squad sent at the second (50; the first blow was at 96)")
def _():
    w = World()
    w.squad(MIL, POT)
    w.W.look(3)
    assert not w.W.alarm_at and w.targets() == [] and len(w.B.report().rows) == 0
    w.mad()
    t0 = w.W.t
    w.W.look()
    assert w.W.alarm_at - t0 == 25 and w.targets() == [] and w.row().state == "seen", dict(w.row())
    w.W.look()
    r = w.row()
    assert w.W.t - t0 == 50 and w.targets() == [[MAD]] and r.state == "hunted" and r.going == 2, dict(r)
    w.W.look(20)
    assert w.targets() == [[MAD]] and w.B.report().sent == 1, "ordered once"
    assert w.B.report().alarm.id == MAD


@lua_test("lua: only berserk: melancholy, stark raving, catatonic, sane, a were in beast form, another civ's, one unread: never, no alarm")
def _():
    for kw in ({"mood": 5}, {"mood": 6}, {"mood": 9}, {"mood": -1}, {"race": 2, "enemy": {"normal_race": 1}}, {"civ_id": 9}, {"merchant": True},
               {"enemy": None}):
        w = World()
        w.squad(MIL, POT)
        w.mad()
        u = w.W.units[MAD]
        for k, v in kw.items():
            u[k] = w.lua.table_from(v) if isinstance(v, dict) else v
        w.W.look(10)
        assert w.targets() == [] and not w.W.alarm_at and not w.B.killable(u), kw
        r = w.W.M.orders(192, w.lua.table_from([MAD]), False)
        # (a were in beast form, an outsider gone berserk: their own old rules)
        if kw not in ({"race": 2, "enemy": {"normal_race": 1}}, {"civ_id": 9}):
            assert not r.ok, (kw, dict(r))


@lua_test("lua: read twice: a flag there for one look only sends nobody; switched off or halted: spared as before")
def _():
    w = World()
    w.squad(MIL, POT)
    w.mad()
    assert not w.W.M.kill_target_ok(w.W.units[MAD])
    w.W.look()
    w.mad(mood=-1)
    w.W.look(3)
    assert w.targets() == [] and w.B.report().last.dead is False
    w.mad()
    w.B.set(False)
    w.W.look(5)
    assert w.targets() == [] and not w.W.M.kill_target_ok(w.W.units[MAD]) and w.W.M.spared(w.W.units[MAD])
    w.B.set(True)
    w.W.look(5, True)
    assert w.targets() == []
    w.W.look(2)
    assert w.targets() == [[MAD]] and w.W.M.kill_target_ok(w.W.units[MAD])


@lua_test("lua: one soldier alone goes only when he is at somebody, and is not called back after")
def _():
    w = World()
    w.squad(MIL)
    w.W.units[POT].inventory = w.lua.table_from({})
    w.W.units[16787].inventory = w.lua.table_from({})      # (0.109.1: the miner would be drafted to go with him)
    w.move(16964, 60, 149, 167)
    w.mad()
    w.W.look(3)
    assert w.targets() == [] and w.row().state == "loose" and "alone" in w.row().why, dict(w.row())
    w.move(16964, 115, 149, 169)
    w.W.look()
    assert w.targets() == [[MAD]]
    w.move(16964, 60, 149, 167)
    w.W.look()
    assert w.row().state == "hunted" and w.B.report().sent == 1


@lua_test("lua: every squad that can walk to him, the nearest first; in a crowd the crossbows stay out while the melee can go")
def _():
    w = World()
    bow = w.lua.table_from({"arm": "ITEM_WEAPON_CROSSBOW", "bow": True})
    for i in (1, 2):
        w.W.unit(100 + i, "Bow", 113, 148, 169, bow)
        w.W.unit(200 + i, "Far", 300, 300, 160, w.lua.table_from({"arm": "ITEM_WEAPON_AXE_BATTLE"}))
    w.squad(MIL, POT)
    w.squad(101, 102, id=200)
    w.squad(201, 202, id=300)
    w.move(16964, 100, 149, 167)
    w.mad()
    w.W.look(2)
    assert [w.targets(i) for i in (192, 200, 300)] == [[[MAD]], [[MAD]], []] and list(w.row().squads.values()) == [200, 192], list(w.row().squads.values())
    w.move(16964, 115, 148, 169)
    w.move(16784, 115, 149, 169)
    for i in (192, 200):
        w.W.squads[i].orders[1] = None
    w.W.look()
    assert w.targets(192) == [[MAD]] and w.targets(200) == [], "a crowd"


@lua_test("lua: an enemy the squad was at stays on its order; the player's own orders are left; the unarmed stay where they are")
def _():
    w = World()
    w.squad(MIL, POT, 16989)
    w.W.unit(900, "Goblin", 110, 148, 166, w.lua.table_from({"own": False, "invader": True, "civ_id": 9}))
    assert w.W.M.orders(192, w.lua.table_from([900]), False).ok
    w.mad()
    w.W.look(2)
    assert w.targets() == [[MAD, 900]] and w.W.stay.x == 113, w.targets()
    w = World()
    w.squad(MIL, POT)
    w.W.squads[192].orders[1] = w.lua.table_from({"title": "mine"})
    w.mad()
    w.W.look(3)
    assert len(w.W.squads[192].orders) == 1 and w.row().state == "loose"


@lua_test("lua: nobody can go yet: shut in the room he stands in; opened when a squad can, and when he is dead")
def _():
    w = World(soldiers=None, room=True)
    w.squad(MIL, POT)
    w.W.no_office = True
    for uid in (16783, 16784, 16785, 16787, 16788, 16964, 16965, 16989):
        w.W.units[uid].sad = True                   # nobody to draft
    w.mad()
    w.W.look(2)
    d = w.W.doors[59].door_flags
    assert w.row().state == "shut" and d.forbidden is True, dict(w.row())
    w.W.look(5)
    assert d.forbidden is True
    for uid in (MIL, POT):                          # they have their axes now
        w.W.units[uid].inventory = w.lua.execute("return {{mode = 1, item = {subtype = {id = 'ITEM_WEAPON_AXE_BATTLE'}, getType = function() return 1 end}}}")
    w.W.look()
    assert d.forbidden is False and w.targets() == [[MAD]] and w.row().state == "hunted", dict(w.row())
    w = World(soldiers=None, room=True)
    w.mad()
    w.W.no_office = True
    w.W.look(3)
    assert w.W.doors[59].door_flags.forbidden is True
    w.B.reset()                                     # the save loaded again: the doors are on its record
    w.W.units[MAD].dead = True
    w.W.look()
    assert w.W.doors[59].door_flags.forbidden is False


@lua_test("lua: never shut in with anybody, nor where a stair leads out, nor in the corridor; a door locked before is not opened after")
def _():
    w = World(soldiers=None, room=True)
    w.W.no_office = True
    w.move(16964, 115, 144, 169)
    w.mad()
    w.W.look(3)
    assert w.W.doors[59].door_flags.forbidden is False and "somebody" in w.row().no_door, dict(w.row())
    w = World(soldiers=None)
    w.W.no_office = True
    for uid in (MIL, 16784, 16964):                 # alone on his level, the stair at the corridor's end
        w.move(uid, 60, 149, 167)
    w.mad()
    w.W.look(3)
    assert "stair" in w.row().no_door, dict(w.row())
    w = World(soldiers=None, room=True)
    w.W.no_office = True
    w.W.doors[59].door_flags.forbidden = True
    w.mad()
    w.W.look(3)
    assert w.row().state == "shut"
    w.W.units[MAD].dead = True
    w.W.look(2)
    assert w.W.doors[59].door_flags.forbidden is True


@lua_test("lua: no soldiers at all: the two best-armed adults drafted and sent at once; home when he is dead")
def _():
    w = World(soldiers=None)
    w.W.units[16965].axe = 8
    w.W.units[16784].killer = w.W.units[16785].cursed = True
    w.mad()
    w.W.look(2)
    r = w.row()
    assert w.W.units[16787].military.squad_id == 192 and w.W.units[16965].military.squad_id == 192, "the miner with his pick, the axe hand"
    assert w.targets() == [[MAD]] and r.state == "hunted" and r.going == 2, dict(r)
    w.W.units[MAD].dead = True
    w.W.look()
    assert list(w.W.log.values()) == ["home 16965"] and w.B.report().last.dead is True


@lua_test("lua: soldiers with no weapon in hand, as in the bench's fort: two armed adults join their squad")
def _():
    w = World(soldiers=None)
    w.squad(MIL, POT)
    w.W.units[16785].inventory = w.W.units[16787].inventory
    w.mad()
    w.W.look(2)
    assert {u for u in (16783, 16784, 16785, 16787, 16788) if w.W.units[u].military.squad_id == 192} == {16785, 16787}
    assert w.targets() == [[MAD]], dict(w.row())


@lua_test("lua: the shelter round him is left out, follows him, and is whole again after; never cut to nothing; the player's own never touched")
def _():
    w = World()
    w.squad(MIL, POT)
    n = len(list(w.W.burrow.keys()))
    w.mad()
    w.W.look(2)
    b = w.W.burrow
    assert b["116,148,169"] is None and b["116,148,168"] is None and b["116,148,166"] is not None and b["70,149,167"] is not None
    w.move(MAD, 108, 149, 167)
    w.W.look()
    assert b["116,148,169"] is not None and b["108,149,167"] is None
    w.W.units[MAD].dead = True
    w.W.look()
    assert len(list(b.keys())) == n
    w = World()
    for x in range(60, 109):
        w.W.burrow[f"{x},149,167"] = None
    w.mad()
    n = len(list(w.W.burrow.keys()))
    w.W.look(3)
    assert len(list(w.W.burrow.keys())) == n
    w = World()
    w.W.env.df["global"].plotinfo.alerts.list[1].burrows = w.lua.table_from([5])
    w.mad()
    n = len(list(w.W.burrow.keys()))
    w.W.look(3)
    assert len(list(w.W.burrow.keys())) == n


# --- 23 Dec 22:52 (scn-20261223225105-2565): "2 armed" were two drafted with nothing on them, the
# squad's order for its unarmed held them too, nobody went; the axes of a squad at work were strapped on

def give(w, uid, item=None, mode=1):
    w.W.units[uid].inventory = w.lua.execute("local id, m = ... return {{mode = m, item = {subtype = {id = id}, getType = function() return 1 end}}}",
                                             item, mode) if item else w.lua.table_from({})


def real_muster(w):
    w.lua.execute(r"""
        local W, src = ...
        local env = W.env
        local move = {is_instance = function(_, o) return o.pos ~= nil end}
        function move:new() return {pos = {}, delete = function() end} end
        env.df.squad_order_movest, env.df.squad, env.df.item_type.QUIVER = move, {find = function(id) return W.squads[id] end}, 2
        env.dfhack.timeout, env.dfhack.timeout_active = function() return 1 end, function() return true end
        W.M.SHELTER_THIRST, W.M.SHELTER_HUNGER = 10 ^ 6, 10 ^ 6
        W.M.weapon_def = function(it) return it.subtype end
        W.M.weapon_is_ranged = function() return false end
        W.M.order_sig = function() end
        for _, sq in pairs(W.squads) do for i = 0, 9 do
            local o = {n = 0}
            sq.positions[i].orders = setmetatable({}, {__len = function() return o.n end, __index = function(_, k)
                if k == 'insert' then return function(_, _, v) o[o.n] = v; o.n = o.n + 1 end end
                if k == 'erase' then return function(_, j) for x = j, o.n - 1 do o[x] = o[x + 1] end o.n = o.n - 1 end end
                return o[k] end})
        end end
        for _, u in pairs(W.units) do u.counters2 = {thirst_timer = 0, hunger_timer = 0} end
        local F = setmetatable({}, {__index = env})
        assert(load(src, 'muster', 't', F))()
        W.mods['ai-feat-muster'] = F""", w.W, (ROOT / "lua" / "ai-feat-muster.lua").read_text(encoding="utf-8"))


def stays(w, sid=192):
    pos, n = w.W.squads[sid].positions, w.lua.eval("function(p) return #p.orders end")
    return {pos[i].occupant for i in range(10) if pos[i].occupant != -1 and n(pos[i])}


@lua_test("lua: an axe strapped to a soldier at work is a weapon: his squad goes, nobody is drafted")
def _():
    w = World(soldiers=None)
    w.squad(MIL, POT)
    for uid in (MIL, POT):
        give(w, uid, "ITEM_WEAPON_AXE_BATTLE", 5)
    w.mad()
    w.W.look(2)
    r = w.row()
    assert w.targets() == [[MAD]] and r.armed == 2 and r.going == 2 and all(w.W.units[u].military.squad_id == -1 for u in (16785, 16787)), dict(r)


@lua_test("lua, the bench 22:52: the two drafted with their picks go; only the empty-handed stay, and one who has his axe since goes too")
def _():
    w = World(soldiers=None)
    w.squad(MIL, POT)
    give(w, 16785, "ITEM_WEAPON_PICK")
    real_muster(w)
    w.mad()
    w.W.look(2)
    assert w.targets() == [[MAD]] and w.row().armed == 2 and stays(w) == {MIL, POT}, (stays(w), dict(w.row()))
    give(w, MIL, "ITEM_WEAPON_AXE_BATTLE")
    w.W.look()
    assert w.targets() == [[MAD]] and stays(w) == {POT}, stays(w)
    n = w.B.report().sent
    w.W.look(20)
    assert w.B.report().sent == n and stays(w) == {POT}, "ordered anew once"


@lua_test("lua: he armed and nobody else: two with empty hands are not sent at him nor called armed; weapons handed out, haul and sleep dropped; the first armed ones go")
def _():
    w = World(soldiers=None)
    give(w, MAD, "ITEM_WEAPON_AXE_BATTLE")
    give(w, 16787)
    w.squad(MIL, POT)
    w.lua.globals().ROOT_LUA = str(ROOT / "lua") + "/"
    w.lua.execute(r"""
        local W = ...
        W.env.df.job_type = {PickupEquipment = 1, Rest = 2, Drink = 3, Eat = 4}
        W.env.dfhack.job = {removeWorker = function() return false end, removeJob = function(j) W.units[j.of].job.current_job = nil return true end}
        W.env.PARTS = {}
        assert(loadfile(ROOT_LUA .. 'ai-util-helpers.lua', 't', W.env))()
        W.env.reqscript('ai-util').drop_job = W.env.drop_job
        W.M.assign_weapons = function() W.handed = (W.handed or 0) + 1 return {ok = true, assigned = 2} end
        W.mods['ai-util'].drop_job = function(u) return W.env.dfhack.job.removeJob(u.job.current_job) end      -- (ai-util-helpers)
        W.units[16786].job = {current_job = {of = 16786, job_type = 9}}
        W.units[16990].job = {current_job = {of = 16990, job_type = 2}}""", w.W)
    w.mad()
    w.W.look(2)
    r = w.row()
    assert r.armed == 0 and r.soldiers == 4 and r.state == "loose" and w.targets() == [] and r.his == "weapon", dict(r)
    assert w.W.handed == 1 and w.W.units[MIL].job.current_job is None and w.W.units[POT].job.current_job, "a patient in bed is left there"
    w.W.look(5)
    assert w.W.handed == 1
    for uid in (MIL, POT):
        give(w, uid, "ITEM_WEAPON_AXE_BATTLE")
    w.W.look()
    assert w.targets() == [[MAD]] and w.row().going == 2


@lua_test("lua: nobody holds a weapon, nor does he: four go together; two alone don't")
def _():
    w = World(soldiers=None)
    give(w, 16787)
    w.squad(MIL, POT)
    w.mad()
    w.W.look(2)
    r = w.row()
    assert w.targets() == [[MAD]] and r.going == 4 and r.bare is True and r.armed == 0, dict(r)
    w = World(soldiers=None)
    give(w, 16787)
    w.mad()
    w.W.look(2)
    assert w.targets() == [] and w.row().state == "loose", dict(w.row())


@lua_test("lua: a mood's clock nearly out: watched closely before he turns; a long clock, a mood without one, switched off: not")
def _():
    w = World()
    for mood, left, want in ((1, 100, True), (1, 5000, False), (-1, 0, False), (5, 100, False), (2, None, False)):
        w.W.units[MAD].mood, w.W.units[MAD].job = mood, w.lua.table_from({"mood_timeout": left})
        w.W.look()
        assert bool(w.B.unsure()) is want, (mood, left)
    w.W.units[MAD].mood, w.W.units[MAD].job = 1, w.lua.table_from({"mood_timeout": 100})
    w.W.look()
    w.B.set(False)
    w.W.look()
    assert not w.B.unsure()


# --- the brain ----------------------------------------------------------------------------------

def fort(row=None, **kw):
    s = {"date": {"year": 251, "tick": 3509}, "hazards": {"berserk": [{"id": MAD, "name": "Prophettongs"}]}, "civ_alert": False,
         "civ_alert_ready": True, "insane": {"list": [{"id": MAD, "name": "Prophettongs", "kind": "berserk"}, {"id": 9, "kind": "melancholy"}]},
         "killers": {"cells": []},
         "military": {"squads": [{"id": 192, "name": "The Axes", "members": 8, "routine": "Ready",
                                  "power": {"armed": 8, "soldiers": 8, "power": 80}}]}}
    if row is not None:
        s["insane_spared"] = {"watching": True, "mad_on": False, "berserk": {"on": True, "rows": [dict({"id": MAD}, **row)]}}
    s.update(kw)
    return s


def rules(s, extra=(), memory=None):
    props, notes = [], []
    T._hazard_rules(s, NS(kill_sent={}, kill_sent_at={}), dict(PLANNER_CONFIG), props, notes, {})
    props += list(extra)
    ctx = NS(cfg=dict(PLANNER_CONFIG), memory=memory or NS(ext={}))
    F._strip(s, ctx, props, notes)
    F.spare_rule(s, ctx, props, notes)
    return props, notes


def kills(props):
    return [p.action["kill"] for p in props if p.action.get("type") == "squad_orders" and p.action.get("kill")]


@test("brain: the game's look at him: no order of the brain's beside it; it not running: the brain sends the squad; the melancholy never")
def _():
    P = lambda a: Proposal("x", a, "x", 0)  # noqa: E731
    other = [P({"type": "squad_orders", "squad_id": 192, "kill": [9]}), P({"type": "break_fights"}),
             P({"type": "killer_cell", "units": [30, MAD], "urgent": [MAD]})]
    props, notes = rules(fort({"state": "hunted", "squads": [192], "going": 2}), copy.deepcopy(other))
    assert kills(props) == [] and any("to be killed" in n and "2 armed" in n for n in notes), notes
    assert [p.action for p in props if p.action["type"] in ("break_fights", "killer_cell")] == [{"type": "killer_cell", "units": [30], "urgent": []}]
    props, notes = rules(fort(), copy.deepcopy(other))
    assert kills(props) == [[MAD]], props
    PLANNER_CONFIG["safety_berserk_kill"] = False
    try:
        props, notes = rules(fort(), copy.deepcopy(other))
        assert kills(props) == [] and any("never a target" in n for n in notes)
    finally:
        PLANNER_CONFIG["safety_berserk_kill"] = True


@test("brain: the whole plan on D's real report (14 Granite y253): the game at him: no order, cell nor wall; not running: the squad; the switch told")
def _():
    real = json.loads((ROOT / "tests" / "fixtures" / "f106" / "deaths_5dec.json").read_text(encoding="utf-8"))["d_berserk"]
    uid = 17580

    def ask(watching, told):
        s = copy.deepcopy(real)
        s["wall_time"] = 1e6
        s["insane_spared"] = {"watching": watching, "mad_on": False,
                              "berserk": {"on": told, "rows": [{"id": uid, "state": "hunted", "squads": [184], "going": 5}]}}
        return plan(s, Memory(), dict(PLANNER_CONFIG))[0]
    p = ask(True, True)
    assert p and not kills(p) and {"type": "civ_alert", "on": True} in [x.action for x in p]
    assert not [x for x in p if x.action["type"] in ("killer_cell", "berserk_hold", "berserk_kill", "break_fights")], p
    assert any(uid in k for k in kills(ask(False, True)))
    assert {"type": "berserk_kill", "on": True} in [x.action for x in ask(True, False)]


@test("brain: the alarm the look sounded is the AI's own, and comes down once he is known dead")
def _():
    m = Memory()
    s = fort({"state": "hunted"}, civ_alert=True)
    s["insane_spared"]["berserk"]["alarm"] = {"tick": 251 * 403200 + 3399, "id": MAD, "name": "Prophettongs"}
    F.note_cycle(s, m, {})
    assert m.ai_alert_raised is True
    up = m.ext["alarm"]["up"]
    assert str(MAD) in {str(k) for k in up["foes"]} and up.get("raiser"), up


# --- the bench ------------------------------------------------------------------------------------

@test("bench: berserk: killed by order passes, or out of reach for a day; about at the end fails; two others dead fail; raving: an order still fails")
def _():
    assert play("berserk")["outcome"] == "pass" and play("berserk", gone=99)["outcome"] == "fail"
    assert play("berserk", die=[(0.3, 9)])["outcome"] == "pass" and play("berserk", die=[(0.3, 9), (0.4, 10)])["outcome"] == "fail"
    row = {"id": 1, "found": True, "dead": False, "mood": "Berserk", "reach": True}
    tr, b = track("berserk", {"units": [1], "kind": "Berserk"})
    go(tr, b, 0.2, staged=[row], ordered=[1])
    assert SD.judge(tr, {**GOOD, "ordered": [1]}) is None
    for day in (0.5, 1.6):
        go(tr, b, day, staged=[{**row, "reach": False}])
    assert SD.judge(tr, GOOD)[0] == "pass"
    tr, b = track("berserk", {"units": [1], "kind": "Raving"})
    go(tr, b, 0.2, staged=[{**row, "mood": "Raving"}], ordered=[1])
    assert SD.judge(tr, GOOD)[0] == "fail"


@test("bench: a death by DF's own time, the hunt by the game's own ticks, and who died after the verdict's look")
def _():
    tr, b = track("berserk", {"units": [1], "kind": "Berserk"})
    row = {"id": 1, "found": True, "dead": False, "mood": "Berserk", "reach": True}
    y, t = divmod(tr.start, 403200)
    log = [{"tick": tr.start - 50, "what": "dead", "text": "an old one"}, {"tick": tr.start + 9, "what": "sent", "text": "squad 192"}]
    for day in (0.1, 0.23):
        go(tr, b, day, staged=[row], hunt={"log": log, "rows": [{"id": 1, "state": "hunted", "armed": 2}]})
    assert tr.more.hunt == {"log": [{"ticks": 9, "what": "sent", "text": "squad 192"}], "row": {"id": 1, "state": "hunted", "armed": 2}}, tr.more.hunt
    tr.fates([{"id": 9, "dead": True, "death_year": y, "death_tick": t + 30}, {"id": 10, "dead": True}, {"id": 11, "dead": True, "death_year": y - 1, "death_tick": 3}])
    assert [d["day"] for d in tr.deaths] == [0.03, 0.23, 0.23], tr.deaths
    slot = SF.FakeSlot("berserk", script={"die": [(0.3, 9), (0.4, 10)]})
    stop = slot.stop_ai
    slot.stop_ai = lambda: (stop(), slot.s["die"].append((0.0, 11)))
    r = SB.Play(slot, "berserk", clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None).run()
    assert r["outcome"] == "fail" and len(r["deaths"]) == 2 and [d["id"] for d in r["deaths_after"]] == [11], r.get("deaths_after")


if __name__ == "__main__":
    finish()
