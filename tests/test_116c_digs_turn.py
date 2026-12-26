"""(0.116c digs) A dig that found no place for "two of its tiles first" gets a turn of its own; no messenger on the road when
the year turns. Game 7 (26 Dec): 171 of 288 such steps marked nothing; Monastery's messenger was made the civilisation's
diplomat, general and a baron on 1 Granite.

    python tests/test_116c_digs_turn.py
"""
from __future__ import annotations

import copy
import sys

from harness import ROOT, finish, make_test, need_lua, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
import test_109_donow as DN  # noqa: E402
import test_113_firstyears_found as FY  # noqa: E402
import test_114_refdig_stale as ST  # noqa: E402
import planner_contact as PC  # noqa: E402
from features import f_works_finish as F  # noqa: E402
from planner_core import Memory, TICKS_PER_DAY as DAY  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402

lua_test = make_test(before=need_lua)
NOW = ST.NOW
ROW = dict(of=None, pri=2)


def ask(m, now, reply, *rows):
    """One cycle: what is asked for, and the game's answer to it."""
    ps = []
    F.finish_rule(ST.state(*rows), NS(cfg=ST.CFG, memory=m, now=now), ps, [])
    for p in ps:
        F.FEATURE["record"](p.action, dict(reply, _rule=p.rule), m, now)
    return [p.action for p in ps]


def fresh():
    m = Memory()
    m.ext.setdefault("works_finish", {})
    return m


FULL = {"ok": True, "first": 0, "already": 0, "waiting": 2, "on": 0}
PLACED = {"ok": True, "first": 2, "already": 0, "waiting": 0, "on": 2}
FIRST = {"type": "dig_stale", "at": "87,153,161", "first": True}
TURN = {**FIRST, "turn": True}


@test("a step that found every place taken is asked again a day later, with a turn; then it waits its five days")
def _():
    m = fresh()
    assert ask(m, NOW, FULL, ST.patch(**ROW)) == [FIRST]
    assert ask(m, NOW + DAY // 2, FULL, ST.patch(**ROW)) == []
    assert ask(m, NOW + DAY, {"ok": True, "first": 1, "on": 1}, ST.patch(**ROW)) == [TURN]
    for d in (2, 3, 5):
        assert ask(m, NOW + d * DAY, PLACED, ST.patch(**ROW)) == [], d
    assert ask(m, NOW + 6 * DAY, PLACED, ST.patch(**ROW)) == [FIRST], "it had its turn"


@test("one that got its place, or an older game script that does not say, waits five days as before")
def _():
    for reply in (PLACED, {"ok": True, "first": 0}, {"ok": True, "first": 0, "already": 2, "waiting": 0}, {"ok": False, "rejected": True}):
        m = fresh()
        ask(m, NOW, reply, ST.patch(**ROW))
        assert ask(m, NOW + 4 * DAY, reply, ST.patch(**ROW)) == [], reply
        assert ask(m, NOW + 5 * DAY, reply, ST.patch(**ROW)) == [FIRST], reply


@test("two such digs: one turn in three days, the other after it; a third dig is not held up by them")
def _():
    m, a, b = fresh(), ST.patch(**ROW), ST.patch(**ROW, at="1,1,1")
    assert ask(m, NOW, FULL, a) and ask(m, NOW + 1, FULL, b)
    one = {"ok": True, "first": 1, "on": 1}
    assert ask(m, NOW + DAY, one, a) == [TURN]
    assert ask(m, NOW + 2 * DAY, one, a, b) == []
    c = ST.patch(at="2,2,2", of=None, pri=4)
    assert ask(m, NOW + 2 * DAY, one, a, b, c) == [{"type": "dig_stale", "at": "2,2,2", "pri": 3}]
    assert ask(m, NOW + 4 * DAY, one, a, b) == [{**TURN, "at": "1,1,1"}]


@test("a turn that found the place taken by what keeps the fort alive stays owed")
def _():
    m = fresh()
    ask(m, NOW, FULL, ST.patch(**ROW))
    assert ask(m, NOW + DAY, FULL, ST.patch(**ROW)) == [TURN]
    assert ask(m, NOW + 5 * DAY, FULL, ST.patch(**ROW)) == [] and ask(m, NOW + 6 * DAY, FULL, ST.patch(**ROW)) == [TURN]


@lua_test("lua: the orders hold every place: the digs' mark waits; its turn takes one place, and only from the orders")
def _():
    f = DN.Fort()                                   # (8 workers: two places for the rest)
    orders, digs = f.jobs(4), f.jobs(2)
    f.ask("orders", orders)
    w = f.ask("digs", digs, whole=True)
    assert (w.first, w.waiting, DN.on(orders)) == (0, 2, 2)
    f.later(DAY)
    f.ask("digturn", digs[:1], whole=True)
    assert (DN.on(digs), DN.on(orders), f.marked()) == (1, 1, 2)
    food = f.jobs(2)
    f.ask("food", food)
    assert DN.on(food) == 2 and DN.on(digs) == 0, "meals before it"


@lua_test("lua: act's turn asks for one tile, in the class of its own, and says how many have their place")
def _():
    lua, G, E_ = ST.world()
    lua.execute("for x = 10, 13 do mark(x, 5, 3) job(x, 5, 3) end E.GAME.first = function(jobs, turn) G.firsts, G.turn = #jobs, turn "
                "jobs[1].flags = {do_now = true} return {first = 0, already = 1, waiting = 0} end")
    E_.rows()
    ST.days(lua, G, E_, 5)
    r = ST.back(E_.act(lua.eval("{at = '10,5,3', first = true, turn = true}")))
    assert (G.firsts, G.turn, r["on"], r["first"]) == (1, True, 1, 0), r
    r = ST.back(E_.act(lua.eval("{at = '10,5,3', first = true}")))
    assert (G.firsts, G.turn, r["on"]) == (2, False, 1), r


@test("no messenger is sent in the year's last four weeks, the day after it turned he is")
def _():
    s = copy.deepcopy(FY.report(FY.FIRST))
    s["dwarves"].update(total=18, adults=18)
    for day, held in ((306, False), (309, True), (333, True), (335, True), (0, False), (1, False)):
        s["date"]["tick"] = day * DAY + 5
        why = PC.contact_hold(s, Memory())
        assert bool(why) == held and (not held or "the year turns" in why), (day, why)


if __name__ == "__main__":
    sys.exit(finish())
