"""(0.114 bolts) Metal is the fight's, wood and bone the range's, and a bone is 5 bolts (brain/planner_bolt_supply.py,
lua sort_bolts). Fort B's long game of 25 Dec: ten archers, the reserve at 287 bolts all year though 400 were asked,
27 lots of iron shot at the range in 127 days, then orders of 2 to 4 bones for gaps of 100 bolts.

    python tests/test_114_bolts_supply.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_bolt_supply as S  # noqa: E402
import planner_bolts as PB  # noqa: E402
from effects import bolts_supply as E  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from test_item2_war_bolts import XBOW, a_fort, order  # noqa: E402


def fort_b(units=317, kept=287, train_metal=0, kept_metal=100, reserve=250, bones=12, bone_units=60, bars=60, wood=227, **gear):
    s, g = a_fort(bolts=units, bars={"IRON": bars}, weapon_gaps=0, armed=20, **gear)
    q = s["military"]["squads"][1]
    q.update(routine="Constant training", orders=0, power={"bow": 4.6})
    q["ammo"] = {"assigned": 38, "items": 38, "specs": 2, "wanted": 500, "raises": True, "units": units, "reserve": reserve,
                 "reserve_units": kept, "reserve_metal": kept_metal, "train_metal": train_metal}
    s["needs"] = dict(s.get("needs") or {}, bones=bones, bone_units=bone_units)
    s["stocks"]["wood"] = wood
    return s, g


def ask(s, g, m=None, **cfg):
    p = []
    PB.bolts_order(s, g, {**CFG, "gear_metal_on": False, **cfg}, p, m or Memory(), 10, 500, True, s["stocks"]["wood"])
    return [x.action for x in p]


def orders(*a, **kw):
    return [(x["recipe"], x["amount"], x.get("practice", False)) for x in ask(*a, **kw) if x["type"] == "work_order"]


@test("B: the fight has its bolts, so bone for the range, as many bones as the gap takes; before: iron for 'the fight'")
def _():
    s, g = fort_b()
    assert orders(s, g) == [("bone_bolts", 20, True)], ask(s, g)               # 250 - 30 there: 220 bolts, 20 bones an order
    assert orders(*fort_b(units=477)) == [("bone_bolts", 12, True)]              # 60 bolts: 12 bones
    assert orders(*fort_b(units=536)) == []
    old = orders(s, g, gear_bolt_supply_on=False)
    assert old and old[0][2] is False, old
    for k in ("train_metal", "reserve_metal"):
        s["military"]["squads"][1]["ammo"].pop(k)
    assert orders(s, g) == old, "an older bridge: as before"


@test("never metal for the range: without bones the wood allowed, without that nothing")
def _():
    m = Memory()
    s, g = fort_b(bones=3)
    assert orders(s, g, m) == [("wooden_bolts", 3, True)]
    m.ext["bolt_wood"] = {"year": s["date"]["year"], "now": {"all": 37, "bolts": 10}, "last": {}}
    assert orders(s, g, m) == []
    assert orders(*fort_b(bones=6, bone_units=6, units=290), m) == [("bone_bolts", 1, True)]


@test("the fight short: metal for just that; metal on its way to the reserve is counted; an order for the range doesn't stop it")
def _():
    assert orders(*fort_b(units=200, kept=190)) == [("metal_bolts", 3, False)]
    assert orders(*fort_b(units=265, kept=190, train_metal=75))[0][0] != "metal_bolts"
    s, g = fort_b(units=100, kept=90)
    s["orders"] = [order(1, "bone_bolts", 9)]
    assert orders(s, g)[0][0] == "metal_bolts"
    s["orders"].append(order(2, "metal_bolts", 4))
    assert orders(s, g) == []
    s, g = fort_b(units=230, kept=200)
    s["orders"] = [order(1, "bone_bolts", 9)]
    assert orders(s, g) == []
    assert orders(*fort_b(units=60, kept=60, bars=0))[0][:1] == ("bone_bolts",), "no metal: bone for the fight"


@test("the year's share counts bolts: 58 lots of bone are 12 of the 80, not 58")
def _():
    m = SimpleNamespace(ext={})
    PB.record_practice({"recipe": "bone_bolts", "amount": 58, "practice": True}, {"ok": True}, m, 257 * 403200)
    assert m.ext["bolt_practice"]["lots"] == 11.6 and PB.practice_lots(m, 10, CFG, 257) == 68.4
    PB.record_practice({"recipe": "wooden_bolts", "amount": 3, "practice": True}, {"ok": True}, m, 257 * 403200)
    assert m.ext["bolt_practice"]["lots"] == 14.6


def sorts(**kw):
    s, g = fort_b(**{k: v for k, v in kw.items() if k not in ("orders", "alarm")})
    s["military"]["squads"][1]["orders"] = kw.get("orders", 0)
    s["civ_alert"] = kw.get("alarm", False)
    return [x for x in ask(s, g) if x["type"] != "work_order"]


@test("the reserve is what ten carry, metal goes onto it; settled: nothing; not in a fight or an alarm")
def _():
    act = [{"type": "gear_bolts_sort", "squad_id": 202, "reserve": 250}]
    assert sorts(reserve=400) == act and sorts(train_metal=25) == act
    assert sorts() == [] and sorts(orders=1, reserve=400) == [] and sorts(alarm=True, reserve=400) == []
    assert sorts(reserve=0, kept=0) == [{"type": "split_bolts", "squad_id": 202, "reserve": 250}]
    assert sorts(train_metal=50, kept_metal=250) == [], "at half of what the squad asks for the reserve grows no more"
    f, a = E.EFFECTS[0]["check"], act[0]
    assert f(None, fort_b()[0], a, {}) is True and f(None, fort_b(train_metal=25)[0], a, {}) is False and f(None, {}, a, {}) is None
    assert E.MEASURES[0]["read"](fort_b()[0]) == 3.0 and E.MEASURES[1]["read"](fort_b(train_metal=25)[0]) == 25


@test("the season's line: shot at the range, made, the skill; what goes while the squad is out is the fight's")
def _():
    m = SimpleNamespace(ext={})

    def look(day, units, bow, out=0):
        s, _ = fort_b(units=units, kept=250)
        s["date"] = dict(s["date"], year=257, tick=day * 1200)
        q = s["military"]["squads"][1]
        q.update(orders=out, power={"bow": bow})
        S.note_shot(s, m, CFG)
    look(85, 300, 4.6)
    look(90, 260, 4.7)
    look(100, 300, 4.7)
    look(110, 280, 4.8, out=1)
    look(120, 250, 4.8)
    assert S.journal_line(m) is None
    look(170, 250, 4.8)
    r = S.journal_line(m)
    assert (r["shot_at_range"], r["gone_in_fights"], r["made"], r["bow_gain"], r["season"], r["archers"]) == (70, 20, 40, 0.2, 1, 10), r
    assert r["range_dry_pct"] == 20 and S.journal_line(m) is None


@test("lua: metal on the reserve first, the soft ones it doesn't need to the range, both lists in id order")
def _():
    from test_r2_h4 import ammo_env
    lua, n, env, eq, sq7, sq8 = ammo_env()
    lua.execute("""local env = ...
        env.dfhack.matinfo = {decode = function(it) return (it.id == 92 or it.id == 94)
            and {inorganic = {id = 'IRON'}, material = {flags = {IS_METAL = true}}} or nil end}""", env)
    lst = lambda e: [e.assigned[i] for i in range(n(e.assigned))]
    env.set_bolts(sq8, 500)
    assert env.assign_bolts(False, 20).ok and env.sort_bolts(8, 50, False).rejected, "no reserve yet"
    assert env.split_bolts(8, 100, False).ok
    v = sq8.ammo.ammunition
    assert lst(v[0]) == sorted(lst(v[0])), lst(v[0])
    assert env.sort_bolts(8, 50, True).would_move > 0 and v[0].amount == 100
    r = env.sort_bolts(8, 50, False)
    assert r.ok and (v[0].amount, v[1].amount) == (50, 450) and lst(v[0]) == [92, 94] and lst(v[1]) == [91, 93, 98], (lst(v[0]), lst(v[1]))
    a = env.squad_ammo(sq8)
    assert (a.reserve_metal, a.train_metal, a.units, a.wanted) == (50, 0, 120, 500)
    assert env.sort_bolts(8, 50, False).moved_bolts == 0
    r = env.sort_bolts(8, 200, False)                    # more than there is metal: of the range's own only up to the half
    assert r.reserve_units == 100 and env.squad_ammo(sq8).units == 120, dict(r)
    assert env.sort_bolts(7, 50, False).rejected and env.sort_bolts(8, 500, False).rejected


if __name__ == "__main__":
    raise SystemExit(finish())
