"""(0.114, the second reader's list on water) A channel is never dug unchecked; the lake gate's watcher outlasts an unread
gate; the cavern's own feature and what shows a fort; a hatch's state saved again; the stair beside a tree.

    python tests/test_114_round2_water.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

_test, harness.test = harness.test, (lambda *_a, **_k: (lambda f: f))
import test_110_water_reach as REACH  # noqa: E402
import test_111_reserve_seal as X  # noqa: E402
import test_builder as TB  # noqa: E402
harness.test = _test
import test_114_cavopen_lost as CAV  # noqa: E402
from harness import finish, test  # noqa: E402

_ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_stair.py"), "__name__": "rig114s"}
_src = (ROOT / "tests" / "test_114_treefall_stair.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("@test(")], "rig114s", "exec"), _ns)
rig, stands, t, DAY = _ns["rig"], _ns["stands"], _ns["t"], _ns["DAY"]
beast = _ns["_ns"]["_ns"]["beast"]
SPOT = (61, 60, 170)


def step1(**kw):
    """The first step ordered."""
    r = rig()
    assert r[3].build(t({"unit_id": 1})).ok
    return r


# --- 1: the cave-in check that can't run ----------------------------------------------------------

def _broken_check(fn):
    LUA, G = TB.LUA, TB.LUA.globals()
    real = G.reqscript
    G.reqscript = LUA.eval("""function(real) return function(n)
        if n == 'ai-hazards' then return {channel_check = function() error('check boom') end} end
        return real(n) end end""")(real)
    try:
        return fn()
    finally:
        G.reqscript = real


def _cells(*texts):
    return TB.LUA.table_from([TB.LUA.table_from({"x": i, "y": 0, "text": x}) for i, x in enumerate(texts)])


@test("1: the cave-in check throws: no blueprint with a channel is dug, dry or not; plain digging goes on; the next ask digs")
def _():
    B, W = TB.B, TB.W
    W.reset()
    for dry in (True, False):
        s = _broken_check(lambda: B.quickfort_apply("dig", _cells("d", "h1"), 50, 40, 40, "run", dry))
        assert B.stat(s, "dig_designated") == 0 and s.dig_guard_retry and "check boom" in s.dig_guard_error, dict(s)
        assert "asked again" in B.dig_guard_note(s) and "underworld" not in B.dig_guard_note(s)
    assert not W.get(40, 40, 50).designated and not W.get(41, 40, 50).designated
    s = _broken_check(lambda: B.quickfort_apply("dig", _cells("d"), 50, 40, 40))
    assert B.stat(s, "dig_designated") == 1
    s = B.quickfort_apply("dig", _cells("h1"), 50, 41, 40)
    assert B.stat(s, "dig_designated") == 1 and W.get(41, 40, 50).designated


@test("1: a level refused because the check could not run: its place is not marked as refused")
def _():
    B, LUA = TB.B, TB.LUA
    real = B.quickfort_apply
    for retry in (True, False):
        TB._reset(True)
        B.quickfort_apply = LUA.eval("""function(retry) return function()
            return {dig_designated = {value = 0}, dig_guard_retry = retry or nil, dig_guard_error = 'check boom'} end end""")(retry)
        try:
            r = TB.start(kind="hospital", beds=8)
        finally:
            B.quickfort_apply = real
        assert not r.ok and "dry run disagreed" in r.error and ("check boom" in r.error) is retry, dict(r)
        assert len(list(B.refused_sites().values())) == (0 if retry else 1), retry


# (before the lake's tests: their rig keeps ground of this same map off)
@test("a cave-in refusal in a level's dry run is told as one, not as the underworld's guard")
def _():
    B, LUA = TB.B, TB.LUA
    real = B.quickfort_apply
    TB._reset(True)
    B.quickfort_apply = LUA.eval("""function() return {dig_designated = {value = 0}, dig_guard_refused = {value = 2},
        dig_guard_why = 'hang', dig_guard_cave_ins = {value = 2}, dig_guard_cave_why = 'hang'} end""")
    try:
        r = TB.start(kind="hospital", beds=8)
    finally:
        B.quickfort_apply = real
    assert not r.ok and "a cave-in would follow" in r.error and "underworld" not in r.error, r.error


# --- 4: the lake's gate ------------------------------------------------------------------------------

@test("4: the gate unread at one beat: the watch goes on and shuts it at the next; the gate gone: the watch ends")
def _():
    R, G, bed, U, p = X.rig()
    X.on(R, G, bed, "filling")
    G.danger = "a beast"
    real = R.bld
    for broken in ("function() return nil, true end", "function() return {id = 1, b = {}} end"):
        R.bld = bed.lua.eval(broken)
        G.beat()
        assert G.timer and R.WATCH.on and "could not be read" in R.WATCH.error, broken
    R.bld = real
    G.beat()
    assert X.T.gate(G, p).closed and R.WATCH.error is None
    R, G, bed, U, p = X.rig()
    X.on(R, G, bed, "filling")
    R.bld = bed.lua.eval("function() return nil end")
    G.beat()
    assert not R.WATCH.on


@test("4: bld itself tells an error from an empty tile")
def _():
    src = (ROOT / "lua" / "ai-lake-cistern.lua").read_text(encoding="utf-8")
    fn = src[src.index("function bld(x, y, z)"):]
    fn = fn[:fn.index("\nend\n") + 5]
    a, b, c, d = TB.LUA.execute("""local src = ...
        local find
        local env = setmetatable({xyz2pos = function() return {} end, dfhack = {buildings = {findAtTile = function() return find() end}}},
                                 {__index = _G})
        assert(load(src, 'bld', 't', env))()
        find = function() error('boom') end
        local a, b = env.bld(1, 1, 1)
        find = function() return nil end
        local c, d = env.bld(1, 1, 1)
        return a, b, c, d""", fn)
    assert (a, b, c, d) == (None, True, None, None)


# --- 5, 13: whose ground is the fort's ---------------------------------------------------------------

@test("5: a citizen on a tile of the block's other (local) feature is on no cavern's tile: any doubt reads open")
def _():
    m = CAV.Map()
    lost = m.cits + [(10, 10, 40)]
    assert m.read(lost) == (False, 1)
    m.lua.execute("""local W = ...
        local d = debug.getupvalue(W.read, 1)
        for i = 1, 10 do
            local n, v = debug.getupvalue(W.read, i)
            if n == 'dfh' then v.maps.getTileFlags = function(_, _, z) return {feature_global = false, feature_local = z <= 45} end end
        end""", m.W)
    assert m.read(lost) == (True, 0)


@test("13: a trap, or what is only ordered, shows no fort on the cavern's floor; a lever, a finished or unread building does")
def _():
    def look(btype, trap=None, stage=3):
        m = CAV.Map()
        m.W.build(20, 10, 40, None, True)
        m.lua.execute("""local W, bt, trap, stage = ...
            local n, env
            for i = 1, 10 do n, env = debug.getupvalue(W.read, i) if n == 'env' then break end end
            env.df.building_type, env.df.trap_type = {Trap = 1, Bed = 2}, {[1] = 'CageTrap', [2] = 'Lever'}
            local b = W.buildings[1]
            b.trap_type = trap
            b.getType = function() if bt == 0 then error('unread') end return bt end
            b.getBuildStage, b.getMaxBuildStage = function() return stage end, function() return 3 end""",
                      m.W, btype, trap, stage)
        return m.read(m.cits + [(10, 10, 40)])
    assert look(1, 1) == (False, 1) and look(2, stage=0) == (False, 1)
    assert look(1, 2) == (True, 0) and look(2) == (True, 0) and look(0) == (True, 0)


# --- 8: the hatch's state ----------------------------------------------------------------------------

@test("8: a hatch shut whose save fails (false or an error): saved again at the next beat, once; then no more")
def _():
    for how in ("return false", "error('boom')"):
        lua = REACH.LuaRuntime(unpack_returned_tuples=True)
        src = REACH.GAME
        for line in ("env.watch_projects = function() return env.DATA end\n", "env.watch_projects_saved = function() end\n"):
            assert line in src
            src = src.replace(line, "")                 # (the real ones here)
        read = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")  # noqa: E731
        e = lua.execute(src, read("ai-builder-wells-watch.lua"), read("ai-shaft-reach.lua"))
        lua.execute("""local e, how = ...
            e.N, e.LOADS, e.PROJECTS_GEN, e.OKSAVE = 0, 0, 0, false
            local fail = load(how)
            e.save_projects = function()
                e.N, e.PROJECTS_GEN = e.N + 1, e.PROJECTS_GEN + 1
                if not e.OKSAVE then return fail() end
                return true
            end
            e.load_projects = function() e.LOADS = e.LOADS + 1; return e.DATA end
            e.projects_held = function() return false end
            e.shaft_threats = function() return e.HIT and {[1] = {v = {great = true}}} or {} end""", e, how)
        e.shaft_watch_start()
        e.HIT = True
        e.CB()
        assert e.HATCH.closed and e.N == 1 and e.SHAFT_WATCH.unsaved, (how, e.N, e.SHAFT_WATCH.error)
        assert e.SHAFT_WATCH.pdata.list[1].shaft_gate.auto_shut
        e.CB()
        assert e.N == 2 and e.LOADS == 1, (how, e.N, e.LOADS)
        e.OKSAVE = True
        e.CB()
        assert e.N == 3 and not e.SHAFT_WATCH.unsaved
        e.CB()
        assert e.N == 3 and e.SHAFT_WATCH.error is None, e.SHAFT_WATCH.error


# --- the stair beside a tree -------------------------------------------------------------------------

@test("2: an order that can't be cancelled is asked again every look; held only once it is gone")
def _():
    E, G, F, S, u, laid, here, home = step1()
    real, n = E.dfhack.buildings.deconstruct, []

    def no(_b):
        n.append(1)
        return False
    E.dfhack.buildings.deconstruct = no
    beast(G, 80, y=60, z=171, great=False)
    G.advance(300)
    assert len(n) >= 2 and SPOT in here and not S.report().list[1].held
    E.dfhack.buildings.deconstruct = real
    G.advance(100)
    assert SPOT not in here and S.report().list[1].held
    assert [x.kind for x in F.section().log.values()].count("tree_stair_held") == 1


@test("3: dangers that can't be read, by an answer or an error, take the outside order back; read again: laid again")
def _():
    for how in ("none", "throws"):
        E, G, F, S, u, laid, here, home = step1()
        real = F.read_dangers

        def bad(*_a, how=how):
            if how == "throws":
                raise RuntimeError("boom")
            return None
        F.read_dangers = bad
        G.advance(100)
        assert SPOT not in here and S.report().n == 1, how
        assert "tree_stair_held" not in [x.kind for x in F.section().log.values()]
        F.read_dangers = real
        G.advance(100)
        assert SPOT in here and len(laid) == 2, how


@test("3: halted: an order stays while it is safe and goes when an enemy comes; nothing new is laid")
def _():
    E, G, F, S, u, laid, here, home = step1()
    E._halt.is_halted = lambda: True
    G.advance(200)
    assert SPOT in here
    beast(G, 80, y=60, z=171, great=False)
    G.advance(100)
    assert SPOT not in here
    G.units[1] = None
    G.advance(200)
    assert len(laid) == 1


@test("6, 12: another's construction on the tile is not taken down; another column is taken at once, or he is given up")
def _():
    for other in (True, False):
        E, G, F, S, u, laid, here, home = step1()
        if other:
            for z, shape in ((172, "EMPTY"), (171, "EMPTY"), (170, "FLOOR")):
                G.shapes[f"59,60,{z}"] = shape
            G.groups["59,60,170"] = home
        here[SPOT] = t({"id": 99, "getType": lambda _b: "Construction"})
        tile = E.tile

        def seen(x, y, z, tile=tile, here=here):
            r = tile(x, y, z)
            if r and (x, y, z) in here:
                r.occupied = True
            return r
        E.tile = seen
        G.advance(200)
        assert here[SPOT].id == 99
        if other:
            assert laid[1:] == [("Cu", 59, 60, 170)] and S.report().n == 1, laid
        else:
            assert S.report().n == 0 and S.report().given_up == 1 and len(laid) == 1


@test("7: the next step is not ordered while the save fails; kept again: it is, and an enemy takes that one back")
def _():
    E, G, F, S, u, laid, here, home = step1()
    U = S.U
    real = U.site_put
    stands(G, here, SPOT, "STAIR_UP")
    U.site_put = lambda *_a: False
    G.advance(300)
    assert len(laid) == 1
    U.site_put = real
    G.advance(100)
    assert laid[1:] == [("Cx", 61, 60, 171)]
    beast(G, 80, y=60, z=171, great=False)
    G.advance(100)
    assert not here


@test("9: off the tree but on ground that joins neither the fort nor the stair's foot: not counted as rescued")
def _():
    for joined in (False, True):
        E, G, F, S, u, laid, here, home = step1()
        u.pos.z = 170
        G.groups[f"{u.pos.x},{u.pos.y},170"] = home if joined else 777
        G.advance(100)
        r = S.report()
        assert r.n == 0 and not here and (r.done, r.given_up) == ((1, 0) if joined else (0, 1)), dict(r)


@test("10: a stair that doesn't lead on is no step; a lower step gone is built again before anything over it")
def _():
    E, G, F, S, u, laid, here, home = step1()
    stands(G, here, SPOT, "STAIR_UP")
    G.advance(100)
    stands(G, here, (61, 60, 171), "STAIR_UPDOWN")
    G.advance(100)
    assert laid[2] == ("Cd", 61, 60, 172)
    G.shapes["61,60,171"] = "EMPTY"
    G.advance(100)
    assert laid[3:] == [("Cx", 61, 60, 171)] and (61, 60, 172) not in here, laid
    stands(G, here, (61, 60, 171), "STAIR_UP")
    G.advance(100)
    assert len(laid) == 4 and S.report().n == 0 and S.report().given_up == 1


@test("11: a dry run for one whose stair is under way looks at nothing and says it was dry")
def _():
    E, G, F, S, u, laid, here, home = step1()
    n = []
    real = S.look
    S.look = lambda: n.append(1)
    S.TIMER.id = None
    r = S.build(t({"unit_id": 1, "dry_run": True}))
    assert r.ok and r.already and r.dry_run and not n
    r = S.build(t({"unit_id": 1}))
    assert r.already and r.dry_run is None and n
    S.look = real


@test("14: a step the game refuses is not counted as begun")
def _():
    E, G, F, S, u, laid, here, home = step1()
    stands(G, here, SPOT, "STAIR_UP")
    E._B.quickfort_apply = lambda *_a: t({"build_designated": t({"value": 0})})
    G.advance(200)
    assert S.report().list[1].at == 1 and S.report().list[1].begun == 1
    E.dfhack.units.isDead = lambda _u: True
    G.advance(100)
    said = [x for x in F.section().log.values() if x.kind == "tree_stair_over"]
    assert "1 of 3 step(s) begun" in str(dict(said[-1])), dict(said[-1])


# --- the third reader's list -----------------------------------------------------------------------

@test("a shut gate whose opening can't be read is not taken for closed: the watch goes on")
def _():
    R, G, bed, U, p = X.rig()
    X.on(R, G, bed, "filling")
    R.bld = bed.lua.eval("function() return {id = 1, type = 'Floodgate', built = true, closed = true, unread = true, b = {}} end")
    G.beat()
    assert R.WATCH.on and G.timer
    src = (ROOT / "lua" / "ai-lake-cistern.lua").read_text(encoding="utf-8")
    fn = src[src.index("function bld(x, y, z)"):]
    r = TB.LUA.execute("""local src = ...
        local b = {id = 1, getType = function() return 1 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
        b.gate_flags = setmetatable({closed = true, closing = false}, {__index = function() error('unread') end})
        local env = setmetatable({df = {building_type = {[1] = 'Floodgate'}}, xyz2pos = function() return {} end,
            dfhack = {buildings = {findAtTile = function() return b end}}}, {__index = _G})
        assert(load(src, 'bld', 't', env))()
        return env.bld(1, 1, 1)""", fn[:fn.index("\nend\n") + 5])
    assert r.closed and r.unread


@test("a shut hatch with a pull on order when a danger comes: the pull is called off, the hatch stays shut")
def _():
    src = (ROOT / "lua" / "ai-builder-wells-watch.lua").read_text(encoding="utf-8")
    lua = REACH.LuaRuntime(unpack_returned_tuples=True)
    game = REACH.GAME.replace("job_of = function() return nil end", "job_of = function() return env.JOB end")
    e = lua.execute(game, src, (ROOT / "lua" / "ai-shaft-reach.lua").read_text(encoding="utf-8"))
    lua.execute("""local e = ...
        e.HATCH.closed, e.JOB, e.OFF = true, {}, 0
        e.dfhack.job = {removeJob = function() e.JOB = nil; e.OFF = e.OFF + 1 end}
        e.shaft_threats = function() return {[1] = {v = {great = true}}} end""", e)
    e.shaft_watch_start()
    e.CB()
    assert e.OFF == 1 and e.HATCH.closed and e.PULLS == 0, e.SHAFT_WATCH.error


def watchers():
    """The real watch_projects family of the builder, its saves counted."""
    lua = REACH.LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-builder-wells-watch.lua").read_text(encoding="utf-8")
    src = src[src.index("WATCH_RELOAD = 1200"):src.index("local function shaft_watch_tick()")]
    return lua, lua.execute("""local src = ...
        local e = setmetatable({NOW = 0, OKSAVE = false, STORE = 'old', PROJECTS_GEN = 0}, {__index = _G})
        e.abs_now = function() return e.NOW end
        e.projects_held = function() return e.HELD ~= nil end         -- (0.116: the builder's own, test_116_saves_keep)
        e.load_projects = function() return {v = e.HELD or e.STORE} end
        e.save_projects = function(d, keep)
            e.PROJECTS_GEN = e.PROJECTS_GEN + 1
            if e.OKSAVE then e.STORE, e.HELD = d.v, nil elseif keep then e.HELD = d.v end
            return e.OKSAVE
        end
        assert(load(src, 'watch', 't', e))()
        return e""", src)


@test("a change one well watcher could not save is saved by the other, and outlasts the day's reload")
def _():
    lua, e = watchers()
    a, b = lua.table(), lua.table()
    e.watch_projects(b)
    d = e.watch_projects(a)
    d.v = "new"
    assert e.watch_projects_save(a, d) is False and e.STORE == "old"
    e.NOW = 5000
    assert e.watch_projects(b).v == "new" and b.unsaved
    e.OKSAVE = True
    assert e.watch_projects_save(b, e.watch_projects(b)) and e.STORE == "new"
    assert e.watch_projects(a).v == "new" and not a.unsaved
    # somebody else saved after a failure: ours was in what he read, and is written with his (0.116; it was lost)
    e.OKSAVE = False
    d = e.watch_projects(a)
    d.v = "ours"
    e.watch_projects_save(a, d)
    e.OKSAVE = True
    assert e.save_projects(e.load_projects()) and e.STORE == "ours"
    assert e.watch_projects(b).v == "ours" and not b.unsaved
    src = (ROOT / "lua" / "ai-builder-wells-watch.lua").read_text(encoding="utf-8")
    assert "SHAFT_WATCH = {on = false}" in src        # (never into another fort)


@test("the safety watcher with nothing left to watch goes on while its last change is unsaved")
def _():
    lua = REACH.LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-well-safety.lua").read_text(encoding="utf-8")
    src = src[src.index("local function tick()"):src.index("function watch_start()")] + "\nTICK = tick\n"
    e = lua.execute("""local src = ...
        local e = setmetatable({STATE = {on = true}, WATCH_TICKS = 100, OK = false, N = 0}, {__index = _G})
        e.ai_halted = function() return false end
        e.dfhack = {timeout = function() return 1 end}
        e.watch_once = function() return {wells = 0, changed = e.N == 0} end
        e.feet = function() return false end
        e.far_runs = function() return false end
        e.builder = function() return {watch_projects = function() return {} end,
            watch_projects_save = function(st) e.N = e.N + 1; st.unsaved = not e.OK or nil end} end
        assert(load(src, 'tick', 't', e))()
        return e""", src)
    e.TICK()
    assert e.STATE.on and e.STATE.timer and e.STATE.error is None, e.STATE.error
    e.OK = True
    e.TICK()
    assert e.N == 2 and not e.STATE.on


@test("switched off while an order can't be taken back: kept, taken back later, nothing built; a failed save is told")
def _():
    E, G, F, S, u, laid, here, home = step1()
    real = E.dfhack.buildings.deconstruct
    E.dfhack.buildings.deconstruct = lambda _b: False
    off = t({"stop": True})
    r = S.build(off)
    assert not r.ok and r.waiting and SPOT in here and S.report().n == 1 and S.report().given_up == 1
    G.advance(200)
    E.dfhack.buildings.deconstruct = real
    G.advance(100)
    assert SPOT not in here and S.report().n == 0 and S.report().given_up == 1 and len(laid) == 1
    E, G, F, S, u, laid, here, home = step1()
    put = S.U.site_put
    S.U.site_put = lambda *_a: False
    r = S.build(t({"stop": True}))
    assert not r.ok and r.waiting and SPOT not in here
    S.U.site_put = put


@test("somebody else's construction already on the next level is never taken for ours; ours with an unsaved id is")
def _():
    E, G, F, S, u, laid, here, home = step1()
    above = (61, 60, 171)
    here[above] = t({"id": 99, "getType": lambda _b: "Construction"})
    stands(G, here, SPOT, "STAIR_UP")
    beast(G, 80, y=60, z=171, great=False)
    G.advance(200)
    assert above in here
    E, G, F, S, u, laid, here, home = step1()
    stands(G, here, SPOT, "STAIR_UP")
    put, n = S.U.site_put, []

    def second_fails(*a):
        n.append(1)
        return put(*a) if len(n) == 1 else False
    S.U.site_put = second_fails
    G.advance(100)
    S.U.site_put = put
    assert above in here and len(n) == 2
    beast(G, 80, y=60, z=171, great=False)
    G.advance(100)
    assert above not in here


@test("another column is ordered only once the dangers there are judged")
def _():
    E, G, F, S, u, laid, here, home = step1()
    for z, shape in ((172, "EMPTY"), (171, "EMPTY"), (170, "FLOOR")):
        G.shapes[f"59,60,{z}"] = shape
    G.groups["59,60,170"] = home
    G.shapes["61,60,171"] = "WALL"
    stands(G, here, SPOT, "STAIR_UP")
    real = E.fell_danger
    E.fell_danger = lambda vis, r, s: 5 if r.x == 59 else None
    G.advance(300)
    assert len(laid) == 1 and S.report().list[1].x == 59
    E.fell_danger = real
    G.advance(100)
    assert laid[1:] == [("Cu", 59, 60, 170)]


if __name__ == "__main__":
    finish()
