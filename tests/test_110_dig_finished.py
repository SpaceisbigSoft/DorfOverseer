"""(0.110 3.4) Finished means finished: lua/ai-feat-finished.lua, brain/features/f_finished.py, the heap of
smoothing (lua/ai-feat-smooth.lua drop). The rows are run200's report of summer 258: three tables 124 days old,
their parts there, nobody building; a statue waiting for a statue; a bridge out of reach for 1,810 days.

    python tests/test_110_dig_finished.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import planner  # noqa: E402,F401
from features import f_finished as F, f_smooth as FS  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG, finished_on=True)
ROWS = [{"days": 1810, "e": 8, "id": 814, "kind": "Bridge", "reach": False, "x": 100, "y": 160, "z": 137},
        {"days": 124, "e": 32, "id": 1348, "kind": "Table", "reach": True, "x": 92, "y": 148, "z": 161},
        {"days": 124, "e": 32, "id": 1352, "kind": "Table", "reach": True, "x": 94, "y": 151, "z": 161},
        {"days": 69, "e": 32, "id": 1363, "kind": "Table", "planned": True, "reach": True, "suspended": True,
         "wants": ["1 Table"], "why": "Managed by buildingplan", "x": 109, "y": 130, "z": 161},
        {"days": 61, "e": 39, "id": 1373, "kind": "Statue", "reach": True, "suspended": True,
         "why": "Waiting for carve/smooth/engrave", "x": 103, "y": 180, "z": 168}]


def state(mode=True, **kw):
    lv = {"1348": {"level": 99, "kind": "dining", "closed": True, "sure": True}, "1352": {"level": 99, "kind": "dining", "closed": True},
          "1363": {"level": 101, "kind": "library"}, "1373": {"kind": "old level", "closed": True}}
    return dict({"built_watch": {"n": 5, "list": [dict(r) for r in ROWS], "done": 938},
                 "finished": {"mode": mode, "pieces": lv, "closed": 9, "whole": 8,
                              "levels": [{"id": 99, "kind": "dining", "left": 2, "kinds": {"Table": 2}, "zone": True}]}}, **kw)


def ask(s, m=None, now=10 ** 8, **cfg):
    m = m or Memory()
    m.ext.setdefault("finished", {})
    ps, notes = [], []
    F.finished_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=now), ps, notes)
    return [p.action for p in ps], notes, m


@test("brain: every unfinished piece gets its level, its age, a cause and an owner; run200's three tables are hurried, the bridge is not taken off")
def _():
    s = state()
    acts, notes, m = ask(s)
    by = {r["id"]: (r["cause"], r["owner"], r["level"], r["closed"]) for r in s["_unbuilt"]}
    assert by == {814: ("reach", "the digging", None, False), 1348: ("idle", "the list of what is built first", 99, True),
                  1352: ("idle", "the list of what is built first", 99, True), 1363: ("parts", "the orders", 101, False),
                  1373: ("mark", "the smoothing marks", None, True)}, by
    assert acts == [{"type": "pieces_first", "ids": [1348, 1352]}], acts
    assert "5 building(s) unbuilt for 60 days" in notes[0] and "Bridge at x100 y160" in notes[0], notes
    F.record(acts[0], {"ok": True}, m, 10 ** 8)
    assert ask(s, m, 10 ** 8 + 3 * TICKS_PER_DAY)[0] == [] and ask(s, m, 10 ** 8 + 7 * TICKS_PER_DAY)[0]


@test("brain: a level's piece no dwarf can reach for 168 days is taken off, never a door; an unread section says nothing; the mode is told")
def _():
    s = state()
    s["built_watch"]["list"] = [dict(ROWS[1], reach=False, days=170), dict(ROWS[2], reach=False, days=170, kind="Door")]
    day = 10 ** 8
    acts, _n, m = ask(s, now=day)
    assert acts == [], "its age is not the time it has been out of reach (review 9)"
    assert ask(s, m, day + 80 * TICKS_PER_DAY)[0] == []
    assert ask(s, m, day + 84 * TICKS_PER_DAY)[0] == [{"type": "pieces_drop", "ids": [1348]}]
    F.record({"type": "pieces_drop", "ids": [1348]}, {"ok": False, "rejected": True}, m, day + 84 * TICKS_PER_DAY)
    assert ask(s, m, day + 85 * TICKS_PER_DAY)[0] == [] and ask(s, m, day + 92 * TICKS_PER_DAY)[0], "refused: not every cycle"
    old = state()                                                      # an outline alone proves nothing: never asked for
    old["built_watch"]["list"] = s["built_watch"]["list"]
    del old["finished"]["pieces"]["1348"]["sure"]
    assert not [a for a in ask(old, m, day + 100 * TICKS_PER_DAY)[0] if a["type"] == "pieces_drop"]
    ok = state()
    ok["built_watch"]["list"] = [dict(ROWS[1], reach=True, days=260)]
    ask(ok, m, day + 85 * TICKS_PER_DAY)                               # in reach once: its clock starts anew
    assert not [a for a in ask(s, m, day + 90 * TICKS_PER_DAY)[0] if a["type"] == "pieces_drop"]
    assert ask(state(mode=False))[0] == [{"type": "finished_mode", "on": True}]
    assert ask({"built_watch": state()["built_watch"]})[0] == [] and ask(state(built_watch={"error": "x"}))[0] == []
    ps = []
    F.off(state(), None, ps, [])
    assert ps[0].action == {"type": "finished_mode", "on": False}


@test("brain: the journal: a level closed with two tables unbuilt says so once, and says when it is whole")
def _():
    m, s = Memory(), state()
    got = F.journal(s, m)
    assert len(got) == 1 and "2 piece(s) unbuilt (2 Table)" in got[0]["text"], got
    assert F.journal(s, m) == []
    s["finished"]["levels"] = []
    assert [x["state"] for x in F.journal(s, m)] == ["whole"]


@test("brain: the heap: stores and corridors set aside are let go; finished_on off: as in 0.109.5")
def _():
    def tidy(on, **sec):
        ps = []
        FS.tidy_rule({"smoothing": sec, "labor": {"adults": 31}}, NS(cfg=dict(CFG, finished_on=on)), ps, [])
        return [p.action for p in ps]
    run200 = {"open": 98, "later": 2902, "ready": 2902, "good": 640, "spare": 2360, "mode": True}
    assert tidy(True, **run200) == [{"type": "smooth_tidy", "cap": 124, "drop": True}] and tidy(False, **run200) == []


@test("brain: the smoothing with every set of the two switches: the heap is dropped, forgotten, both or neither; each says so")
def _():
    def tidy(fin, halls, **sec):
        ps = []
        s = {"smoothing": dict({"mode": True}, **sec), "labor": {"adults": 31}}
        if halls:
            s["show_halls"] = {"halls": [{"zone": 1, "kind": "tavern", "value": 100, "waiting": 30, "smooth": 30}]}
        m = Memory()
        m.ext["showhalls"] = {"zone": 1} if halls else {}          # (the hall in hand; without one nothing is forgotten)
        FS.tidy_rule(s, NS(cfg=dict(CFG, finished_on=fin, showhalls_on=halls), memory=m, now=1), ps, [])
        return [{k: v for k, v in p.action.items() if k in ("drop", "forget")} for p in ps]
    over = {"open": 900, "later": 0, "ready": 0}
    assert [tidy(f, h, **over) for f in (False, True) for h in (False, True)] == \
        [[{}], [{"forget": True}], [{"drop": True}], [{"forget": True, "drop": True}]]
    heap = {"open": 100, "later": 90, "ready": 90, "spare": 90}
    assert tidy(False, False, **heap) == [] and tidy(True, False, **heap) == [{"drop": True}]
    assert not tidy(True, False, open=100, later=90, ready=90)


@test("r3: smooth_worth_on off: no room's worth is asked, so nothing is let go by it")
def _():
    ps = []
    s = {"smoothing": {"mode": True, "open": 900, "later": 90, "ready": 90, "spare": 90}, "labor": {"adults": 31}}
    FS.tidy_rule(s, NS(cfg=dict(CFG, finished_on=True, showhalls_on=False, smooth_worth_on=False), memory=Memory(), now=1), ps, [])
    assert [p.action.get("worth") for p in ps] == [False] and "drop" not in ps[0].action, ps


try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def need():
    return LuaRuntime is not None


lua_test = make_test(before=need)


@lua_test("lua: the heap: a store's tiles go for good, a dining hall's stay on record; under what is not yet built nothing goes")
def _():
    import test_1091_loops as L
    G, act, sec = L.smooth()
    G.E.load("""local e = ...
        local rq, D = e.reqscript, {GOOD = 12, ranker = function() return function(x, y) return y == 1 and 2 or 22 end end}
        e.reqscript = function(n) if n == 'ai-feat-decor' then return D end return rq(n) end""")(G.E)
    for i in range(1, 101):
        G.job(i, i, 1 if i <= 50 else 9, 4)
    act(cap=20)                                                      # the old way: 80 set aside
    assert sec()["later"] == 80 and sec()["spare"] == 50
    G.site(60, 9, 4)
    r = act(cap=20, drop=True)
    assert r.dropped == 49 and sec()["later"] == 31 and sec().get("spare") is None, (r.dropped, sec())
    for i in range(200, 260):
        G.job(i, i, 9, 4)
    r = act(cap=20, drop=True)
    assert r.over == 60 and r.dropped == 60 and sec()["later"] == 31, dict(r)


@lua_test("lua: the heap with every set of the two switches: what lies under a building stays; a store's goes with drop, forget is the halls' alone; dry: nothing changes")
def _():
    import test_1091_loops as L
    for drop in (None, True):
        for forget in (None, True):
            G, act, sec = L.smooth()
            G.E.load("""local e = ...
                local rq, D = e.reqscript, {GOOD = 12, ranker = function() return function(x, y) return y == 1 and 2 or 22 end end}
                e.reqscript = function(n) if n == 'ai-feat-decor' then return D end return rq(n) end""")(G.E)
            for i in range(1, 101):
                G.job(i, i, 1 if i <= 50 else 9, 4)
            act(cap=20)                                               # 30 of the hall's, 50 of the store's set aside
            G.site(60, 9, 4)
            kw = {k: True for k, v in (("drop", drop), ("forget", forget)) if v}
            act(cap=20, dry_run=True, **kw)
            assert sec()["later"] == 80, "a dry run changes nothing"
            r = act(cap=20, **kw)
            later = sec()["later"]
            if not drop:
                assert not r.ok and later == 80, (kw, later)          # (20 open, no room under the cap; no tile of these is a hall's)
            else:
                assert r.ok and later == 31, (kw, later)
            assert not act(cap=20, **kw).ok, "asked again there is nothing to do"


WORLD = r"""
local src = ...
G = {site = {}, on = true, b = {}, tick = 5, want = {}, dropped = {}}
local function bld(id, kind, x, y, z, o)
    local b = {id = id, kind = kind, x1 = x, x2 = x, y1 = y, y2 = y, z = z, done = false, jobs = {}, stage = 0,
               getType = function(s) return s.kind end, getBuildStage = function(s) return s.stage end}
    for k, v in pairs(o or {}) do b[k] = v end
    table.insert(G.b, b)
    G[id] = b
