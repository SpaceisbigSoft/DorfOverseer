"""(0.118y) Furniture with its parts there no longer stands unbuilt behind the orders and a cistern that rises no more.

Games of 26 and 27 Dec 2026, 25 new forts. A piece "done first" was seen standing within a day or two (median 2, 545 looked for); of
1,860 asked for 700 got a place among those done first. A fort of seven has two such places: the bucket for the winter
cistern held one in 210 of 229 season reports, the orders' jobs the other. Of 24 first cisterns none was ever at 6/7.

    python tests/test_118y_furniture_place.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
LUA = ROOT / "lua"
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402
from lua_modules_util import donow  # noqa: E402

import planner  # noqa: E402,F401
from features import f_finished as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200


class Fort:
    def __init__(self, workers=7):
        from lupa.lua53 import LuaRuntime
        self.L = LuaRuntime(unpack_returned_tuples=True)
        self.G = self.L.table_from({"t": 101_000_000, "workers": workers, "jobs": self.L.table(), "depth": 0})
        self.D = donow(self.L, self.G)
        self.n = 0

    def job(self, **kw):
        self.n += 1
        j = self.L.table_from({"id": self.n, "flags": self.L.table_from({"do_now": False, "suspend": False}), **kw})
        self.G.jobs[len(self.G.jobs) + 1] = j
        return j

    def ask(self, cls, jobs, **o):
        return self.D.want(cls, self.L.table_from(jobs), self.L.table_from(o))

    def finish(self, *jobs):
        ids = {j.id for j in jobs}
        self.G.jobs = self.L.table_from([j for j in self.G.jobs.values() if j.id not in ids])

    def later(self, ticks):
        self.G.t += ticks
        self.D.settle()


def on(js):
    return sum(1 for j in js if j.flags.do_now)


@lua_test("seven dwarves, the cistern's bucket and orders without end: twelve pieces stand within three weeks (none in 60 days before)")
def _():
    f = Fort()
    pieces = [f.job() for _ in range(12)]
    bucket, orders, left = f.job(), [f.job() for _ in range(3)], list(pieces)
    f.ask("ponds", [bucket]), f.ask("orders", orders)
    days = 0
    while left and days < 60:
        if days % 7 == 0:
            f.ask("pieces", left, whole=True)
        now = [j for j in left if j.flags.do_now]
        f.later(DAY)
        days += 1
        f.finish(*now), [left.remove(j) for j in now]                         # what goes first stands a day later
        f.finish(bucket)                                                       # its next trip is a new job
        bucket = f.job()
        f.ask("ponds", [bucket]), f.ask("orders", orders)
        assert sum(1 for j in f.G.jobs.values() if j.flags.do_now) <= 2
    assert not left and days <= 21, (len(left), days)


@lua_test("one place is the furniture's, no more: a fort of 12 has the orders on two of three; no furniture waits: all three")
def _():
    f = Fort(workers=12)
    orders, pieces = [f.job() for _ in range(5)], [f.job() for _ in range(6)]
    f.ask("orders", orders)
    assert on(orders) == 3
    f.later(700)
    f.ask("pieces", pieces, whole=True)
    assert (on(orders), on(pieces)) == (2, 1)
    f.finish(*pieces)
    f.later(700)
    assert on(orders) == 3


@lua_test("of two places a mood, one who can't walk and food go before it; what keeps the fort alive takes all; the only place is not kept")
def _():
    for cls in ("moods", "fallen", "food"):
        f = Fort()
        mine, pieces = [f.job() for _ in range(3)], [f.job() for _ in range(3)]
        f.ask(cls, mine), f.ask("pieces", pieces, whole=True)
        f.later(700)
        assert (on(mine), on(pieces)) == (2, 0), (cls, on(mine), on(pieces))
    f = Fort()
    brews, pieces = [f.job() for _ in range(9)], [f.job() for _ in range(3)]
    f.ask("pieces", pieces, whole=True), f.ask("water", brews)
    assert (on(brews), on(pieces)) == (4, 0)
    f = Fort(workers=4)
    order, piece = f.job(), f.job()
    f.ask("orders", [order]), f.ask("pieces", [piece], whole=True)
    f.later(700)
    assert order.flags.do_now and not piece.flags.do_now


@lua_test("a piece nobody takes for three days keeps no place back")
def _():
    f = Fort()
    orders, piece = [f.job() for _ in range(3)], f.job()
    f.ask("orders", orders), f.ask("pieces", [piece], whole=True)
    f.later(700)
    assert piece.flags.do_now and on(orders) == 1
    f.later(3 * DAY)
    assert not piece.flags.do_now and on(orders) == 2


WATER = """
local src, D, G = ...
local env = setmetatable({reqscript = function(n)
    if n == 'ai-feat-donow' then return D end
    error(n) end}, {__index = _G})
