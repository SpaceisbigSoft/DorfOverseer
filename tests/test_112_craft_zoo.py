"""(0.112 craft) Why no beast was caught and no dog trained: the cage traps' mechanisms, one dog asked for twice,
and what each training order waits on.

    python tests/test_112_craft_zoo.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_zoo as Z  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402
from planner_mechanisms import MECHANISM_CONFIG  # noqa: E402

features.load()
WAR, CALM = {"militarism": 124, "fortification": 120}, {"agriculture": 120, "husbandry": 80}


def fort(mech=4, cages=(0, 0, 5), **kw):
    s = {"date": {"year": 257, "tick": 202175}, "dwarves": {"adults": 78}, "stocks": {"food": 9000, "drink": 900},
         "zoo_watch": {"grounds": 1, "stale": 0, "orders": 2, "beasts": 0, "asked": 0, "shown": 0},
         "siege_lane": {"cages": dict(zip(("traps", "empty", "free"), cages))}, "entrances": {"free_mechanisms": mech, "entrances": []},
         "buildings": {"workshops": {"Mechanics": 1}, "furnaces": {}, "other": {}}, "orders": [], "stone_use": {"usable": 200},
         "society": {"animals": {}}, "herd": {}}
    s.update(kw)
    return s


def asked(s, traits=WAR, before=(), **cfg):
    m = Memory()
    m.ext = {"zoo": {}}
    ps = list(before)
    Z.rule(s, NS(memory=m, cfg={**PLANNER_CONFIG, **cfg}, citizens=95, traits=traits, rules={}, now=0), ps, [])
    return ps


@test("the features load whole, the new switches on")
def _():
    assert not features.ERRORS, features.ERRORS
    assert PLANNER_CONFIG["zoo_catch_on"] is True and PLANNER_CONFIG["zoo_share_on"] is True


@test("25 Dec: five cages free, no cage trap, and the stock rule stops at fewer mechanisms than the traps wait for: more are made")
def _():
    need = PLANNER_CONFIG["defence_cages_a_gate"] + 2
    assert MECHANISM_CONFIG["mechanism_reserve"] < need, "else nothing was ever in the way"
    ps = asked(fort(mech=4))
    assert [p.rule for p in ps] == ["zoo_catch"] and ps[0].action["recipe"] == "mechanisms", ps
    assert 4 + ps[0].action["amount"] >= need
    assert asked(fort(mech=4), zoo_catch_on=False) == []


@test("no mechanisms for traps that stand, for no cages, for a fort of no traps, twice, in an alarm, or when the traps' own switch is off")
def _():
    assert asked(fort(mech=5)) == []                                   # enough: planner_defence lays them
    assert asked(fort(cages=(3, 0, 5))) == []                          # they stand
    assert asked(fort(cages=(0, 0, 2))) == []                          # nothing to load them with
    assert asked(fort(civ_alert=True)) == []
    assert asked(fort(), defence_sneaks_on=False) == []
    assert asked(fort(stone_use={"usable": 3})) == []
    assert asked(fort(entrances=[])) == [] and asked(fort(siege_lane=None)) == []
    links = Proposal("mechanism_stock", {"type": "work_order", "recipe": "mechanisms", "amount": 3}, "links", 3, True)
    assert asked(fort(), before=[links]) == [links]


def both(war, hunt):
    return [Proposal("train_hunt", {"type": "train_hunt", "max": hunt}, "h", 6), Proposal("war_animals", {"type": "train_war", "max": war}, "w", 6)]


def dogs(n, war=0, hunters=1):
    return fort(mech=9, society={"animals": {"war_candidates": n, "war_trained": war}}, herd={"hunt_candidates": n, "hunters": hunters})


@test("one dog for two trainers: one order goes out (A and F, every year: the war's was refused), two dogs: one each, enough: both as asked")
def _():
    ps = asked(dogs(1), before=both(1, 1))
    assert [p.rule for p in ps] == ["war_animals"], ps                 # the hunters have a dog, the war none
    ps = asked(dogs(1, war=2, hunters=0), before=both(1, 1))
    assert [p.rule for p in ps] == ["train_hunt"], ps
    ps = asked(dogs(2), before=both(2, 2))
    assert [(p.rule, p.action["max"]) for p in ps] == [("train_hunt", 1), ("war_animals", 1)], ps
    ps = asked(dogs(8), before=both(3, 2))
    assert [p.action["max"] for p in ps] == [2, 3]
    assert len(asked(dogs(1), before=both(1, 1), zoo_share_on=False)) == 2
    lone = both(1, 1)[:1]
    assert asked(dogs(1), before=lone) == lone


need_lua()
from test_110_stores_lua import act, world  # noqa: E402,F401


@test("the report says what each training order waits on")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      W.units[1] = {flags1 = {}, relationship_ids = {PetOwner = 55}}
      W.units[2] = {flags1 = {caged = true}, relationship_ids = {PetOwner = -1}}
      W.env.dfhack.units.isAdult = function() return true end
      W.env.dfhack.units.isTame = function(u) return u ~= W.units[2] end
      local function o(id, f) return {animal_id = id, flags = f} end
      W.env.df.global.plotinfo.training.training_assignments =
        W.vec({o(1, {train_hunt = true, any_trainer = true}), o(2, {train_war = true}), o(3, {})})
    """)
    who = w.mods["zoo"].waiting()
    a, b, c = who[1], who[2], who[3]
    assert a.pet is True and a.hunt is True and a.any is True and a.caged is None and a.gone is None, dict(a)
    assert b.pet is None and b.caged is True and b.war is True and b.wild is True, dict(b)
    assert c.gone is True and c.pet is None, dict(c)


if __name__ == "__main__":
    sys.exit(finish())
