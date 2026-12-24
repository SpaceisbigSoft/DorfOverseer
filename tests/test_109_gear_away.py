"""(0.109) A weapon given to a soldier who cannot walk to it is no weapon (planner_gear_away, lua weapons_away).

The bench, 23 Dec, goblins on 0.108.1 (scn-20261223223337-3d9d): probe-squads.json has both soldiers' weapons
"given 1", on the ground at x109-110 y149 z171 beside the gate; the gate shut on day 1.25, and the run ended with
"soldiers 3, armed 0" and "1 squad with a weapon in every hand".

    python tests/test_109_gear_away.py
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

harness.finish = lambda *a: None                    # (these files end in a bare finish(): only their helpers here)
import test_1072_army as TA  # noqa: E402
import test_military as TM  # noqa: E402
harness.finish = finish
from lua_modules_util import module_src  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
import planner_gear_away as AW  # noqa: E402
import scenario_health as SH  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import TICKS_PER_DAY, _traits, player_rules  # noqa: E402

CFG = TA.CFG
KIT = {k: {"entries": 0, "given": 0} for k in ("body", "helms", "pants", "gloves", "boots")}


def fort(day=0.0, alarm=True, orders=0, spare=None, held=0, **away):
    """The goblins' fort: three places given a weapon, `away` the bridge's count of those out of reach."""
    s = TA.fort(sq=[TA.squad(3, 3)], alarm=alarm, armed=held, spare_weapons=spare or {}, weapon_gaps=0, kit=KIT,
                shields={"entries": 0, "given": 0}, **({"weapons_away": away} if away else {}))
    s["date"]["tick"] = 208 + int(day * TICKS_PER_DAY)
    s["orders"] = [{"id": 5, "recipe": "metal_battle_axe", "by_ai": True, "amount_left": orders}] if orders else []
    return s


def row(s, m, cfg=CFG):
    return GA.arms_truth(s, m, cfg, player_rules(s), _traits(s), 11, s["military"]["squads"], False)["rows"]["weapons"]


@test("weapons outside the shut gate: made anew after half a day of the alarm, a week in peace, once, for those at a forge")
def _():
    m, far = Memory(), dict(n=3, forge=3, fillable=0)
    assert row(fort(0, **far), m)["missing"] == 0, "the gate may open again in an hour"
    r = row(fort(0.6, **far), m)
    assert r["missing"] == 3 and r["empty"] == 3, r
    assert row(fort(0.6, **far), m, TA.off("gear_away_on"))["missing"] == 0
    m = Memory()
    row(fort(0, **far), m)
    assert row(fort(0.6, orders=3, **far), m)["missing"] == 0, "on order: not twice"
    assert row(fort(0.6, spare={"ITEM_WEAPON_MACE": 1}, **far), m)["missing"] == 3, "the mace lies out there too"
    assert row(fort(0.6, spare={"ITEM_WEAPON_AXE_BATTLE": 1}, **dict(far, fillable=1)), m)["missing"] == 2, "one is made"
    assert row(fort(0.6, n=3, forge=1, fillable=0), m)["missing"] == 1, "two are shut out: they come home first"
    assert row(fort(0.7), m)["missing"] == 0 and row(fort(0.8, **far), m)["missing"] == 0, "in reach once: a new wait"
    m = Memory()
    assert row(fort(0, alarm=False, **far), m)["missing"] == 0 and row(fort(2, alarm=False, **far), m)["missing"] == 0
    assert row(fort(8, alarm=False, **far), m)["missing"] == 3


@test("a free weapon in reach takes the far one's place: at once in a danger, after a day in peace")
def _():
    def swaps(s, m=None, **cfg):
        p, n = [], []
        AW.swap_near(s, SimpleNamespace(cfg=dict(CFG, **cfg), memory=m or Memory(), traits=None), p, n)
        return [(x.rule, x.action["type"], x.action["away"], x.priority) for x in p], n
    one = dict(n=3, forge=3, fillable=1)
    got, notes = swaps(fort(**one))
    assert got == [("arms_near", "assign_weapons", True, 1)] and "3 soldier(s) can't walk" in notes[0], (got, notes)
    assert swaps(fort(**dict(one, fillable=0)))[0] == [] and swaps(fort())[0] == []
    assert swaps(fort(**one), gear_away_on=False) == ([], [])
    m = Memory()
    assert swaps(fort(0, alarm=False, **one), m)[0] == [] and swaps(fort(1, alarm=False, **one), m)[0][0][3] == 3


@test("the bench's numbers: armed is a weapon in hand, not one given")
def _():
    def of(power, **gear):
        return SH.of_state({"military": {"squads": [{"members": 3, "power": power}], "gear": gear}})
    h = of({"armed": 3, "in_hand": 0}, soldiers=3, armed=0, held={"armed": 0})
    assert h["squads_armed"] == 0 and h["soldiers_armed"] == 0, h
    assert of({"armed": 3, "in_hand": 3}, soldiers=3, armed=3, held={"armed": 3})["squads_armed"] == 1
    assert of({"armed": 3}, soldiers=3, armed=1, held={"armed": 3})["soldiers_armed"] == 3, "off duty, still in hand"
    h = of({"armed": 3}, soldiers=3, armed=2)
    assert h["squads_armed"] == 1 and h["soldiers_armed"] == 2, "an older bridge, as before"


@test("lua: the given axe outside is counted, and swapped for one in reach; never one in reach, or in someone's hands")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    fake = TM.ARMS_FAKE.replace("assert(load(src", """
where[99] = {200, 0, 0}                                  -- the third axeman's own axe, beyond the gate
local ax99 = axe(99, 1, 200)
items.WEAPON:insert('#', ax99)
eq.items_assigned.WEAPON:insert('#', 99)
env.GROUP, env.HOLDER = 1, nil
env.df.item = {find = function(id) for i = 0, #items.WEAPON - 1 do
    if items.WEAPON[i].id == id then return items.WEAPON[i] end end end}
