"""(0.114) Marked digging nobody touches: lua/ai-dig-stale.lua, brain/dig_stale.py. The fourth game (25 Dec): the refuge's
147 tiles untouched for 28 days behind two quarries and a storage level at the same level.

    python tests/test_114_refdig_stale.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402
from defence_world import World, back  # noqa: E402

import planner  # noqa: E402,F401
import dig_stale as D  # noqa: E402
from effects import refdig_114 as E  # noqa: E402
from features import f_works_finish as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY as DAY  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
lua_test = make_test(before=lambda: LuaRuntime is not None)
CFG = dict(PLANNER_CONFIG, **F.CONFIG)
NOW = 10 ** 8


def patch(**kw):
    return dict({"at": "87,153,161", "x": 86, "y": 153, "z": 161, "tiles": 147, "days": 5, "pri": 4, "near": 1, "jobs": 1, "held": 0,
                 "cause": "waits", "of": "defence:refuge"}, **kw)


def state(*rows, **kw):
    return dict({"civ_alert": False, "labor": {"miners": 14, "picks": 25}, "dwarves": {"total": 90}, "stocks": {"drink": 900, "prepared_meals": 900},
                 "dig_crew": {"waiting": 43, "reach": 40}, "works_finish": {"mode": True, "tiles": 0, "first": [], "wanted": True, "stale": list(rows)}}, **kw)


def ask(s, m=None, now=NOW, **cfg):
    m = m or Memory()
    m.ext.setdefault("works_finish", {})
    ps, notes = [], []
    F.finish_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=now), ps, notes)
    for p in ps:                                    # (the game's answer begins the patch's wait)
        F.FEATURE["record"](p.action, {"ok": True, "_rule": p.rule}, m, now)
    return [p.action for p in ps], notes


@test("brain: the refuge untouched for 5 days is dug a level sooner, once in 5 days; at level 2 two of its tiles before all other work")
def _():
    m = Memory()
    assert ask(state(patch(days=4)), m) == ([], [])
    assert ask(state(patch()), m)[0] == [{"type": "dig_stale", "at": "87,153,161", "pri": 3}]
    assert ask(state(patch(pri=3, days=7)), m, NOW + 2 * DAY)[0] == []
    assert ask(state(patch(pri=3, days=10)), m, NOW + 5 * DAY)[0][0]["pri"] == 2
    assert ask(state(patch(pri=2, days=15)), m, NOW + 10 * DAY)[0] == [{"type": "dig_stale", "at": "87,153,161", "first": True}]


@test("brain: each cause is said by name; what no level helps is not asked for; hands, picks, food or the alarm come first")
def _():
    for cause, word in (("marker", "marker mode"), ("unreached", "no dwarf can get"), ("burrow", "burrow"), ("stone", "damp"), ("taken", "holds its job")):
        acts, notes = ask(state(patch(cause=cause, days=8, of=None)))
        assert bool(acts) == (cause == "taken") and (acts or word in notes[0]), (cause, acts, notes)
    for kw, word in (({"civ_alert": True}, "alarm"), ({"labor": {"miners": 4, "picks": 0}}, "pick"), ({"stocks": {"drink": 1, "prepared_meals": 900}}, "short")):
        acts, notes = ask(state(patch(days=8), **kw))
        assert acts == [] and word in notes[0], (acts, notes)


@test("brain: a refuge nobody can get to is planned elsewhere after 14 days; another's digging, water, a channel and make-work are left alone")
def _():
    assert ask(state(patch(cause="unreached", days=13)))[0] == []
    assert ask(state(patch(cause="unreached", days=14)))[0] == [{"type": "defence_work", "kind": "refuge", "move": True}]
    assert ask(state(patch(cause="stone", days=14, of="defence:room:1,2,3")))[0] == [{"type": "defence_work", "kind": "room", "spot": "1,2,3", "move": True}]
    for kw in ({"of": "project:95"}, {"of": "work:cistern"}, {"wet": True}, {"channel": True}, {"pri": 6}, {"cause": "unreached", "of": None}):
        assert ask(state(patch(days=20, **kw)))[0] == [], kw


@test("brain: the game is told once that this watch is on; off takes it back; a script that does not know it hears nothing")
def _():
    s = state()
    s["works_finish"]["wanted"] = False
    assert ask(s)[0] == [{"type": "works_mode", "on": True, "first": [], "wanted": True}]
    assert ask(state(patch(days=9)), works_finish_stale_on=False)[0] == [{"type": "works_mode", "on": True, "first": [], "wanted": False}]
    s = state()
    del s["works_finish"]["wanted"]
    assert ask(s)[0] == []


@test("brain: no vein and no tunnel for the idle while wanted digging in reach waits; with none they come as before")
def _():
    import planner_prospect as P
    s = state(patch(days=3, pri=3), settings={"traits": {"mining": 100}}, date={"year": 257, "tick": 235331}, industry={}, others_on_map={})
    s["labor"]["dig"] = 32
    old = P.young_fort, P.mining_plan, P.prospect_target
    P.young_fort, P.mining_plan, P.prospect_target = (lambda *a: False), (lambda *a: {"veins": True, "ore_stock_max": 0}), (lambda *a: ("GEM", "14 gems"))
    try:
        def got(s, **cfg):
            ps, notes = [], []
            for f in (P._prospect_rule, P._explore_rule):
                one = []
                f(s, Memory(), dict(CFG, **cfg), one, notes)
                ps += [p.rule for p in one]
            return ps, notes
        ps, notes = got(s)
        assert ps == [] and len(notes) == 1 and "the refuge" in notes[0], (ps, notes)
        assert got(s, works_finish_stale_on=False)[0] == ["prospect", "explore"]
        for kw in ({"days": 2}, {"days": 29}, {"pri": 6}, {"cause": "unreached"}):
            s["works_finish"]["stale"] = [patch(**{"days": 3, **kw})]
            assert got(s)[0] == ["prospect", "explore"], kw
    finally:
        P.young_fort, P.mining_plan, P.prospect_target = old


@test("effect: touched when its patch stands on the list no more; the measure leaves make-work out")
def _():
    a = {"at": "87,153,161"}
    assert E.touched({}, state(patch()), a, {}) is False and E.touched({}, state(), a, {}) is True and E.touched({}, {}, a, {}) is None
    assert E.longest(state(patch(days=9), patch(days=40, pri=6))) == 9 and E.longest(state()) == 0


FAKE = r"""
local src, W = ...
G = {tick = 1200000, marks = {}, jobs = {}, walls = {}, renewed = {}, firsts = 0, lvl = {}, kept = nil, home = 7, wanted = true}
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n)
    if n == 'ai-util' then return {} end
    if n == 'ai-feat-works_finish' then return {record = function() return {wanted = G.wanted} end} end
    if W and n == 'ai-defence-works' then return W.WK end
    if W and n == 'ai-defence-plans' then return W.PL end
    error(n)
