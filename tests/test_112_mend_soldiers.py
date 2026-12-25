"""(0.112) The soldiers, their arms, the unhappy and the wounded: what the review of the merged branches found.

    python tests/test_112_mend_soldiers.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import dress_book as B  # noqa: E402
import planner_bolts as BO  # noqa: E402
import planner_dress as D  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
import planner_people_effect as PE  # noqa: E402
import planner_squad_names as SN  # noqa: E402
import planner_squads_train as T  # noqa: E402
import planner_stress_years as SY  # noqa: E402
import test_1094_bars as BARS  # noqa: E402
import test_110_health_people as HP  # noqa: E402
import test_112_dress_metal as DM  # noqa: E402
import test_112_open_fort as OF  # noqa: E402
import test_112_people_effect as PT  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, abs_tick  # noqa: E402

NS = DM.NS


@test("copper bars in store don't keep the miners from the iron vein; where the rock has no iron they count")
def _():
    s = DM.fort(iron=0)
    s["military"]["gear"]["bars"]["COPPER"] = 60
    got = D.ore_wanted(s, Memory(), CFG, s["industry"]["ores"])
    assert got and got[0] == "IRON", got
    assert D.ore_wanted(s, Memory(), CFG, {"COPPER": {"tiles": 9}}) is None


@test("steel in store dresses the bare too: no iron held back from pig iron for them")
def _():
    s = DM.fort(iron=15)
    assert D.iron_held(s, CFG) == D.bars_due(s, CFG) > 0
    s["military"]["gear"]["bars"]["STEEL"] = 60
    assert D.iron_held(s, CFG) == 0


@test("lighter days: one the game keeps off them is nobody's reason to end another's in half the time")
def _():
    def turn(out):
        m = PT.mem()
        PT.run(m, range(0, 120, 7), lambda d: 98000)
        s = PT.at(119, [PT.man(1, 98000), PT.man(2, 90000)], [{"id": 1, "name": "Alath", "days": 100, "stress_now": 98000}])
        s["dwarves"]["total"], s["minds"]["out"] = 20, out
        p = []
        SY.turn(s, m, CFG, abs_tick(s), p)
        return p
    assert PE.places({"dwarves": {"total": 20}}, CFG, 1) == 1
    p = turn([])
    # (no long-term stress in the row: said by what the rule went by)
    assert len(p) == 1 and "Man 2" in p[0].reason and "stands at 98000" in p[0].reason, p
    assert turn([2]) == []


@test("a crossbow squad out on orders since the update: its old melee looks are not compared with its shooting")
def _():
    m, q = Memory(), {"id": 200, "members": 10, "ai_uniform": "Crossbows, metal armor", "orders": 1, "power": {"skill": 6.0, "bow": 4.5}}
    s = DM.fort(days=100)
    s["military"].update(squads=[q], ranges=[{"id": 5, "squads": [200]}])
    s["army"] = {"squads": [{"id": 200, "here": 10}]}
    day = abs_tick(s) // 1200
    T.gear_mem(m)["skill"] = {"200": [[day - 90, 6.0, 10]]}
    T.note_skill(s, m, CFG)
    notes = []
    T.flat_squads(s, NS(cfg=CFG, memory=m), [], notes)
    assert notes == [] and T.skill_line(s, m, CFG)["squads"][0]["gain"] is None, notes
    T.gear_mem(m)["skill"] = {"200": [[day - 90, 4.5, 10, "bow"]]}
    T.flat_squads(s, NS(cfg=CFG, memory=m), [], notes)
    assert len(notes) == 1


@test("armour switched off never comes: no bolts wait for it")
def _():
    s = DM.fort()
    assert BO.bars_first(s, CFG) and not BO.bars_first(s, {**CFG, "gear_on": False}) and not BO.bars_first(s, {**CFG, "gear_metal_on": False})


@test("two axes from the bars nobody claims, not one because only one soldier is bare; the bare still get more where they need more")
def _():
    s = BARS.fort([BARS.claim(1, "metal_shield", 4)], iron=6, weapon_gaps=1)
    on = dict(gear_metal_on=True)
    one = BARS.asked(s, n=3, **on)[0]
    assert one == [(BARS.AXE, 2, BARS.IRON)], one
    s = BARS.fort([BARS.claim(1, "metal_shield", 4)], iron=6, weapon_gaps=3)
    assert BARS.asked(s, n=3, **on)[0] == [(BARS.AXE, 3, BARS.IRON)]
    assert BARS.asked(BARS.fort(BARS.OPEN), **on)[0] == [(BARS.AXE, 8, BARS.IRON)]


@test("a bare soldier dead or sent home was not dressed: his wait goes, and the book keeps the places over a save")
def _():
    book, all_ = {}, dict.fromkeys(B.KINDS, 4)
    B.note(book, 5, all_, 100)
    B.note(book, 6, all_, 110)
    book = B.trim(book)
    out = B.note(book, 5, all_, 150)
    assert (out["waiting"], out["oldest"], out["dressed"]) == (1, 50, 0), out
    out = B.note(book, 4, dict.fromkeys(B.KINDS, 4), 160)
    assert (out["waiting"], out["dressed"]) == (0, 0), out
    B.note(book, 6, all_, 170)
    out = B.note(book, 5, dict.fromkeys(B.KINDS, 5), 180)              # one left, one dressed
    assert (out["waiting"], out["dressed"], out["days"]) == (0, 1, 10), out


@test("a squad named with a blank takes no name from the others")
def _():
    assert SN.name_for({}, 7, 1, False, [" ", "", None]) == SN.name_for({}, 7, 1, False, []) is not None


def _drink(env, t, job, unit):
    ref = env.setmetatable(t({"unit_id": unit, "k": 7}), t({"__index": t({"getType": lambda r: r.k})}))
    job.general_refs = env.table.pack(ref)


@test("lua wounded: the drink that stood for one who died is told whatever ref names him; a prisoner's drink goes before no other work")
def _():
    env, w, t = HP.world("ai-wounded")
    env.df.job_type[4] = "GiveWater"
    env.df.general_ref_type.UNIT_WORKER = 2
    a, b = w.unit(1, 60, t({"care": True})), w.unit(2, 60, t({}))
    a.counters2, b.counters2 = t({"thirst_timer": 60000}), t({"thirst_timer": 60000})
    _drink(env, t, w.job(10, 4, None), 1)
    _drink(env, t, w.job(11, 4, None), 2)
    assert env.report().first == 2                                  # (not known whose people: as before)
    env.dfhack.units.isCitizen = lambda u, _i=None: u.id == 1
    env.dfhack.units.isResident = lambda u: False
    assert env.report().first == 1
    env.dfhack.units.isResident = lambda u: u.id == 2
    assert env.report().first == 2
    a.dead = True
    w.now += 100
    assert [x.job for x in env.report().lost.values()] == ["GiveWater"]


@test("lua guests: a tavern given up counts no rooms and breaks no report; the rooms lent to it still come back")
def _():
    env, w, t, _l = OF.world()
    w.zone(1, 100, 2, 7)
    w.zone(10, 110, 1)
    loc = w.loc(7, 1, t([1]), True)
    w.fort = t({"id": 3, "buildings": w.vec(t([loc]))})
    assert env.rent_rooms(t({"n": 1})).ok and env.report().residents.rooms == 1
    loc.flags.DOES_NOT_EXIST = True
    assert env.report().residents.rooms == 0
    assert list(env.rent_rooms(t({"n": 1, "back": True})).rooms.values()) == [10]
    loc.getContents = lambda _s: None
    assert env.report().residents.rooms == 0


if __name__ == "__main__":
    finish()