env.df.building_type, env.df.workshop_type = {Workshop = 1}, {MetalsmithsForge = 2, MagmaForge = 3}
env.df.global.world.buildings = {all = {{type = 2, x1 = 5, x2 = 7, y1 = 0, y2 = 2, z = 0, getType = function() return 1 end}}}
env.dfhack.items.getHolderUnit = function(it) return it.id == 99 and env.HOLDER or nil end
env.dfhack.maps = {canWalkBetween = function(a, b) return b.x < 100 end, getWalkableGroup = function() return env.GROUP end}
assert(load(src""", 1)
    env, eq, sq7, _sq8 = lua.execute(fake, module_src("ai-military.lua"))
    n = lua.eval("function(v) return #v end")
    seq = lambda v: [v[i] for i in range(n(v))]
    r = env.weapons_away()
    assert (r.n, r.forge, r.fillable) == (1, 1, 0), dict(r)      # both free axes go to the two empty places first
    env.HOLDER = lua.table()
    assert env.weapons_away() is None
    env.HOLDER, env.GROUP = None, 0
    assert env.weapons_away() is None, "a soldier in no walk group says nothing"
    env.GROUP = 1
    assert env.assign_weapons(False, 10).assigned == 3           # without `away`: the full entry is left alone
    p2 = sq7.positions[2].equipment
    assert seq(p2.uniform[0][0].assigned) == [99] and env.assign_weapons(False, 10, True).rejected
    lua.execute("local env, eq = ...; eq.items_unassigned.WEAPON:insert(0, 36)", env, eq)      # one forged inside
    r = env.weapons_away()
    assert (r.n, r.fillable) == (1, 1), dict(r)
    assert seq(p2.uniform[0][0].assigned) == [99], "the count changes nothing"
    r = env.assign_weapons(False, 10, True)
    assert r.ok and r.swapped == 1 and seq(p2.uniform[0][0].assigned) == [36] and seq(p2.assigned_items) == [36], dict(r)
    assert 99 in seq(eq.items_unassigned.WEAPON) and 99 not in seq(eq.items_assigned.WEAPON)
    assert env.weapons_away() is None and env.assign_weapons(False, 10, True).rejected, "done once"


finish()
