"""(0.118, second round, building) What goes wrong between the lanes: a royal suite long waited for went before the tombs and the
hospital at the diggers and took the last urgent place; the ground of a level given up as out of reach was given back after a
season though its spot is barred for years; that bar was forgotten after ten levels given up.

    python tests/test_118b_building_order.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test  # noqa: E402

import test_118_floors_ground as G  # noqa: E402
import test_118_halls_court as C  # noqa: E402
import test_118_minds_sums as M  # noqa: E402
import test_118_oldforts_kept as K  # noqa: E402

T = G.T
test = make_test(before=T._reset)


def suite(**kw):
    r = T.start(kind="suites", suites=2, floor=dict(G.FLOOR), **kw)
    assert r.ok, (r.error, r.not_on_floor)
    p = T.project(r.project_id)
    return p, {str(c.text)[:2] for c in T.lua_list(p.cells.dig)}


def year_is(y):
    T.LUA.execute("df = df or {}; df.global = df.global or {}; df.global.cur_year = ...", y)


@test("a royal suite long waited for has its place past the others, but is dug as any level; a plain urgent one is dug first")
def _():
    p, keys = suite(urgent=True)
    assert p.urgent is True and any(k.endswith("2") for k in keys), keys
    T._reset()
    usual = suite(royal=True)[1]
    T._reset()
    T.start(kind="bedrooms", rooms=4, room_size=3, floor=dict(G.FLOOR))
    T.B.MAX_OPEN_PROJECTS = 1
    assert not T.B.start_project(T.tbl({"kind": "suites", "suites": 2, "royal": True, "floor": G.FLOOR}),
                                 T.LUA.table_from({"year": 148, "tick": 100}), False).ok, "no place without `urgent`"
    p, keys = suite(royal=True, urgent=True)
    assert p.urgent is None and keys == usual, (p.urgent, keys, usual)


@test("the last of the two urgent places is left to the wounded, the dead and the water")
def _():
    m = C.mem()
    C.ask(C.fort(0), m)
    assert "court_suite_dig" in C.ask(C.fort(57, open_=4), m)
    assert "court_suite_dig" not in C.ask(C.fort(57, open_=5), m)
    assert "court_suite_dig" in C.ask(C.fort(58, open_=4), m)


@test("the ground of a level nobody reached stays off its floor as long as the spot is barred, any other's comes back after a season")
def _():
    T.B.unreached_stairs_dropped = T.LUA.eval("function(l) return l end")      # (the stair is walked: only the ground is judged)
    for unreached, year, free in ((True, 148, False), (False, 148, True), (True, 153, True)):
        T._reset()
        year_is(148)
        r1 = G.beds(8)
        assert T.B.cancel_project(r1.project_id, unreached).ok
        p = T.project(r1.project_id)
        assert bool(p.unreached) is unreached
        T.E.tick = 85 * G.DAY
        year_is(year)
        try:
            G.beds(4)
        finally:
            year_is(148)
        dead = sum(1 for s in G.slots() if s.get("dead"))
        assert (dead < 8) is free, (unreached, year, dead)


@test("a level given up is on the list as long as before 0.118: its bar, or a landmark's to be taken up again, is not forgotten sooner")
def _():
    got, _old, _r = K.levels([{"phase": "cancelled", "unreached": True}] + [{"phase": "cancelled"}] * 19 + [{}] * 20)
    assert 1 in got and len(got) == 40, sorted(got)


@test("the last brewer or planter asked into the digging crew: refused before anything is done: his lighter days stay, no miner is sent home")
def _():
    for planter in (True, False):                       # (is the crew's miner, who would go home for him, the other planter?)
        lua, G, act, ids = M.world()
        lua.execute("""E.VITAL = {'PLANT'}
        local on = E.GAME.details()[2].assigned_units
        for i = #on - 1, 0, -1 do if on[i] ~= 5 and (on[i] ~= 1 or not ...) then on:erase(i) end end
        local has = {}
        for i = 0, #on - 1 do has[on[i]] = true end
        if not has[5] then on:insert('#', 5) end
        for _, u in ipairs(G.list()) do G.recompute(u) end""", planter)
        holders = [i for i in range(1, 7) if "PLANT" in G.labs(i)]
        assert holders == ([1, 5] if planter else [5]), holders
        act(1)
        assert ids() == [1]
        G.sad(5, 40000, 1)
        lua.execute("G.quiet[5] = true; G.u[5].flags4.only_do_assigned_jobs = true")
        r = lua.eval("E.act({mend = 5})")
        if planter:
            assert r.ok and ids() == [5], (dict(r), ids())
        else:
            assert r.rejected and "last" in r.error and G.quiet[5] is True and ids() == [1], (dict(r), G.quiet[5], ids())


if __name__ == "__main__":
    sys.exit(finish())
