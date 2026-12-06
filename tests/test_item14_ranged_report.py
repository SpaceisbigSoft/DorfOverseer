"""(item14) Crossbow soldiers without crossbows: which is it?

5 Dec ~21:07, forts A, E, F (B too): 10-12 crossbows, 10 crossbow places,
4-8 quivers given, `ranged_armed` 0 and `quivers_carried` 0, while C and D
(the same code) read 10 and 8-9 - and their squads' own `power` agrees
(`ranged_power` 0, no wooden weapon held), so the counts are right and the
soldiers truly don't hold them. They can't say why: A's crossbow squad sat
Off duty, E/F/B's on "Staggered training" (DF's months off: gear put away,
which `on_duty` reads as on duty) after raids. The gear report now says per
crossbow place (lua/ai-military-gear-ammo.lua ranged_report, via army_gear):
this month's duty from the squad's schedule, where the crossbow on the
weapon entry is, where the quiver is and the bolts in it, the squad's bolts.

    python tests/test_item14_ranged_report.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

try:
    import lupa  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import test_military as TM  # noqa: E402  (its tests run only as __main__)


def setup(extra: str = ""):
    lua, n, env, eq, sq7, sq8 = TM.army()
    lua.execute(r"""local env, sq8 = ...
        local W = env.df.global.world.items.other.WEAPON
        local Q = env.df.global.world.items.other.QUIVER
        local byid = {}
        for i = 0, 4 do byid[W[i].id] = W[i] end
        for i = 0, 1 do byid[Q[i].id] = Q[i] end
        local bolts = {id = 91, flags = {}, getStackSize = function() return 25 end}
        byid[91] = bolts
        env.df.item.find = function(id) return byid[id] end
        -- 104 holds crossbow 44 in hand and wears quiver 81 (25 bolts in it);
        -- 105's crossbow 46 lies in a bin behind the closed door (x5), no quiver
        local x46 = {id = 46, flags = {in_inventory = true}, sub = 6}
        byid[46] = x46
        W[3].flags = {in_inventory = true}
        Q[0].flags = {in_inventory = true}
        sq8.positions[0].equipment.uniform[2][0].assigned:insert('#', 44)
        sq8.positions[1].equipment.uniform[2][0].assigned:insert('#', 46)
        sq8.positions[0].equipment.quiver = 81
        sq8.ammo.ammunition:insert('#', {assigned = {[0] = 91}})
        local u104 = {id = 104, inventory = {[0] = {item = W[3], mode = 1}, [1] = {item = Q[0], mode = 2}}}
        env.df.unit.find = function(id) if id == 104 then return u104 end return {id = id, inventory = {}} end
        env.df.inv_item_role_type = {[1] = 'Weapon', [2] = 'Strapped', Weapon = 1, Strapped = 2}
        env.dfhack.items.getHolderUnit = function(it) if it == W[3] or it == Q[0] then return u104 end end
        env.dfhack.items.getContainer = function(it) if it == x46 then return {} end end
        env.dfhack.items.getContainedItems = function(it) if it == Q[0] then return {[0] = bolts} end return {} end
        local gp = env.dfhack.items.getPosition
        env.dfhack.items.getPosition = function(it) if it == x46 then return 5, 0, 0 end return gp(it) end
        env.dfhack.units.isDead = function() return false end
        env.dfhack.units.isActive = function() return true end
        -- the schedule: this month a TRAIN order for place 0 only
        env.df.squad_order_type = {TRAIN = 7}
        env.df.global.cur_year_tick = 33600 * 2 + 5
        local train = {getType = function() return 7 end}
        sq8.cur_routine_idx = 1
        sq8.schedule = {routine = {[1] = {month = {[2] = {orders = {[0] = {order = train,
                                                                           positions = {[0] = true, [1] = false}}}}}}}}
    """ + extra, env, sq8)
    return lua, env.reqscript("ai-military-gear"), sq8


@test("each crossbow place: duty this month, the crossbow held or where it lies (a bin, out of reach), the quiver and its bolts")
def _():
    lua, env, sq8 = setup()
    r = env.ranged_report()
    why = dict(r.why)
    assert why == {"crossbow held": 1, "crossbow in a bin+unreachable": 1, "quiver held:Strapped": 1,
                   "quiver none given": 1, "duty train": 1, "duty none": 1}, why
    det = [r.detail[i] for i in range(1, len(r.detail) + 1)]
    assert det[0] == ("squad 8 place 0: duty train, crossbow held, quiver held:Strapped, 25 bolts in it, "
                      "squad bolts 25"), det
    assert det[1] == ("squad 8 place 1: duty none, crossbow in a bin+unreachable, quiver none given, - bolts in it, "
                      "squad bolts 25"), det


@test("a crossbow off the map (left on a raid), carried in the off hand, forbidden; no schedule read: duty '?'")
def _():
    lua, env, sq8 = setup(r"""
        W[3].flags = {removed = true}
        x46.flags = {on_ground = true, forbid = true}
        env.dfhack.items.getPosition = function() return 0, 0, 0 end
        sq8.schedule = nil
    """)
    why = dict(env.ranged_report().why)
    assert why.get("crossbow off the map") == 1 and why.get("crossbow on the ground+forbidden") == 1, why
    assert why.get("duty ?") == 2, why
    lua, env, sq8 = setup("u104.inventory[0].mode = 2")
    assert dict(env.ranged_report().why).get("crossbow held:Strapped") == 1


@test("army_gear puts it in the gear report (ranged_why, ranged_detail); a fort without crossbow places adds nothing")
def _():
    lua, env, sq8 = setup()
    G = env
    out = lua.table()
    G.army_gear(out)
    assert dict(out.ranged_why).get("crossbow held") == 1 and out.ranged_detail[1].startswith("squad 8 place 0")
    lua.execute("local sq8 = ...; for i = 0, 1 do sq8.positions[i].occupant = -1 end", sq8)
    out = lua.table()
    G.army_gear(out)
    assert out.ranged_why is None and out.ranged_detail is None


if __name__ == "__main__":
    finish()