assert(load(src, 'water', 't', env))()
env.GAME.tick = function() return G.t end
env.GAME.alarm = function() return G.alarm == true end
env.GAME.ponds = function() return {{id = 77, x1 = 83, y1 = 179, x2 = 83, y2 = 179, z = 167, depth = G.depth, unread = G.unread}} end
env.GAME.pond_of = function() return 77 end
env.GAME.jobs = function() return G.ice and {} or G.jobs end
env.GAME.load = function() if G.no_book then error('no book') end return G.pond_book or {} end
env.GAME.save = function(d) G.pond_book = d end
return env
"""


def cistern():
    f = Fort()
    env = lambda: f.L.execute(WATER, (LUA / "ai-feat-water.lua").read_text(encoding="utf-8"), f.D, f.G)  # noqa: E731
    f.E = env()
    f.env = env
    f.job(pos=f.L.table_from({"x": 83, "y": 179, "z": 167}))

    def days(n):
        """Of n days, on how many the bucket went first."""
        got = 0
        for _ in range(n):
            first = 0
            for _i in range(12):
                f.G.t += 100
                first = max(first, f.E.ponds_first())
                f.D.settle()
            got += any(j.flags.do_now for j in f.G.jobs.values())
        return got
    f.days = days
    return f


@lua_test("a cistern that rises goes first; one that has not risen in 28 days of work no more, a reload or not; tried again after 84")
def _():
    f = cistern()
    for depth in (0, 1, 2):
        f.G.depth = depth
        assert f.days(20) == 20, depth
    assert 7 <= f.days(40) <= 10                          # 28 days since the rise to 2/7 (and its last mark's day)
    f.E = f.env()                                         # the script loaded again
    assert f.days(45) == 0
    assert f.days(30) >= 5
    f.G.depth = 4
    assert f.days(20) >= 19


@lua_test("an alarm and ice are no time without a rise")
def _():
    f = cistern()
    assert f.days(10) == 10
    f.G.alarm = True
    f.days(40)
    f.G.alarm, f.G.ice = False, True
    f.days(40)
    f.G.ice = False
    assert f.days(15) == 15


@lua_test("a depth or a book that can't be read never takes the bucket's mark away, and counts as no time without a rise")
def _():
    for what in ("unread", "depth", "no_book"):
        f = cistern()
        if what == "depth":
            f.G.depth = None
        else:
            f.G[what] = True
        assert f.days(40) == 40, what
        f.G.depth, f.G.unread, f.G.no_book = 0, None, None
        assert f.days(20) == 20, what
        assert f.days(20) < 20, "read again, it counts as before"
    f = cistern()
    f.G.pond_book = f.L.eval("{['77'] = {best = 2, tried = 5, rest = 'x'}}")
    assert f.days(10) == 10


@test("a level's piece is asked for from its fifth day, not its tenth")
def _():
    def asked(days):
        s = {"built_watch": {"n": 1, "done": 0, "list": [{"id": 5, "kind": "Bed", "days": days, "e": 41, "x": 1, "y": 2, "z": 170,
                                                             "reach": True, "own": True}]},
             "finished": {"mode": True, "closed": 0, "levels": [], "pieces": {"5": {"level": 3, "kind": "bedrooms"}}}, "_errors": {}}
        m, ps = Memory(), []
        m.ext.setdefault("finished", {})
        F.finished_rule(s, NS(cfg=dict(PLANNER_CONFIG), memory=m, now=101_000_000), ps, [])
        return [p.action["ids"] for p in ps if p.action["type"] == "pieces_first"]
    assert asked(4) == [] and asked(5) == [[5]]


@test("furniture that never had its turn is not placed again, new and at the end of the line; after three turns, past 84 days or a gate's door it is")
def _():
    import planner_built as PB

    def again(days=30, tries=0, level=True, **row):
        s = {"date": {"year": 250, "tick": 122304}, "_errors": {}, "finished": {"mode": True, "pieces": {"30": {"level": 3}} if level else {}},
             "built_watch": {"n": 1, "done": 0, "tick": 1, "list": [
                 {"id": 30, "kind": "Box", "days": days, "e": 40, "x": 61, "y": 196, "z": 169, "reach": True, "own": True, **row}]}}
        m, ps = Memory(), []
        m.ext["finished"] = {"tries": {"30": tries}} if tries else {}
        PB.follow_rule(s, NS(cfg=dict(PLANNER_CONFIG), memory=m, now=101_000_000), ps, [])
        return [p.action["ids"] for p in ps if p.action["type"] == "built_replan"]
    assert again() == [] and again(tries=2) == []
    assert again(tries=3) == again(days=84) == again(level=False) == again(suspended=True) == [[30]]


if __name__ == "__main__":
    sys.exit(finish())
