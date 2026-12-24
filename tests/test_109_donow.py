"""(0.109 donow) DF's "do now" flag has one owner, lua/ai-feat-donow.lua: a ceiling, an order, an end.

Every rule at once in a fort of 11 (8 who can work, 3 soldiers), the settings beside it, and that
no other file of the bridge writes the flag.

    python tests/test_109_donow.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402
from features import f_orders as FO  # noqa: E402
from lua_modules_util import donow, module_src  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200
KINDS = {"dead": 2, "orders": 2, "moods": 6, "weapons": 3, "gates": 1, "cells": 6, "water": 10}     # asked in this order


class Fort:
    def __init__(self, workers=8):
        from lupa.lua53 import LuaRuntime
        self.L = LuaRuntime(unpack_returned_tuples=True)
        self.G = self.L.table_from({"t": 1000, "workers": workers, "jobs": self.L.table()})
        self.D = donow(self.L, self.G)
        self.n = 0

    def job(self, **kw):
        self.n += 1
        j = self.L.table_from({"id": self.n, "flags": self.L.table_from({"do_now": False, "suspend": False}), **kw})
        self.G.jobs[len(self.G.jobs) + 1] = j
        return j

    def jobs(self, n):
        return [self.job() for _ in range(n)]

    def ask(self, cls, jobs, **o):
        return self.D.want(cls, self.L.table_from(jobs), self.L.table_from(o))

    def finish(self, *jobs):
        ids = {j.id for j in jobs}
        self.G.jobs = self.L.table_from([j for j in self.G.jobs.values() if j.id not in ids])

    def later(self, ticks):
        self.G.t += ticks
        self.D.settle()

    def everybody(self):
        rows = {c: self.jobs(n) for c, n in KINDS.items()}
        for c, js in rows.items():
            self.ask(c, js, whole=c == "cells")
            assert self.marked() <= 4, (c, self.marked())
        return rows

    def marked(self):
        return sum(1 for j in self.G.jobs.values() if j.flags.do_now)


def on(js):
    return sum(1 for j in js if j.flags.do_now)


@lua_test("seven rules at once in a fort of 11: four jobs first, never 30; water, then cells, the gate, weapons; the next moves up as each is done")
def _():
    f = Fort()
    rows = f.everybody()
    assert f.marked() == 4 and on(rows["water"]) == 4, {c: on(j) for c, j in rows.items()}
    f.finish(*rows["water"])
    f.later(300)
    assert on(rows["cells"]) == 4 and f.marked() == 4
    assert [bool(j.flags.do_now) for j in rows["cells"]] == [True] * 4 + [False] * 2       # the nearest to ready
    f.finish(*rows["cells"][:4])
    f.later(300)
    assert (on(rows["cells"][4:]), on(rows["gates"]), on(rows["weapons"])) == (2, 1, 1)
    f.finish(*rows["cells"], *rows["gates"])
    f.later(300)
    assert on(rows["weapons"]) == 3 and f.marked() == 3, "a quarter of the hands for the rest, the vital included"
    f.finish(*rows["weapons"])
    f.later(600)
    assert on(rows["moods"]) == 2 == f.marked() and on(rows["orders"]) == 0


@lua_test("a gate's pull takes the place of an order's job at once, which comes back later; no flicker beside equals")
def _():
    f = Fort(workers=2)
    o, more = f.job(), f.job()
    assert f.ask("orders", [o]).first == 1
    r = f.ask("orders", [more])
    assert (r.first, r.waiting) == (0, 1)
    f.later(300)
    assert o.flags.do_now and not more.flags.do_now                  # the one marked keeps its place
    g = f.job()
    assert f.ask("gates", [g]).first == 1 and g.flags.do_now and f.marked() == 1
    f.finish(g)
    f.later(300)
    assert not o.flags.do_now                                       # taken off 300 ticks ago: 600 at least
    f.later(300)
    assert f.marked() == 1


@lua_test("the end: the reason passed, no more among the cells wanted, the lease over, suspended, halted")
def _():
    f = Fort(workers=40)
    m, c, w, o, g = f.jobs(2), f.jobs(3), f.jobs(2), f.jobs(1), f.jobs(1)
    f.ask("moods", m), f.ask("cells", c, whole=True), f.ask("weapons", w), f.ask("orders", o), f.ask("gates", g)
    assert f.marked() == 9
    f.G.moody = False
    f.later(300)
    assert on(m) == 0 and f.marked() == 7
    f.ask("cells", c[:1], whole=True)
    assert [bool(j.flags.do_now) for j in c] == [True, False, False]
    f.ask("cells", [], whole=True)                                    # nobody cursed any more
    assert on(c) == 0
    w[0].flags.suspend = True
    f.later(300)
    assert not w[0].flags.do_now and w[1].flags.do_now
    f.later(3 * DAY)
    assert on(w) == 0 and on(o) == 1
    f.G.halted = True
    f.later(300)
    assert f.marked() == 0 and not list(f.D.held().keys())


@lua_test("one that nobody takes for three days goes behind the rest: six cells out of reach don't keep the weapons back for good")
def _():
    f = Fort()
    c, w = f.jobs(6), f.jobs(2)
    f.ask("cells", c, whole=True), f.ask("weapons", w)
    assert (on(c), on(w)) == (4, 0)
    for _i in range(4):
        f.G.t += DAY
        f.ask("cells", c, whole=True)                                 # asked at every look
        f.ask("weapons", w)
    assert on(w) == 2 and f.marked() == 4, (on(c), on(w))
    c[0].worker = True
    f.later(300)
    assert c[0].flags.do_now


@lua_test("the player's flag is his: never counted, never taken off, not put back where he took it off; a record not saved marks nothing")
def _():
    f = Fort()
    his, ours = f.job(), f.job()
    his.flags.do_now = True
    r = f.ask("weapons", [his, ours])
    assert (r.first, r.already) == (1, 1)
    ours.flags.do_now = False
    f.later(300)
    assert not ours.flags.do_now and f.ask("weapons", [ours]).first == 0 and not ours.flags.do_now
    f.later(5 * DAY)
    assert his.flags.do_now
    x = f.job()
    f.G.unsaved = True
    assert f.ask("water", [x]).first == 0 and not x.flags.do_now
    f.G.unsaved = False
    assert f.ask("water", [x], dry=True).first == 1 and not x.flags.do_now


@lua_test("the ceiling holds a day before it follows the count of hands, at once when half are gone")
def _():
    f = Fort()
    w = f.jobs(9)
    f.ask("water", w)
    seen = []
    for hands in (7, 9, 6, 8):                                        # one drafted, one back, two hurt...
        f.G.workers = hands
        f.later(200)
        seen.append(on(w))
    assert seen == [4] * 4, seen
    f.G.workers = 3
    f.later(200)
    assert on(w) == 2


@lua_test("off (orders_donow_on false): every flag asked for is set, as before; ours come off first; on again")
def _():
    f = Fort()
    old, new = f.jobs(6), f.jobs(12)
    f.ask("water", old)
    act = f.D.FEATURE.actions.donow_mode
    assert act(f.L.table_from({"on": True})).rejected
    assert act(f.L.table_from({"on": False, "dry_run": True})).ok and on(old) == 4
    assert act(f.L.table_from({"on": False})).ok and on(old) == 0 and f.D.report().mode is False
    assert f.ask("orders", new).first == 12 and on(new) == 12
    assert act(f.L.table_from({"on": True})).ok and f.D.report().mode is True


@lua_test("the report: the ceilings, each class's count")
def _():
    f = Fort()
    f.everybody()
    r = f.D.report()
    assert (r.on, r.waiting, r.cap, r.cap_rest, r.workers) == (4, sum(KINDS.values()) - 4, 4, 2, 8), dict(r)
    assert r.classes.water.on == 4 and r.classes.water.waiting == 6 and r.others == 0


@lua_test("a gate's lever: its pull job marked; the watcher's own pull asks for it")
def _():
    f = Fort()
    p, other = f.job(job_type=5), f.job(job_type=6)
    f.L.execute("""local D, jobs = ...
        D.df = {job_type = {PullLever = 5}, building = {find = function(id) return id == 7 and {jobs = jobs} or nil end}}""",
                f.D, f.L.table_from([p, other]))
    assert f.D.lever(7).first == 1 and p.flags.do_now and not other.flags.do_now
    assert f.D.lever(8).first == 0
    src = module_src("ai-gates-watch.lua")
    body = src[src.index("local function pull(lever_id)"):]
    assert "reqscript('ai-feat-donow').lever(lever_id)" in body[:body.index("\nend\n")]


@test("no other Lua file sets the flag")
def _():
    bad = []
    for p in sorted((ROOT / "lua").rglob("*.lua")):
        # (ai-scenario-orders: the bench asks on a marked copy whether the flag does anything; never in a fort)
        if p.name not in ("ai-feat-donow.lua", "ai-scenario-orders.lua"):
            bad += [(p.name, m) for m in re.findall(r"do_now'?\]?\s*=\s*(?:true|false)\b.*", p.read_text(encoding="utf-8"))
                    if "entry.do_now" not in m and not m.startswith("do_now = true end\n")]
    # (the report's own field; the scenario that measures the flag, on the test fort alone)
    bad = [b for b in bad if b[0] not in ("ai-bridge-report-world.lua", "ai-scenario-orders.lua")]
    assert not bad, bad


@test("brain: the bridge follows orders_donow_on, once; an older bridge is left alone")
def _():
    def ask(mode, **cfg):
        out = []
        FO.ledger_rule({"do_now": {} if mode is None else {"mode": mode}}, NS(cfg=cfg), out, [])
        return [p.action for p in out]
    assert ask(True) == ask(False, orders_donow_on=False) == ask(None) == []
    assert ask(False) == [{"type": "donow_mode", "on": True}]
    assert ask(True, orders_donow_on=False) == [{"type": "donow_mode", "on": False}]


if __name__ == "__main__":
    finish()
