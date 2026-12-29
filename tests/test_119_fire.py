"""The fire watch brakes on the same look and keeps engine ownership through a load.

    python tests/test_119_fire.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402

lua_test = make_test(before=need_lua)

WORLD = r"""
local siege_src, gates_src, fire_src = ...
local use_key = 'ai-overseer/siege-use'
local W = {site = {['ai-overseer/siege-engines'] = {5, 6}}, mods = {}, b = {},
           pending = {}, bolts = 101, loaded = true, fire = true, halted = false}
function key(x, y, z) return (z * 4096 + y) * 4096 + x end
function W.unit(id, x)
    return {id = id, pos = {x = x, y = 1, z = 1}, flags1 = {merchant = false, caged = false, chained = false}}
end
W.soldier = W.unit(1, 1)
W.soldier.military = {squad_id = 4}
W.foe = W.unit(2, 30)
W.foe.invader, W.foe.danger = true, true
W.units = {W.soldier}
W.citizens = {W.soldier}
function W.raid() W.units[2] = W.foe end
function W.mode() return W.b[5].action end
function W.remembered() return W.site[use_key]['5'] end

local function engine(id, action, kind)
    W.b[id] = {id = id, action = action, type = kind, name = 'AI bolt thrower', jobs = {},
               getType = function() return 'SiegeEngine' end,
               getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end,
               contained_items = {{item = {getType = function() return 7 end,
                                            getStackSize = function() return W.bolts end}}}}
end
engine(5, 0, 2)
engine(6, 2, 1)
engine(7, 0, 2)
local acts = {[0] = 'NotInUse', [1] = 'KeepLoaded', [2] = 'PrepareToFire', [3] = 'FireAtWill'}
for i = 0, 3 do acts[acts[i]] = i end
W.bridge = {gate_flags = {raised = true, lowering = false, raising = false, collapsing = false}}
W.door = {door_flags = {closed = true, forbidden = true}}
W.b[90], W.b[91] = W.bridge, W.door
df = {
    global = {world = {units = {active = W.units}}},
    building_type = {SiegeEngine = 'SiegeEngine'}, siegeengine_type = {Ballista = 1, BoltThrower = 2},
    siegeengine_action = acts, item_type = {[7] = 'AMMO'}, building = {find = function(id) return W.b[id] end},
}
dfhack = {
    maps = {getTileFlags = function() return {} end},
    units = {
        getCitizens = function(all) assert(all == true) return W.citizens end,
        isAlive = function(u) if u.unread then error('unread unit') end return not u.dead end,
        isInvader = function(u) return u.invader == true end,
        isDanger = function(u) return u.danger == true end,
        isHidden = function(u) return u.hidden == true end,
        isMerchant = function(u) return u.merchant == true end,
        isVisitor = function(u) return u.visitor == true end,
        isDiplomat = function(u) return u.diplomat == true end,
    },
    timeout = function(n, unit, f)
        assert(n == 50 and unit == 'ticks')
        W.pending[#W.pending + 1] = f
        return #W.pending
    end,
}
W.mods['ai-util'] = {
    site_get = function(k, d) return W.site[k] or d end,
    site_put = function(k, v) if W.reject_save then return false end W.site[k] = v return true end,
}
W.mods['ai-feat-weres'] = {kept_ids = function() return {[1] = true} end}
W.mods['ai-defence-audit'] = {switch = function(n) return W[n] end}
function reqscript(n) return assert(W.mods[n], n) end
local function module(src, name)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, name, 't', env))()
    W.mods[name] = env
    return env
end
W.siege = module(siege_src, 'ai-siege')
W.gates = module(gates_src, 'ai-gates')
W.map = {scanned = true, inside = {[key(1, 1, 1)] = true}, closed = {[1] = true},
         entrances = {{id = 1, kind = 'surface', equipment = {{id = 91, kind = 'door'}},
                       outer = {{id = 90, kind = 'bridge'}}}, {id = 2, kind = 'cavern', equipment = {}}}}
