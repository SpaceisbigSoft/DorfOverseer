"""(0.109, canfight) A weapon given is no weapon in hand, and nobody unarmed is walked past the beast.

The bench of 23 Dec (0.108.1): goblins (scn-20261223223337-3d9d), a squad whose axe and sword lay
outside the shut gate counted as armed; beast_gate (scn-20261223230135-a2de), the unarmed militia
commander 34 tiles out, the Cyclops 10 from him.

    python tests/test_109_canfight.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_core as PC  # noqa: E402
import planner_gates_lockdown as GL  # noqa: E402
import planner_training as TR  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, gear_fight_in_hand_on=False)


def squad(held, given=3, i=1, members=3, **kw):
    return dict({"id": i, "name": f"S{i}", "members": members, "ai_orders": 0, "orders": 0,
                 "power": {"armed": given, "in_hand": held, "power": 9.0, "melee_power": 9.0}}, **kw)


@test("sent at an enemy: three weapons on them, not three given; an older bridge, a plan and the switch as before")
def _():
    assert not PC.can_fight(squad(0), CFG) and not PC.can_fight(squad(2), CFG) and PC.can_fight(squad(3), CFG)
    assert PC.can_fight(squad(0), CFG, given=True) and PC.can_fight(squad(0), OFF)
    old = squad(0)
    del old["power"]["in_hand"]
    assert PC.can_fight(old, CFG)                       # (no count of the weapons held)
    old["power"].update(coverage=0.1)
    assert not PC.can_fight(old, CFG)                   # (0.106's: `weapons` left out when none is held)


@test("an enemy outdoors: the squad short of weapons on it is still called, to gather and arm inside (the muster); inside not")
def _():
    s = {"others_on_map": {"threats": [{"id": 9, "name": "Goblin", "invader": True, "layer": "surface"}]}, "muster": {"outside": [9]}}
    assert PC.can_send(s, squad(0), CFG, [9]) and not PC.can_send(s, squad(0, given=0), CFG, [9])
    assert not PC.can_send(dict(s, muster={"outside": []}), squad(0), CFG, [9])
    assert not PC.can_send(s, squad(0), dict(CFG, muster_on=False), [9])


@test("two thresholds: out already, or on the gate's guard, one weapon keeps it a squad; at the choke or in the shelter not")
def _():
    out = {"ai_orders": 1, "orders": 1}
    assert PC.can_fight(squad(1, kill_ids=[9], **out), CFG) and PC.can_fight(squad(1, guarding=True, **out), CFG)
    assert not PC.can_fight(squad(0, kill_ids=[9], **out), CFG)
    assert not PC.can_fight(squad(1, sheltering=True, stationed={"x": 1, "y": 1, "z": 1}, **out), CFG)


def guard(*squads, cfg=CFG):
    s = {"date": {"year": 251, "tick": 1000}, "settings": {"rules": {}}, "military": {"squads": list(squads)},
         "others_on_map": {"threats_that_can_reach_dwarves": 0, "threats": [
             {"id": 9, "name": "Goblin", "invader": True, "can_reach_dwarves": False, "layer": "surface"}]},
         "entrances": {"scanned": True, "entrances": [{"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 171}]}}
    props: list = []
    GL._gate_guard_rule(s, Memory(), cfg, props)
    return [i for p in props for i in p.action["squads"]]


@test("the gate's guard: never a bare squad, one weapon is enough (a small fort has no other); armed in the shelter it comes")
def _():
    assert guard(squad(0)) == [] and guard(squad(0), cfg=OFF) == [1]
    assert guard(squad(1)) == [1] and guard(squad(0), squad(3, i=2)) == [2]
    sh = {"sheltering": True, "ai_orders": 1, "orders": 1}
    assert guard(squad(3, **sh)) == [1] and guard(squad(0, **sh)) == [] and guard(squad(3, parched=1, **sh)) == []
    assert guard(squad(3, guarding=True, ai_orders=1, orders=1)) == []


@test("a sortie still out keeps its gate though the weapons are down; none is opened for a bare squad")
def _():
    s = {"civ_alert": True, "entrances": {"scanned": True}, "military": {"squads": [squad(0, kill_ids=[9], ai_orders=1, orders=1)]},
         "others_on_map": {"threats": [{"id": 9, "name": "Goblin", "invader": True, "can_reach_dwarves": False, "layer": "surface"}]}}
    assert GL.sortie_out(s, CFG) == [] and GL.sortie_out(s, CFG, held_only=False) == [9]


@test("the training squad is called in where the regulars are bare, and kept while its order stands")
def _():
    S = {"settings": {"traits": {}}}
    old, TR.reachable_threats = TR.reachable_threats, lambda *a: [9]
    try:
        assert TR.training_needed(S, CFG, [squad(0)]) and not TR.training_needed(S, CFG, [squad(3)])
        assert TR.training_needed(S, CFG, [squad(3)], [squad(3, i=2, ai_orders=1)])
    finally:
        TR.reachable_threats = old


# --- the way in --------------------------------------------------------------------------------
FAKE = r"""
local src, two, shut = ...
T, BEAST, MARKS, ORDER = 1000, {pos = {x = 0, y = 0, z = 5}}, {}, 'shelter'
ARMED, NEEDY, HALTED, OWN, SWITCH, DROPPED = false, false, false, false, {}, 0
local function vec(t) t.insert = nil return t end
local function orders()
  local o = {n = 0}
  return setmetatable({}, {__len = function() return o.n end, __index = function(_, k)
    if k == 'insert' then return function(_, _, v) o[o.n] = v o.n = o.n + 1 end end
    if k == 'erase' then return function(_, j) for i = j, o.n - 2 do o[i] = o[i + 1] end o[o.n - 1] = nil o.n = o.n - 1 end end
    return o[k] end})
