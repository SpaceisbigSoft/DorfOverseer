"""(0.114, second round) Stale digging never beside water or in another's work, nor taken from one who digs; traps stay until the
new one is armed; only this siege's catch counts; the stores' day turns over before anything is written on it.

    python3 tests/test_114_round2_storesA.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, test  # noqa: E402
import test_114_refdig_stale as RD  # noqa: E402
import test_114_refstore_watch as RS  # noqa: E402
import test_114_siegeway_moves as SM  # noqa: E402
from defence_world import back  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
lua_test = make_test(before=lambda: LuaRuntime is not None)
DAY = 1200


def aged(code, n=5):
    lua, G, E = RD.world()
    lua.execute(code)
    E.rows()
    RD.days(lua, G, E, n)
    return lua, G, E, lambda at="10,5,3", s="pri = 3": back(E.act(lua.eval("{at = '%s', %s}" % (at, s))))


def touched(G):
    return dict(G.lvl), back(G.renewed) or [], G.firsts


@lua_test("dig: the 90th tile of a hall lies by water, or can't be read: no level, no job is touched, by either way")
def _():
    hall = "for x = 10, 109 do mark(x, 5, 3) end for x = 10, 99 do job(x, 5, 3) end "
    for bad in ("return x == 99", "if x == 99 then error('unread') end return false", "if x == 99 then return nil end return false"):
        lua, G, E, act = aged(hall + "E.GAME.bad_rock = function(x) " + bad + " end")
        for s in ("pri = 3", "first = true", "pri = 3, dry_run = true"):
            assert act(s=s).get("rejected"), (bad, s)
        assert touched(G) == ({}, [], 0), touched(G)
    lua, G, E, act = aged(hall)
    assert act()["ok"] and len(dict(G.lvl)) == 100


@lua_test("dig: the game's own reading: a tile unread, warm, or with water or magma beside, over or under it")
def _():
    lua, G, E = RD.world()
    src = (ROOT / "lua/ai-dig-stale.lua").read_text(encoding="utf-8")
    got = lua.execute("""
        local src, T, n = ..., {}, 0
        local env = setmetatable({}, {__index = _G})
        env.reqscript = function(m) if m == 'ai-util' then return {} end
            return {tile_info = function(x, y, z) n = n + 1 local v = T[x .. ',' .. y .. ',' .. z] if v == false then return nil end return v or {} end} end
        assert(load(src, 'stale', 't', env))()
        local b, out = env.GAME.bad_rock, {}
        out[1] = b(1, 1, 1) == false
        T = {['1,1,1'] = false}; out[2] = b(1, 1, 1) == true
        T = {['2,2,2'] = {liquid = true}}; out[3] = b(1, 1, 1) == true
        T = {['0,1,0'] = {aquifer = true}}; out[4] = b(1, 1, 1) == true
        T = {['1,1,1'] = {warm = true}}; out[5] = b(1, 1, 1) == true
        T, n = {}, 0
        local seen = {}
        for x = 1, 10 do b(x, 1, 1, seen) end
        out[6] = n == 12 * 9
        return table.unpack(out)""", src)
    assert got == (True,) * 6, got


@lua_test("dig: a defence work's beside a cistern: each a patch of its own; the cistern's is never touched, the refuge's gets its help")
def _():
    for theirs in ("G.owners['14,5,3'] = 'project:9'", "E.GAME.work_at = function(x) return x == 14 and 'cistern' or nil end"):
        lua, G, E, act = aged("for x = 10, 14 do mark(x, 5, 3) end job(10, 5, 3) job(14, 5, 3) G.owners = {} for x = 10, 13 do G.owners[x .. ',5,3'] = 'defence:refuge' end " + theirs)
        r = back(E.rows())
        assert sorted((x["of"].split(":")[0], x["tiles"]) for x in r) in ([("defence", 4), ("project", 1)], [("defence", 4), ("work", 1)]), r
        assert act("14,5,3").get("rejected") and touched(G)[0] == {}
        assert act()["ok"] and "14,5,3" not in dict(G.lvl) and len(dict(G.lvl)) == 4


@lua_test("dig: a tile that is both, or nobody's between the two: theirs, whichever comes first; owners unread: nothing is touched")
def _():
    base = "for x = 10, 14 do mark(x, 5, 3) end G.owners = {['10,5,3'] = 'defence:refuge'} "
    for code in ("E.GAME.work_at = function(x) return x == 10 and 'cistern' or nil end", "G.owners['14,5,3'] = 'project:9'",
                 "G.owners = {['14,5,3'] = 'defence:refuge', ['10,5,3'] = 'project:9'}", "G.unread = true",
                 "E.GAME.works_known = function() error('no') end", "E.GAME.owners = function() return {}, true end"):
        lua, G, E, act = aged(base + code)
        for at in ("10,5,3", "12,5,3", "14,5,3"):
            assert act(at).get("rejected"), (code, at)
        assert touched(G) == ({}, [], 0), code


@lua_test("dig: the water works' own reading: one that can't be read, or a ground not kept, is told")
def _():
    src = (ROOT / "lua/ai-feat-works_finish.lua").read_text(encoding="utf-8")
    got = LuaRuntime(unpack_returned_tuples=True).execute("""
        local rec = {on = true}
        local env = setmetatable({}, {__index = _G})
        env.reqscript = function(m) if m == 'ai-util' then return {site_get = function() return rec end, abs_tick = function() return 5 end} end error(m) end
        assert(load(..., 'works', 't', env))()
        local a = env.known()
        env.SOURCES = {}; env.forget(); local b = env.known()
        rec = {}; env.forget(); return a, b, env.known()""", src)
    assert got == (False, True, False), got


@lua_test("dig: taken up again between the report and the step: his job stays his; one held for a day without a stroke is taken from him")
def _():
    hall = "for x = 10, 13 do mark(x, 5, 3) end job(10, 5, 3) job(11, 5, 3) "
    free = "G.freed = 0 E.GAME.let_go = function() G.freed = G.freed + 1 return true end "
    lua, G, E, act = aged(hall + free)
    lua.execute("dig(10, 5, 3) job(11, 5, 3, true)")
    assert act("11,5,3").get("rejected") and touched(G)[0] == {} and G.freed == 0, "a tile was dug"
    lua, G, E, act = aged(hall + free)
    lua.execute("job(10, 5, 3, true)")
    assert act().get("rejected") and G.freed == 0, "taken a moment ago"
    lua, G, E, act = aged(hall + free + "job(10, 5, 3, true)")
    lua.execute("job(11, 5, 3, true)")
    r = act()
    assert r["ok"] and r["freed"] == 1 == G.freed, r
    assert act(s="pri = 5").get("rejected"), "never later than it is"


@lua_test("dig: thirty old plans and works, and twenty nobody can get to, do not keep the refuge and a hall that waits off the list")
def _():
    code = """G.owners, G.near = {}, {['900,5,3'] = true, ['920,5,3'] = true}
        for i = 1, 30 do mark(i * 5, 5, 3, {marker = i % 2 == 0}); if i % 2 == 1 then G.owners[(i * 5) .. ',5,3'] = 'project:' .. i end end
        for i = 1, 20 do mark(i * 5, 50, 3) end"""
    lua, G, E, act = aged(code, 10)
    assert len(RD.days(lua, G, E, 0)) == 12
    lua.execute("mark(900, 5, 3) G.owners['900,5,3'] = 'defence:refuge' mark(920, 5, 3)")
    r = RD.days(lua, G, E, 5)
    assert len(r) == 12 and {"900,5,3", "920,5,3"} <= {x["at"] for x in r}, r
    assert [x["days"] for x in r] == sorted((x["days"] for x in r), reverse=True)
    lua.execute("for i = 1, 14 do mark(1000 + i * 5, 5, 3) G.near[(1000 + i * 5) .. ',5,3'] = true end")
    r = RD.days(lua, G, E, 5)
    assert len(r) == 12 and sum(x["cause"] == "no_job" for x in r) == 8, "four places are kept for what is only told"


def sprung(*tiles):
    W, p = SM.world()
    for t in tiles:
        W.bld[t].out = True
    W.M.note()
    for t in tiles:
        W.bld[t].out = None
    return W, p


@test("traps: the old one stands until the new one is built and armed; meanwhile no second is ordered, and it is not called moved")
def _():
    W, p = sprung("5,1,1")
    log = lambda: list(W.log.values())      # noqa: E731
    assert W.M.move(3)["ordered"] == 1 and log() == ["up 7,1,1"]
    new = W.bld["7,1,1"]
    for unready in ({"built": False}, {"built": True, "out": True}, {"out": None, "busy": True}):
        for k, v in unready.items():
            new[k] = v
        r = W.M.move(3)
        assert r["ok"] is False and "not ready" in r["error"] and log() == ["up 7,1,1"] and W.M.report()["moved"] == 0, unready
    new.busy = None
    W.bld["5,1,1"].holds = True
    assert W.M.move(3)["ok"] is False and W.bld["5,1,1"] is not None
    W.bld["5,1,1"].holds = None
    assert W.M.move(3, True)["moved"] == 1 and log() == ["up 7,1,1"]
    assert W.M.move(3)["moved"] == 1 and log() == ["up 7,1,1", "down 5,1,1"]
    assert W.M.report()["sprung"] == 0 and W.M.report()["moved"] == 1


@test("traps: the new one is taken away before it was built: another is ordered; the game won't take the old one down: still ours")
def _():
    W, p = sprung("5,1,1")
    W.M.move(3)
    W.bld["7,1,1"] = None
    assert W.M.move(3)["ordered"] == 1 and W.bld["7,1,1"] is not None and W.bld["5,1,1"] is not None
    W.bld["7,1,1"].built = True
    W.M.GAME.take_down = lambda r: False
    assert W.M.move(3)["ok"] is False and W.M.report()["sprung"] == 1 and W.M.report()["moved"] == 0


@test("traps: prisoners of an earlier siege are no catch of this one; not known: none is; survivors of an earlier siege remember too")
def _():
    import planner_trap_moves as T
    now = 403200 + 10 * DAY
    moved, forgot = [{"type": "defence_traps", "move": True, "n": 3}], [{"type": "defence_traps", "move": True, "forget": True}]

    def siege(m, kills, since=now - 3 * DAY, until=now - DAY):
        T.told([{"what": "siege_summary", "invaders": 20, "kills": kills, "since": since, "until": until}], m)
    for before, held, kills, want in ((2, 2, 18, moved), (0, 2, 18, forgot), (2, 4, 18, forgot), (2, 1, 18, moved), (None, 2, 18, moved), (2, 2, 20, forgot)):
        m = SM.memory()
        if before is not None:
            SM.ask(SM.state(day=5, held=before), m)
        siege(m, kills)
        s = SM.state(held=held)
        assert SM.ask(s, m) == want and SM.ask(s, m) == want, (before, held, kills)
    m = SM.memory()
    SM.ask(SM.state(day=1, held=0), m)
    siege(m, 10, now - 8 * DAY, now - 6 * DAY)
    assert SM.ask(SM.state(day=5, held=1), m) == moved
    siege(m, 20)
    assert SM.ask(SM.state(held=1), m) == moved, "those of the first siege know them still"


@test("stores: a load that comes, or is lost, over midnight is written on the day its goods are")
def _():
    h = RS.Hall()
    W = h.W
    W.run(50)
    b, _d = h.load("Urist")
    c, _e = h.load()
    W.run(DAY - 1 - W.tick % DAY)                    # (the last tick of the day)
    W.put(b, 9, 90)
    W.free(c)
    W.run(50)
    r = h.row()
    assert r["today"]["came"] == {"ordered": 25} and r["today"]["arrived"] == 1 and sum(r["today"]["lost"].values()) == 1, r
    assert r["last"]["asked"] == 2 and "arrived" not in r["last"] and "lost" not in r["last"] and "came" not in r["last"], r
    h = RS.Hall()
    h.W.run(DAY - 20 - h.W.tick % DAY)
    h.W.run(25)
    if h.row()["today"]["day"] == h.W.tick // DAY - 1:      # (no reading yet on the new day)
        h.load()
        r = h.row()
        assert r["today"]["asked"] == 1 and r["last"]["asked"] == 0, r
    h.total()


if __name__ == "__main__":
    finish()