end
assert(load(src, 'stale', 't', env))()
E = env
local g = E.GAME
function k(x, y, z) return x .. ',' .. y .. ',' .. z end
function mark(x, y, z, o) o = o or {}; G.marks[k(x, y, z)] = {x, y, z, o.kind or 'Default', o.marker == true, o.pri or 4} end
function dig(x, y, z) G.marks[k(x, y, z)] = nil; G.jobs[k(x, y, z)] = nil; G.walls[k(x, y, z)] = false end
function job(x, y, z, held) G.jobs[k(x, y, z)] = {job = {pos = {x = x, y = y, z = z}, id = x}, kind = 'Dig', held = held == true}
    G.jobs[k(x, y, z)].kind = 'Default' end
g.tick = function() return G.tick end
g.load = function() return G.kept or {} end
g.save = function(r) G.kept = r return true end
g.marks = function(fn) for key, m in pairs(G.marks) do if fn(m[1], m[2], m[3], m[4], m[5], G.lvl[key] or m[6]) then return end end end
g.jobs = function() return G.jobs end
g.level = function(x, y, z) return G.lvl[k(x, y, z)] or 4 end
g.set_level = function(x, y, z, n) G.lvl[k(x, y, z)] = n end
g.wall = function(x, y, z) return G.walls[k(x, y, z)] ~= false end
g.home = function() return G.home end
g.reach = function(t) return G.near == nil or G.near[k(t.x, t.y, t.z)] == true end
g.bad_rock = function() return G.bad == true end
g.fenced = function() return G.fence == true end
g.owners = function() return G.owners or {} end
g.work_at = function() return nil end
g.works_known = function() return G.unread ~= true end
g.renew = function(at, n) local c = 0 for _ in pairs(at) do c = c + 1 end table.insert(G.renewed, {c, n}) return c end
g.let_go = function() return true end
g.first = function(jobs) G.firsts = #jobs return {first = #jobs} end
g.unmark = function(cells) G.unmarked = #cells end
"""


def world(W=None):
    lua = W.lua if W else LuaRuntime(unpack_returned_tuples=True)
    lua.execute(FAKE, (ROOT / "lua" / "ai-dig-stale.lua").read_text(encoding="utf-8"), W.W if W else None)
    g = lua.globals()
    return lua, g.G, g.E


def days(lua, G, E_, n):
    for _ in range(n):
        G.tick += DAY
        E_.rows()
    return back(E_.rows()) or []


HALL = "for x = 10, 13 do mark(x, 5, 3) end job(10, 5, 3) G.near = {['10,5,3'] = true}"


@lua_test("lua: a hall marked and not begun is on the list after three days; a tile dug begins its clock anew, a mark lost does not")
def _():
    lua, G, E_ = world()
    lua.execute(HALL)
    E_.rows()
    assert days(lua, G, E_, 2) == []
    r = days(lua, G, E_, 1)
    assert len(r) == 1 and (r[0]["tiles"], r[0]["days"], r[0]["cause"], r[0]["pri"], r[0]["near"], r[0]["jobs"], r[0]["x"]) == (4, 3, "waits", 4, 1, 1, 10), r
    lua.execute("G.marks['13,5,3'] = nil")
    assert days(lua, G, E_, 1)[0]["days"] == 4
    lua.execute("dig(10, 5, 3)")
    assert days(lua, G, E_, 1) == [] and days(lua, G, E_, 3)[0]["tiles"] == 2


@lua_test("lua: two patches have a clock each, tiles marked beside an old one change nothing; the clocks outlive a load")
def _():
    lua, G, E_ = world()
    lua.execute(HALL + " mark(30, 5, 3)")
    E_.rows()
    days(lua, G, E_, 2)
    lua.execute("dig(30, 5, 3) mark(31, 5, 3) mark(14, 5, 3)")
    r = days(lua, G, E_, 2)
    assert [(x["at"], x["days"], x["tiles"]) for x in r] == [("10,5,3", 4, 5)], r
    kept = G.kept
    lua2, G2, E2 = world()
    lua2.execute(HALL)
    G2.kept = lua2.table_from({"patches": lua2.table_from([lua2.table_from(dict(p)) for p in kept.patches.values()])})
    G2.tick = G.tick + DAY
    assert back(E2.rows())[0]["days"] == 5


@lua_test("lua: the cause by name: marker mode, out of reach, a burrow, damp stone, a job held, no job")
def _():
    for code, cause in (("G.marks = {} G.jobs = {} mark(1, 1, 1, {marker = true})", "marker"), ("G.near = {}", "unreached"), ("G.fence = true", "burrow"),
                        ("G.bad = true", "stone"), ("G.jobs = {} job(10, 5, 3, true)", "taken"), ("G.jobs = {}", "no_job"), ("G.home = nil", None)):
        lua, G, E_ = world()
        lua.execute(HALL + " " + code)
        E_.rows()
        r = days(lua, G, E_, 3)
        assert len(r) == 1 and r[0].get("cause") == cause, (code, r)


@lua_test("lua: raised: every tile's level and its jobs anew; first: the jobs in reach; not a level's, a channel's, one by water or out of reach")
def _():
    lua, G, E_ = world()
    lua.execute(HALL)
    E_.rows()
    days(lua, G, E_, 5)
    act = lambda s: back(E_.act(lua.eval("{at = '10,5,3', " + s + "}")))
    assert act("pri = 3, dry_run = true")["ok"] and not dict(G.lvl)
    r = act("pri = 3")
    assert r["ok"] and r["renewed"] == 4 and set(dict(G.lvl).values()) == {3} and back(G.renewed) == [[4, 3]], r
    assert act("first = true")["first"] == 1 and G.firsts == 1
    assert act("pri = 9").get("rejected") and back(E_.act(lua.eval("{at = '1,1,1', pri = 3}"))).get("rejected")
    for code in ("G.owners = {['10,5,3'] = 'project:9'}", "G.owners = nil G.bad = true", "G.bad = nil G.near = {}", "G.near = nil mark(14, 5, 3, {kind = 'Channel'})"):
        lua.execute(code)
        assert act("pri = 2").get("rejected"), code
    assert set(dict(G.lvl).values()) == {3}


@lua_test("lua: make-work is marked after all else, and only while the watch is on")
def _():
    lua, G, E_ = world()
    E_.low(lua.eval("{{x = 1, y = 1, z = 1}}"))
    assert dict(G.lvl) == {"1,1,1": 6}
    G.wanted = False
    E_.low(lua.eval("{{x = 2, y = 1, z = 1}}"))
    assert dict(G.lvl) == {"1,1,1": 6}


@lua_test("lua: the refuge nobody can get to leaves its place, its ground is not chosen again; one begun stays")
def _():
    w = World()
    lua, G, E_ = world(w)
    for _ in range(6):
        w.step("refuge", n=20)
        if w.row("refuge"):
            break
    d = w.W.WK.GAME.load()
    a = d.works.refuge.site
    was = (a.x, a.y, a.dx, a.dy)
    cells = back(E_.defence_cells())
    assert len(cells) > 40 and cells[0]["id"] == "refuge"
    assert E_.move("refuge", True).dry_run and d.works.refuge
    r = back(E_.move("refuge"))
    assert r["moved"] and G.unmarked == len(cells) and w.row("refuge") is None and len(w.W.WK.GAME.load().shun) == 2, r
    lua.execute("local W = ... for _, t in pairs(W.tiles) do t.designated = nil end", w.W)
    for _ in range(6):
        w.step("refuge", n=20)
        if w.row("refuge"):
            break
    if w.row("refuge"):
        b = w.W.WK.GAME.load().works.refuge.site
        new = {(c["x"], c["y"], c["z"]) for c in back(E_.defence_cells())}
        assert (b.x, b.y, b.dx, b.dy) != was and not new & {(c["x"], c["y"], c["z"]) for c in cells}
        w.W.work()
        assert back(E_.move("refuge")).get("rejected"), "a part is dug"
    else:
        assert "given up before" in str(w.report().get("refused")), w.report()


@test("wiring: the action, the switch and the defence's level stand where they are read")
def _():
    lua = {n: (ROOT / "lua" / f"ai-{n}.lua").read_text(encoding="utf-8") for n in ("feat-works_finish", "defence-works", "feat-donow", "labor", "industry", "industry-explore")}
    assert "dig_stale = function(a)" in lua["feat-works_finish"] and "'dig_stale'}" in lua["feat-works_finish"]
    assert "c.k == 'd' and D.WANTED" in lua["defence-works"] and "digs    = {rank" in lua["feat-donow"]
    assert "function each_designated(" in lua["labor"] and all(".low(marked)" in lua[n] for n in ("industry", "industry-explore"))


if __name__ == "__main__":
    sys.exit(finish())