end
G.bld = bld
local function job(held) return {{job_type = 1, flags = {suspend = held or false}}} end
bld(1, 'Table', 12, 12, 5, {jobs = job()})
bld(2, 'Chair', 13, 12, 5, {jobs = job(true)})
bld(3, 'Table', 14, 12, 5, {done = true})
bld(4, 'Bed', 31, 31, 5, {jobs = job()})
bld(5, 'Trap', 90, 90, 5, {jobs = job()})
bld(6, 'Door', 32, 32, 5, {jobs = job()})
bld(9, 'Bed', 33, 33, 5, {jobs = job(true)})
bld(7, 'Bed', 61, 61, 5, {jobs = job()})
bld(8, 'Zone', 10, 10, 5, {x2 = 20, y2 = 20})
local area = function(x) return {x1 = x, y1 = x, x2 = x + 10, y2 = x + 10, z = 5} end
G.list = {{id = 10, kind = 'dining', phase = 'done', area = area(10)}, {id = 11, kind = 'bedrooms', phase = 'done', area = area(30)},
          {id = 12, kind = 'storage', phase = 'done', area = area(45)}, {id = 13, kind = 'bedrooms', phase = 'furnish', area = area(76)}}
local env = setmetatable({}, {__index = _G})
env.df = {building_type = {Civzone = 'Zone'}, job_type = {'ConstructBuilding'}}
local mods = {
    ['ai-util'] = {site_get = function(k, d) return G.site[k] or d end, site_put = function(k, v) G.site[k] = v return true end, abs_tick = function() return G.tick end},
    ['ai-builder'] = {projects_read_only = function() return {list = G.list, old_areas = {area(60)}} end, elevation_offset = function() return -100 end,
        own_build_test = function(p) if p.id ~= 11 then return nil end return function(b) return b.id ~= 9 end end, KEEP_KINDS = {Door = true}},
    ['ai-feat-built'] = {kind_of = function(b) return b.kind end, unfinished = function(b) return not b.done and b.kind ~= 'Zone' end,
        out_of_reach = function(b) return not (G.near and G.near[b.id]) end},
    ['ai-feat-donow'] = {is_on = function() return not G.ledger_off end, want = function(c, jobs) G.want = {c, #jobs} return {first = #jobs, waiting = 0, already = 0} end}}
env.reqscript = function(n) return mods[n] or error(n) end
assert(load(src, 'finished', 't', env))()
E = env
E.GAME.buildings = function() return G.b end
E.GAME.find = function(id) return G[id] end
E.GAME.worker = function(j) return j.worker end
E.GAME.drop = function(b) if G.refuse then return false end table.insert(G.dropped, b.id) G[b.id] = nil b.id = nil return true end
"""


@lua_test("lua: each unbuilt piece finds its level, an old one by its outline; a closed level is whole only with nothing unbuilt and a zone")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-finished.lua").read_text(encoding="utf-8"))
    assert dict(lua.eval("E.section()")) == {"mode": False}, "switched off: no building is walked (review 12)"
    lua.eval("E.mode({on = true})")
    sec = lua.eval("E.section()")
    p = {k: (v.level, v.kind, v.closed) for k, v in sec.pieces.items()}
    assert p == {"1": (10, "dining", True), "2": (10, "dining", True), "4": (11, "bedrooms", True), "6": (11, "bedrooms", True),
                 "7": (None, "old level", True)}, p
    assert [k for k, v in sec.pieces.items() if v.sure] == ["4", "6"] or {k for k, v in sec.pieces.items() if v.sure} == {"4", "6"}
    lv = {r.id: (r.left, r.zone) for r in sec.levels.values()}
    assert lv == {10: (2, True), 11: (2, False)} and sec.closed == 3 and sec.whole == 1, (lv, sec.closed, sec.whole)


@lua_test("lua: only a level's own piece, free to be built, goes first; a door is never taken off; with the mode off none is the AI's")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-finished.lua").read_text(encoding="utf-8"))
    G = lua.globals().G
    assert not lua.eval("E.pieces_first({ids = {1}})").ok
    lua.eval("E.mode({on = true})")
    r = lua.eval("E.pieces_first({ids = {1, 2, 3, 5}})")
    assert r.ok and list(r.ids.values()) == [1] and list(G.want.values()) == ["pieces", 1]
    r = lua.eval("E.pieces_drop({ids = {4, 5, 6}})")
    assert r.ok and list(G.dropped.values()) == [4] and list(r.dropped.values()) == [4], dict(r)


@lua_test("review 8 to 11: only what the level's own drawing has is taken off, looked at again, and only what truly went is said to have gone; off, nothing goes first any more")
def _():
    def world():
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(WORLD, (ROOT / "lua" / "ai-feat-finished.lua").read_text(encoding="utf-8"))
        lua.eval("E.mode({on = true})")
        return lua, lua.globals().G, lambda ids: lua.eval(f"E.pieces_drop({{ids = {{{ids}}}}})")
    lua, G, drop = world()
    assert drop("7").rejected and drop("1").rejected and drop("9").rejected and len(G.dropped) == 0    # an outline, a level with no drawing kept, not in the drawing
    assert not lua.eval("E.level_piece(G[7], true)") and lua.eval("E.level_piece(G[7])")
    lua.execute("G.near = {[4] = true}")
    assert drop("4").rejected and len(G.dropped) == 0, "a way there again"
    lua.execute("G.near = nil; G.refuse = true")
    assert not drop("4").ok, "the game said no"
    lua.execute("G.refuse = false; G.ledger_off = true")
    assert lua.eval("E.pieces_first({ids = {1}})").rejected and len(G.want) == 0, "no flag nobody would take off"
    lua.execute("G.ledger_off = false")
    assert lua.eval("E.pieces_first({ids = {1}})").ok
    lua.eval("E.mode({on = false})")
    assert list(G.want.values()) == ["pieces", 0]


if __name__ == "__main__":
    sys.exit(finish())
