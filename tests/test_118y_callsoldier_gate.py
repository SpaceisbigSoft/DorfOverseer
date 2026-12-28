"""(0.118y, lane callsoldier) A soldier shut out alone comes in by the gate too (lua/ai-gate-soldier.lua, gates_call_soldier_on, on trial).

The gate opens briefly, a great danger far off, once one of those shut out stands at it; ai-gate-call calls them there by the
alarm's burrow, and a soldier of a squad doesn't follow that (y-gates, G6).

    python tests/test_118y_callsoldier_gate.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_109_x2_shutout as TX  # noqa: E402
import test_111_muster_fight as MF  # noqa: E402
harness.finish = finish

lua_src = lambda n: (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8")  # noqa: E731
TITAN = "FOES = {{id = 900, pos = {x = -90, y = 4, z = 5}, great = true}}\n"
SIDE = r"""
local src, C = ...
CALLS = {}
FEAT = {SWITCH = {call_soldier = true}, on = function() return true end, note = function(_, t) NOTES = (NOTES or '') .. t .. '\n' end,
  entrance_at = function() return MODS['ai-gates'].GATES.entrances[1] end,
  reach_distance = function(_, _, p) return math.max(math.abs(p.x), math.abs(p.y - 4)) end}
MODS['ai-feat-gates'] = FEAT
MODS['ai-gate-call'].CALLS = CALLS
MODS['ai-gate-call'].has = function(id) for _, c in pairs(CALLS) do if c.ids[id] then return true end end return false end
MODS['ai-util'].name_of = function(u) return 'dwarf ' .. u.id end
for _, u in pairs(UNITS) do u.mood = -1 end
local env = setmetatable({WATCH = false}, {__index = C})      -- (its own watch, not the other file's)
assert(load(src, 'ai-gate-soldier', 't', env))()
MODS['ai-gate-soldier'] = env
function call(...) local ids = {} for _, id in ipairs({...}) do ids[id] = true end
  CALLS['0,4,5'] = {ids = ids, tiles = {{x = -6, y = 4, z = 5}, {x = -3, y = 4, z = 5}, {x = -5, y = 2, z = 5}}} end
function open(...) SHUT = false
  env.opened(MODS['ai-gates'], MODS['ai-gates'].GATES.entrances[1], {...}) end
return env
"""


def world(setup):
    L, C, g = MF.world(setup)
    S = L.eval("function(s, a, b) return assert(load(s))(a, b) end")(SIDE, lua_src("ai-gate-soldier"), C)
    return L, C, S, g


@test("shut out alone and called: his own order to the gate's ground, the tile nearest the gate; his mates and the squad's order untouched")
def _():
    L, _C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4) man(7, 2, 9, 4) kill(7)")
    g.call(1)
    S.start()
    assert g.own(7, 1) == (1, -3, 4) and g.own(7, 2)[0] == 0 and L.eval("#SQ[7].orders") == 1
    assert "to the gate" in g.NOTES and list(g.DROPPED.values()) == [1]
    g.beat()
    assert g.own(7, 1)[0] == 1 and S.report().given == 1, "not given twice"


@test("the gate opens: ordered in to the place inside; in, his order comes off and the watch ends")
def _():
    L, C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4)")
    g.call(1)
    S.start()
    g.UNITS[1].x = -3
    g.open(1)
    p = C.posts()["1"]
    assert g.own(7, 1) == (1, p.x, p.y), g.own(7, 1)
    L.execute("CALLS['0,4,5'] = nil")
    g.UNITS[1].x = 4
    g.beat()
    assert g.own(7, 1)[0] == 0 and S.report().came_in == 1
    g.beat(1300)
    assert L.eval("next(SITE['ai-overseer/gate-soldier'])") is None and S.WATCH.token is None


@test("shut again with him outside: back to the gate's ground while the call stands; the call over, his order comes off")
def _():
    L, _C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4)")
    g.call(1)
    g.open(1)
    assert g.own(7, 1)[1] > 0
    L.execute("SHUT = true MODS['ai-gates'].GATES.closed = {[1] = true}")
    g.beat()
    assert g.own(7, 1) == (1, -3, 4)
    L.execute("CALLS['0,4,5'] = nil")
    g.beat()
    assert g.own(7, 1)[0] == 0 and S.WATCH.token is None


@test("not called: the player's squad or order, a mission, the thirsty, the mad, one in a mood, three together on a kill order, an enemy at him")
def _():
    for more in ("SQ[7].orders:insert('#', {ai = false})", "SQ[7].positions[1].orders:insert('#', {player = true})", "SQ[7].mission = true",
                 "UNITS[1].thirsty = true", "UNITS[1].mad = true", "UNITS[1].mood = 3",
                 "man(7, 2, -31, 4) man(7, 3, -29, 4) UNITS[2].mood = -1 UNITS[3].mood = -1 kill(7)", "FOES[1].pos.x = -40",
                 "HALT = true", "FEAT.SWITCH.call_soldier = false", "FEAT.SWITCH.call_soldier = nil"):
        L, _C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4)")
        L.execute(more)
        g.call(1)
        S.start()
        n = L.eval("function() local n = 0 for _, o in ipairs({SQ[7].positions[1].orders[0]}) do if o.move then n = n + 1 end end return n end")()
        assert n == 0, more


@test("open, but the enemy stands on his way in: not sent into it")
def _():
    _L, _C, _S, g = world("FOES = {{id = 900, pos = {x = -20, y = 4, z = 5}, invader = true}} man(7, 1, -30, 4)")
    g.open(1)
    assert g.own(7, 1)[0] == 0


@test("one of two called at one look goes in: the other's order, alike to the tick, stays")
def _():
    _L, _C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4) man(7, 2, -28, 4)")
    g.call(1, 2)
    S.start()
    assert g.own(7, 1)[0] == 1 and g.own(7, 2)[0] == 1
    g.UNITS[1].x = 5
    g.beat()
    assert g.own(7, 1)[0] == 0 and g.own(7, 2) == (1, -3, 4)


@test("ai-muster-call had him stand: its order goes as ours comes, and it leaves him to us after")
def _():
    L, C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4)")
    C.set(True)
    assert g.own(7, 1)[1] == -40
    g.call(1)
    S.start()
    assert g.own(7, 1) == (1, -3, 4), (g.own(7, 1), S.WATCH.error)
    C.look()
    assert g.own(7, 1) == (1, -3, 4) and L.eval("next(SITE['ai-overseer/muster-call'])") is None


@test("switched off under way, or a save loaded: every order of ours comes off")
def _():
    for how in ("off", "load"):
        L, _C, S, g = world(TITAN + "SHUT = true man(7, 1, -30, 4)")
        g.call(1)
        S.start()
        if how == "off":
            L.execute("FEAT.SWITCH.call_soldier = false")
            g.beat()
        else:
            S.stop(True)
        assert g.own(7, 1)[0] == 0 and L.eval("next(SITE['ai-overseer/gate-soldier'])") is None, how


REAL = r"""
local E, F, C, src = ...
local G, site = E.G, {}
ORDERS = {}
local pos = {orders = setmetatable({}, {__len = function() return #ORDERS end, __index = function(_, k)
  if k == 'insert' then return function(_, _, o) ORDERS[#ORDERS + 1] = o end end
  if k == 'erase' then return function(_, j) table.remove(ORDERS, j + 1) end end
  return ORDERS[k + 1] end})}
local sq = {id = 7, orders = {}, positions = {pos}}
local U = setmetatable({site_get = function(k, d) return site[k] or d end, site_put = function(k, v) site[k] = v return true end,
  abs_tick = function() return G.t end, fort_entity = function() return {squads = {7}} end, name_of = function() return 'x' end}, {__index = E.reqscript('ai-util')})
local S
local mods = {['ai-util'] = U, ['ai-gate-soldier'] = nil, ['ai-status'] = {is_halted = function() return false end}, ['ai-army'] = {on_mission = function() return false end},
  ['ai-military'] = {ai_order = function() return true end, insane_own = function() return false end},
  ['ai-muster-call'] = {posts = function() return {['1'] = {x = 100, y = 149, z = 171}} end, leave = function() end},
  ['ai-past-beast'] = {leave = function() end, blocked = function() return false end},
  ['ai-feat-muster'] = {occupant = function() return G.citizens[1] end, needy = function() return false end, has_own_order = function() return false end,
     soldier_state = function() return {ready = true} end}}
for _, e in ipairs({E, F}) do
  local old = e.reqscript
  e.reqscript = function(n) if n == 'ai-gate-soldier' and S then return S end return old(n) end
end
if src then
  S = setmetatable({}, {__index = E})
  local old = E.reqscript
  S.reqscript = function(n) return mods[n] or old(n) end
  S.df = setmetatable({squad = {find = function() return sq end}, squad_order_kill_listst = {is_instance = function() return false end},
    squad_order_movest = {is_instance = function() return true end, new = function() return {pos = {}, delete = function() end} end}}, {__index = E.df})
  S.dfhack = setmetatable({units = setmetatable({isActive = function() return true end, getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end}, {__index = E.dfhack.units})}, {__index = E.dfhack})
  G.citizens[1].mood = -1
  assert(load(src, 'ai-gate-soldier', 't', S))()
end
return S
"""


def lone_soldier(on):
    """The bench's Cyclops 200 tiles off, the gate shut, a soldier 42 tiles out; he walks where his own order says, 10 ticks a tile, never by the burrow."""
    need_lua()
    E, G, F, C = TX.shut_out(308)
    if on is not None:
        F.switch(TX.t({"call_soldier": on}))
    p = ROOT / "lua" / "ai-gate-soldier.lua"
    TX.TG.LUA.execute(REAL, E, F, C, p.read_text(encoding="utf-8") if p.exists() else None)
    opened = False
    for _ in range(120):
        o, u = TX.TG.LUA.eval("ORDERS[#ORDERS]"), G.citizens[1].pos
        if o is not None:
            u.x += (o.pos.x > u.x) - (o.pos.x < u.x)
            u.y += (o.pos.y > u.y) - (o.pos.y < u.y)
        G.advance(10)
        opened = opened or not TX.TG.shut(G)
    return opened, G, TX.TG.LUA.eval("#ORDERS")


@test("the whole way, with the gates' own files: he walks to the gate, it opens briefly for him, he goes in, it is shut again, his order gone")
def _():
    opened, G, left = lone_soldier(True)
    assert opened and G.citizens[1].pos.x <= 107 and TX.TG.shut(G) and left == 0, (opened, G.citizens[1].pos.x, left)


@test("off as shipped he stands where he stood and the gate stays shut (as it was)")
def _():
    opened, G, left = lone_soldier(None)
    assert not opened and G.citizens[1].pos.x == 150 and left == 0


@test("the switch: off, on trial, and told to the game")
def _():
    from features import f_gates
    from switches_off import TRIAL
    assert f_gates.CONFIG["gates_call_soldier_on"] is False and "gates_call_soldier_on" in TRIAL
    s = {"entrances": {"gates_watch": {"on": True, "pulse_on": True, "split_on": True, "call_soldier_on": False}}}
    for want in (False, True):
        ps = []
        f_gates.switch_rule(s, SimpleNamespace(cfg=dict(f_gates.CONFIG, gates_call_soldier_on=want)), ps, [])
        assert [p.action.get("call_soldier") for p in ps] == ([True] if want else []), ps


if __name__ == "__main__":
    finish()
