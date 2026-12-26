"""(0.118) What two outside readers found in orders, hands and crews, each checked against the code and the logs first.

    python tests/test_118_hands_review.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import planner  # noqa: E402,F401
import order_check as OC  # noqa: E402
import order_effect as OE  # noqa: E402
import planner_labor as PL  # noqa: E402
import planner_order_hands as OH  # noqa: E402
import planner_order_life as LIFE  # noqa: E402
import planner_stuck as PS  # noqa: E402
import test_110_dig_crew as DC  # noqa: E402
import test_stuck as ST  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal, abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)
lua_test = make_test(before=DC.need)
PULL = {"job_type": 77, "flags": {}}


@lua_test("lever: a pull queued afresh by the sweep is the same pull to it, so the drop comes; another's pull is a new one")
def _():
    lua, env, w = ST.world()
    w.lever(10, "AI gate lever", ST.T(lua, [dict(PULL, id=900)]))
    lua.execute("""local env, w = ... NEXT = 950
        env.dfhack.run_command_silent = function() NEXT = NEXT + 1
            table.insert(w.buildings[10].jobs, {id = NEXT, job_type = 77, flags = {}}) return 'ok', 0 end""", env, w)
    state = lambda: [r for r in ST.py(env.report())["list"] if r["kind"] == "lever"][0]["state"]  # noqa: E731
    again = ST.T(lua, {"kind": "lever", "id": 10})
    assert state() == "pull:900"
    for _i in range(2):
        assert env.reset(again, False).ok
        assert state() == "pull:900", state()
    lua.execute("local w = ... w.buildings[10].jobs[1].id = 2000", w)
    assert state() == "pull:2000"


@lua_test("lever: while its bridge waits for somebody the old pull stays where it is")
def _():
    lua, env, w = ST.world()
    w.lever(10, "AI gate lever", ST.T(lua, [dict(PULL, id=900)]))
    lua.execute("""local env = ... local was = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-gates' then return {GATES = {entrances = {}}, bridge_pull_hold = function() return true, 'a dwarf on it' end} end
            return was(n)
        end""", env)
    r = env.reset(ST.T(lua, {"kind": "lever", "id": 10}), False)
    assert r.waiting and len(w.removed) == 0 and len(w.buildings[10].jobs) == 1, dict(r)


@lua_test("the sweep's list: too many, and orders and levels give way to a lever and a squad, however new these are")
def _():
    lua, env, _w = ST.world()
    rows = [{"kind": "order", "key": f"order:{i}", "since": i} for i in range(1, 9)]
    rows += [{"kind": "lever", "key": "lever:1", "since": 90}, {"kind": "squad", "key": "squad:1", "since": 91}]
    out, n = env.rank(ST.T(lua, rows), 5)
    assert n == 10 and [r["key"] for r in ST.py(out)] == ["order:1", "order:2", "order:3", "lever:1", "squad:1"], ST.py(out)


@test("the sweep: a decoration order, which DF never counts down, isn't given up as stuck")
def _():
    o = {"by_ai": True, "recipe": "encrust_goods", "validated": True}
    r = {"kind": "order", "state": "open"}
    assert "decoration" in PS._skip(r, None, o, CFG) and PS._skip(r, None, dict(o, recipe="stone_door"), CFG) is None


def cancel(action, reply=None):
    s = DC.state()
    s["orders"] = [{"id": 5, "by_ai": True, "recipe": "stone_door", "amount_left": 3, "amount_total": 6, "jobs": {}}]
    m = Memory()
    OC.note_order_loop(Proposal("stuck_order", dict({"type": "cancel_work_order", "order_id": 5}, **action), "", 6),
                       dict({"ok": True, "cancelled": True}, **(reply or {})), s, m, abs_tick(s), CFG)
    return OC._book(m)["misses"]


@test("orders: a spare copy taken off holds nothing (116 did in the logs); a stuck one does; one gone by itself does not")
def _():
    assert not cancel({})
    assert "stone_door|" in cancel({"stuck": "stone_door"})
    assert not cancel({"stuck": "stone_door"}, {"cancelled": False})


@test("orders: one that had ended before the cancel came keeps its end and its product's book")
def _():
    m, a = Memory(), {"type": "cancel_work_order", "order_id": 5, "stuck": "x"}
    m.ext[LIFE.BOOK] = {"open": {"5": {"r": "stone_door"}}}
    OE._book(m)["5"] = {"r": "stone_door"}
    p, gone = Proposal("stuck_order", a, "", 6), {"ok": True, "cancelled": False}
    LIFE.record(a, gone, m, 9)
    OE.note_placed(p, gone, m, {}, 9)
    assert "end" not in m.ext[LIFE.BOOK]["open"]["5"] and "5" in OE._book(m)
    LIFE.record(a, {"ok": True, "cancelled": True}, m, 9)
    OE.note_placed(p, {"ok": True, "cancelled": True}, m, {}, 9)
    assert m.ext[LIFE.BOOK]["open"]["5"]["end"] and "5" not in OE._book(m)


@test("orders: mechanisms made and linked at once count as made; a rock pot is held a week at most")
def _():
    e = {"r": "mechanisms", "p": 0, "c": 0}
    OE._look({}, e, {"amount_left": 3, "amount_total": 3})
    assert not e.get("up")
    OE._look({}, e, {"amount_left": 1, "amount_total": 3})
    assert e["up"] == 1
    p = Proposal("x", {"type": "work_order", "recipe": "stone_large_pot"}, "", 3)
    assert OE.vital_days(p, CFG) == 7


@test("hands: under the alarm the luxury that waited still waits")
def _():
    s = DC.state()
    s["dwarves"] = {"total": 20, "work_capable": 10}
    s["orders"] = [{"id": i, "by_ai": True, "recipe": "stone_door", "jobs": {"n": 5, "working": 0}} for i in (1, 2)]
    m, st = Memory(), {}
    OH.note(s, st, m, CFG)
    assert st["order_hands"]["luxury_waits"] is True
    s2, st2 = dict(DC.state(1), dwarves=s["dwarves"], orders=s["orders"], civ_alert=True), {}
    OH.note(s2, st2, m, CFG)
    assert OH.hands_held(Proposal("crafts", {"type": "work_order", "recipe": "stone_crafts"}, "", 3), s2, m, CFG)


@test("labour: the last detail given back to everybody rests too (Lua's empty table comes as []); its skilled aren't put on a narrowed one")
def _():
    m = Memory()
    s = DC.state()
    s["labor"] = {"narrowed": {"farming": {"keep": 3}}}
    PL._widened(s, m, {"farming": {}}, CFG)
    s = DC.state(1)
    s["labor"] = {"narrowed": []}
    assert PL._widened(s, m, {}, CFG) == {"farming"}
    off = {"skilled_off": [{"labor": "PLANT", "skilled": 3, "detail": "Planters"}, {"labor": "MASON", "skilled": 1, "detail": "x"}]}
    ps = []
    PL._labor_waiting_rule(dict(off, narrowed={"farming": {"keep": 3}}), 40, CFG, ps)
    assert [p.action["job"] for p in ps] == ["MASON"], ps


@lua_test("dig crew: a plain floor over a stair to be cut is no way to it; a tile that can't be read still counts as one")
def _():
    lua, G, _act = DC.world()
    lua.execute("""G.group['5,5,2'] = 7
        E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        E.dfhack.maps = {getTileType = function() return TT end}
        E.df.tiletype = {attrs = {{shape = 1}, {shape = 2}}}
        E.df.tiletype_shape = {'FLOOR', 'STAIR_DOWN'}""")
    ask = lambda tt: lua.eval(f"(function() TT = {tt} return E.in_reach({{x = 5, y = 5, z = 1, kind = 'CarveUpwardStaircase'}}, 7) end)()")  # noqa: E731
    assert ask(1) is False and ask(2) is True and ask("nil") is True


if __name__ == "__main__":
    finish()