end
MAN = {id = 7, pos = {x = 134, y = 100, z = 5}, mood = -1, job = {}}
POS = {orders = orders()}
local sq = {id = 192, positions = {POS}, orders = {{kind = 'shelter'}}}
local ents = {{id = 1, kind = 'surface', x = 100, y = 100, z = 5, outs = {a1 = true}}}
if two then ents[2] = {id = 2, kind = 'surface', x = 134, y = 160, z = 5, outs = {a2 = true}} end
local G = {GATES = {inside = {}, entrances = ents}, key = function(x, y, z) return x .. ',' .. y .. ',' .. z end,
  unkey = function(k) return 101, k == 'a1' and 100 or 160, 5 end,
  fort_interior = function() return {group = shut and 2 or 1} end,
  visible_dangers = function() return {BEAST}, 0 end}
local mods = {
  ['ai-util'] = {abs_tick = function() return T end, site_get = function(_, d) return next(MARKS) and MARKS or d end,
    site_put = function(_, v) MARKS = v return true end, fort_entity = function() return {squads = {192}} end, name_of = function() return 'M' end},
  ['ai-gates'] = G,
  ['ai-status'] = {is_halted = function() return HALTED end},
  ['ai-military'] = {ai_order = function() return ORDER ~= nil end},
  ['ai-feat-muster'] = {occupant = function() return MAN end, needy = function() return NEEDY end,
    soldier_state = function() return {ready = ARMED} end, has_own_order = function() return OWN end},
  ['ai-gate-call'] = {has = function() return false end, drop_out = function() DROPPED = DROPPED + 1 end,
    ground = function(_, e) return {{x = e.x, y = e.y - 4, z = 5}} end},
  ['ai-feat-gates'] = {SWITCH = SWITCH, note = function(_, t) NOTE = t end}}
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n) return mods[n] end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {cur_year = 1, cur_year_tick = 5}, squad = {find = function(id) if id == 191 then return {positions = {OLD}, orders = {}} end return sq end},
  squad_order_movest = {new = function() return {pos = {}, move = true, delete = function() end} end, is_instance = function(_, o) return o.move == true end},
  squad_order_kill_listst = {is_instance = function() return ORDER == 'kill' end}}
env.dfhack = {maps = {isValidTilePos = function() return true end, getWalkableGroup = function(p) return p.z == 5 and 1 or 0 end},
  units = {getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end}, timeout = function() return 1 end, timeout_active = function() return true end}
assert(load(src, 'ai-past-beast', 't', env))()
function renew() POS = {orders = orders()}; sq.positions = {POS} end
function old_n() return #OLD.orders end
ENV = env
function STAND() return #POS.orders end
function AT() local o = POS.orders[0] return o.pos.x, o.pos.y end
INSIDE = function() G.GATES.inside[G.key(MAN.pos.x, MAN.pos.y, 5)] = true end
return env
"""


def stage(beast, two=False, shut=False):
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    g = L.globals()
    env = L.execute(FAKE, (ROOT / "lua" / "ai-past-beast.lua").read_text(encoding="utf-8"), two, shut)
    g.BEAST.pos.x, g.BEAST.pos.y = beast

    def look(ticks=0):
        g.T += ticks
        env.look()
        return g.STAND()
    return g, look


@test("the bench's commander, 34 out, the Cyclops 10 from him on the way in: kept off it, on ground farther from it")
def _():
    g, look = stage((124, 100))
    assert look() == 1 and g.DROPPED == 1
    x, y = g.AT()
    assert max(abs(x - 124), abs(y - 100)) >= 25 and "past a danger" in g.NOTE, (x, y)


@test("the beast behind him, or far off the way: he runs in, no order of his own")
def _():
    assert stage((144, 100))[1]() == 0 and stage((120, 130))[1]() == 0


@test("another way in clear of the beast: sent before that one")
def _():
    g, look = stage((110, 100), two=True)
    assert look() == 1 and tuple(g.AT()) == (134, 156)


@test("shut out: a beast near moves him away, one far off does not")
def _():
    assert stage((124, 100), shut=True)[1]() == 1 and stage((104, 100), shut=True)[1]() == 0


@test("two thresholds and a hold: no order at 20 tiles off the way, but one that stands goes on there; clear at 30 it ends")
def _():
    g, look = stage((105, 120))
    assert look() == 0
    g.BEAST.pos.y = 110
    assert look(100) == 1
    g.BEAST.pos.y = 130
    assert look(100) == 1                               # (held 200 ticks)
    g.BEAST.pos.y = 120
    assert look(200) == 1                               # (between the two)
    g.BEAST.pos.y = 130
    assert look(100) == 0 and look(100) == 0


@test("it ends once he is in, armed, thirsty, or his squad is sent to kill; none for the armed, halted, switched off, the player's")
def _():
    for how in ("in", "ARMED", "NEEDY", "kill", "off"):
        g, look = stage((124, 100))
        assert look() == 1
        if how == "in":
            g.INSIDE()
        elif how == "kill":
            g.ORDER = "kill"
        elif how == "off":
            g.SWITCH.past = False
        else:
            g[how] = True
        assert look(100) == 0, how
    for k in ("ARMED", "HALTED", "OWN"):
        g, look = stage((124, 100))
        g[k] = True
        assert look() == 0, k


if __name__ == "__main__":
    finish()