W.gates.GATES = W.map
W.F = module(fire_src, 'ai-thrower-fire')
W.read_halt = W.F.GAME.halted
function W.known_halt() W.F.GAME.halted = function() return W.halted end end
function W.beat() assert(table.remove(W.pending, 1), 'no look due')() end
return W
"""


def world():
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(
        WORLD,
        hub_src("ai-siege.lua"),
        (ROOT / "lua" / "ai-gates-watch.lua").read_text(encoding="utf-8"),
        (ROOT / "lua" / "ai-thrower-fire.lua").read_text(encoding="utf-8"),
    )


@lua_test("fire: a real invasion starts one watch, and every unsafe look applies the brake")
def _():
    w = world()
    f = w.F
    f.ensure()
    assert w.mode() == 1 and len(w.pending) == 0

    w.raid()
    f.ensure()
    f.ensure()
    assert len(w.pending) == 1
    w.beat()
    assert w.mode() == 1, "the default halt reader cannot clear the watch"

    w.known_halt()
    w.bridge.gate_flags.raising = True
    w.bridge.gate_flags.raised = False
    w.beat()
    assert w.mode() == 1, "the booked close and the rising bridge are too early"
    w.bridge.gate_flags.raised = True
    w.bridge.gate_flags.raising = False
    w.beat()
    assert w.mode() == 3 and w.remembered() == "FireAtWill"

    w.bolts = 85
    w.beat()
    row = f.report()[1]
    assert (row.id, row.looks_firing, row.bolts_start, row.bolts_now) == (5, 2, 101, 85)
    assert (w.b[6].action, w.b[7].action) == (2, 0)

    w.soldier.pos.x = 40
    assert w.gates.citizens_outside() == 0 and w.gates.citizens_outside(True) == 1
    w.beat()
    assert w.mode() == 1 and w.remembered() == "KeepLoaded"
    w.soldier.pos.x = 1
    w.beat()
    assert w.mode() == 3

    for obj, name, bad, good in (
        (w.door.door_flags, "closed", False, True),
        (w.bridge.gate_flags, "lowering", True, False),
        (w.map, "scanned", False, True),
        (w, "halted", True, False),
        (w, "halted", None, False),
        (w.soldier, "unread", True, False),
    ):
        obj[name] = bad
        w.beat()
        assert w.mode() == 1 and w.remembered() == "KeepLoaded", name
        obj[name] = good
        w.beat()
        assert w.mode() == 3, name

    w.fire = False
    f.ensure()
    assert w.mode() == 1 and not f.RUNNING
    w.beat()
    assert len(w.pending) == 0
    w.fire = True
    f.ensure()
    w.beat()
    assert w.mode() == 3
    w.loaded = False
    w.beat()
    assert w.mode() == 1 and w.remembered() == "KeepLoaded" and len(w.pending) == 0


@lua_test("fire: guests, caravans, and dangers inside keep the bolts in")
def _():
    w = world()
    w.known_halt()
    w.raid()
    w.F.ensure()
    w.beat()
    assert w.mode() == 3

    other = w.unit(3, 30)
    other.visitor = True
    w.units[3] = other
    w.beat()
    assert w.mode() == 1
    other.pos.x = 1
    w.beat()
    assert w.mode() == 3

    other.visitor = False
    other.flags1.merchant = True
    w.beat()
    assert w.mode() == 1, "a caravan anywhere keeps the bolts in"
    other.flags1.merchant = False
    other.danger = True
    other.hidden = True
    w.beat()
    assert w.mode() == 1, "a hidden danger inside still counts"
    w.units[3] = None
    w.beat()
    assert w.mode() == 3

    w.foe.pos.x = 1
    w.beat()
    assert w.mode() == 1 and w.F.RUNNING
    w.foe.pos.x = 30
    w.beat()
    assert w.mode() == 3
    w.foe.invader = False
    w.beat()
    assert w.mode() == 1 and len(w.pending) == 0 and not w.F.RUNNING


@lua_test("fire: a load brakes before arming again, and a failed record write keeps the bolts in")
def _():
    w = world()
    f = w.F
    w.known_halt()
    w.raid()
    f.ensure()
    w.beat()
    assert w.remembered() == "FireAtWill" and len(w.pending) == 1

    f.unload()
    w.map.scanned = False
    f.ensure()
    assert w.mode() == 1 and w.remembered() == "KeepLoaded"
    w.beat()
    assert len(w.pending) == 1, "an old callback must not start a second watch"
    w.beat()
    assert w.mode() == 1 and f.report()[1].looks_firing == 0

    w.map.scanned = True
    w.reject_save = True
    w.beat()
    assert w.mode() == 1
    w.reject_save = False
    w.beat()
    assert w.mode() == 3 and w.remembered() == "FireAtWill"

    w.reject_save = True
    w.bridge.gate_flags.lowering = True
    w.beat()
    assert w.mode() == 1
    w.reject_save = False
    w.beat()
    assert w.remembered() == "KeepLoaded"
    w.b[5].action = 2
    w.bridge.gate_flags.lowering = False
    w.beat()
    assert w.mode() == 2, "the player's setting wins"


if __name__ == "__main__":
    finish()
