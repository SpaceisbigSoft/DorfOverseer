"""(0.115, second review of the bridges) No look keeps a gate open before an enemy, nor for ever for one who gets nowhere; no
queued pull undoes a flood's; a new alarm has an age of its own; the winter cistern's bucket is told from another pond's; a kept
survey of the caverns says that it is old.

    python tests/test_115_round2_bridges.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

LUADIR = ROOT / "lua"


def rig(name, stop):
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


C = rig("test_115_crush_bridge.py", '\n@test("the child of game 6')
LUA, world, unit, walk_in, go, t = (C[k] for k in ("LUA", "world", "unit", "walk_in", "go", "t"))
TWO = LUA.eval("""function(E, G, W)
    local a = G.blds[9]
    local b = {id = 10, x1 = 160, y1 = 149, x2 = 160, y2 = 149, z = 171, jobs = {}, getType = function() return 5 end,
               gate_flags = {raised = a.gate_flags.raised, raising = false, lowering = false}}
    G.blds[10] = b
    local ma, mb = {}, {}
    W.lever.linked_mechanisms = {ma, mb}
    E.dfhack.items.getGeneralRef = function(m) return {getBuilding = function() return m == ma and a or b end} end
    return b end""")


def held(E):
    r = E.bridge_pull_hold(137)
    return r[0] if isinstance(r, tuple) else r


@test("one lever, two bridges: an enemy at the one, a dwarf on his way over the other: shut; a dwarf ON the other still holds")
def _():
    for enemy, first in ((True, 9), (False, 9), (True, 10)):
        E, G, W = world()
        TWO(E, G, W)
        near, far = (108, 160) if first == 9 else (160, 108)
        unit(G, far - 9, 149, 171, path=[(x, 149, 171) for x in range(far - 8, far + 3)])
        if enemy:
            unit(G, near + 5, 149, 171, own=False, danger=True)
        assert held(E) is not enemy, (enemy, first)
        E.pull_instant(137)
        assert W.n == (1 if enemy else 0)
        E, G, W = world()
        TWO(E, G, W)
        unit(G, near + 5, 149, 171, own=False, danger=True)
        unit(G, far, 149, 171)
        assert held(E) is True and W.n == 0, "one standing on a bridge is not flung"


@test("a dwarf's pull under way for that lever is not taken off by the watcher because of the other bridge")
def _():
    for enemy in (True, False):
        E, G, W = world()
        TWO(E, G, W)
        eq = E.GATES.entrances[1].equipment
        eq[2] = t({"id": 10, "kind": "bridge", "lever_id": 137, "x1": 160, "y1": 149, "x2": 160, "y2": 149, "z": 171})
        E.GATES.mine = t({9: True, 10: True})
        unit(G, 151, 149, 171, path=[(x, 149, 171) for x in range(152, 163)])
        if enemy:
            unit(G, 113, 149, 171, own=False, danger=True)
        W.lever.jobs[1] = t({"job_type": 77})
        assert E.hold_queued_bridge_pulls() == (0 if enemy else 1), enemy


@test("a goal on the bridge nobody walks to holds the gate 300 ticks, not for ever; the first step holds it again")
def _():
    for path in ((), walk_in(9)[1]):
        E, G, W = world()
        u = unit(G, 99, 149, 171, path=path, dest=(108, 149, 171))
        assert held(E) is True
        for _ in range(29):
            W.t += 10
            assert held(E) is True, W.t
        W.t += 10
        assert held(E) is False
        assert E.bridge_hold(G.blds[9], True) is False, "the watcher's own look as well"
        u.pos.x = 100
        assert held(E) is True, "he walks after all"


@test("looks far apart: one still on the same tile gets nowhere, one elsewhere is on a new walk")
def _():
    for moved in (False, True):
        E, G, W = world()
        u = unit(G, 99, 149, 171, dest=(108, 149, 171))
        assert held(E) is True
        W.t += 2000
        if moved:
            u.pos.x = 97
        assert held(E) is moved


@test("one who goes to and fro and comes no nearer holds it a day, a slow walker as long as he walks")
def _():
    E, G, W = world()
    u = unit(G, 99, 149, 171, dest=(108, 149, 171))
    for i in range(119):
        assert held(E) is True, i
        W.t += 10
        u.pos.x = 99 + i % 2
    W.t += 10
    u.pos.x = 98
    assert held(E) is False
    E, G, W = world()
    x, path = walk_in(9)
    unit(G, x, 149, 171, path=path)
    for i in range(8 * 25):                       # 250 ticks a tile
        assert held(E) is True, i
        go(W, 10, pace=250)


@test("two waiting for the same bridge: both clocks run at once")
def _():
    E, G, W = world()
    unit(G, 99, 149, 171, dest=(108, 149, 171))
    unit(G, 98, 149, 171, dest=(108, 149, 171))
    held(E)
    W.t += 300
    assert held(E) is False


@test("an instant pull refused: the dwarf already on his way to the lever is called off with it, whoever sent him")
def _():
    E, G, W = world()
    W.lever.jobs[1] = t({"job_type": 77})         # (none the span watch knows of: from before a load)
    unit(G, 108, 149, 171)
    r = E.pull_instant(137)
    assert (r[0] if isinstance(r, tuple) else r) is False and len(W.lever.jobs) == 0 and W.n == 0


def builder(E, W):
    src = (LUADIR / "ai-builder-cistern-status.lua").read_text(encoding="utf-8")
    a, b = src.index("function lever_pull_pending(lever_id)"), src.index("\n-- Items of a kind the fort has")
    return LUA.eval("""function(E, src)
        local B = setmetatable({reqscript = function(n) if n == 'ai-gates' then return E end error(n) end}, {__index = E})
        assert(load(src, 'pull', 't', B))()
        return B.pull end""")(E, src[a:b])


@test("a flood's pull calls off the dwarf on his way to the same lever: he would let the water in again")
def _():
    E, G, W = world()
    W.lever.linked_mechanisms = t({})
    W.lever.jobs[1] = t({"job_type": 77})
    pull = builder(E, W)
    pull(137, True)
    assert W.n == 1 and len(W.lever.jobs) == 0


@test("a pull from before a load is looked at again once somebody asks for it")
def _():
    E, G, W = world()
    W.lever.jobs[1] = t({"job_type": 77})
    unit(G, 108, 149, 171)
    builder(E, W)(137, False)
    assert len(W.lever.jobs) == 0 and W.n == 0


@test("a new alarm beside an old enemy holds the army; an old alarm with it does not; one cause's alarm on and off is one")
def _():
    B = rig("test_115_berserk_army.py", "\nif __name__")
    T, CFG, m = B["T"], B["CFG"], B["Memory"]()

    def days(a, b, on):
        for d in range(a, b + 1):
            s = B["fort"](d)
            s["others_on_map"]["threats"] = B["_rows"](s) + [dict(B["GOBLIN"])]
            s["civ_alert"] = on(d) if callable(on) else on
            T.note_stood(s, m, CFG)
        return s
    s = days(0, 40, False)
    assert T.stood_long(s, m, CFG)
    s = days(41, 41, True)
    assert not T.stood_long(s, m, CFG) and "threat" in B["hold"](s, m)
    s = days(42, 70, lambda d: d % 3 != 0)
    assert T.stood_long(s, m, CFG)
    s = days(71, 75, False)
    assert not T.stood_long(days(76, 76, True), m, CFG), "calm for days between: a new one"


def cistern():
    F = rig("test_115_firststair_year.py", '\n@lua_test("lua: the cistern')
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    G = L.table_from({"t": 1000, "workers": 7, "depth": 0, "jobs": L.table()})
    E = L.execute(F["WATER"], (LUADIR / "ai-feat-water.lua").read_text(encoding="utf-8"), F["donow"](L, G), G)

    def job(i, **kw):
        j = L.table_from({"id": i, "pond": True, "flags": L.table_from({"do_now": False, "suspend": False}),
                          "pos": L.table_from({"x": 83, "y": 179, "z": 167}), **kw})
        G.jobs[len(G.jobs) + 1] = j
        return j
    return L, E, G, job


@test("an alarm takes the bucket's mark off at once, and once; after it the bucket is first again")
def _():
    L, E, G, job = cistern()
    a = job(1)
    E.FEATURE.ensure()
    assert a.flags.do_now
    G.t, G.alarm = G.t + 10, True
    E.FEATURE.ensure()
    assert not a.flags.do_now, "not after PONDS_EVERY only"
    G.t, G.alarm = G.t + 100, False
    E.FEATURE.ensure()
    assert a.flags.do_now


@test("the pond beside the winter cistern gets no mark: told by the zone the job names, or by the zone it stands in")
def _():
    L, E, G, job = cistern()
    real = L.eval("""function(env) local p = env.GAME.ponds() p[1].id = 7
        env.GAME.ponds = function() return p end
        df = {civzone_type = {Pond = 1, Pen = 2}, building_type = {Civzone = 3, Well = 4}, global = {world = {buildings = {other = {ANY_ZONE = {
            {id = 20, type = 2, x1 = 80, x2 = 90, y1 = 170, y2 = 190, z = 167}, {id = 8, type = 1, x1 = 84, x2 = 84, y1 = 179, y2 = 179, z = 167},
            {id = 7, type = 1, x1 = 83, x2 = 83, y1 = 179, y2 = 179, z = 167}}}}}}}
        dfhack = {job = {getHolder = function(j) return j.holder end}} end""")
    real(E)
    zone = L.eval("function(id, ty, kind) return {id = id, type = ty, getType = function() return kind end} end")
    place = lambda x: L.table_from({"x": x, "y": 179, "z": 167})  # noqa: E731
    ours, beside = job(1), job(2, pos=place(84))
    edge = job(3, pos=place(82))
    named, other = job(4, pos=place(84), holder=zone(7, 1, 3)), job(5, holder=zone(8, 1, 3))
    odd = job(6, holder=zone(99, None, 4))
    E.FEATURE.ensure()
    marked = set()
    for id_ in (1, 2, 3, 4, 5, 6):
        if G.jobs[id_].flags.do_now:
            marked.add(id_)
    wanted = {1, 3, 4, 6}
    assert not beside.flags.do_now and not other.flags.do_now, marked
    assert marked and marked <= wanted and ours.flags.do_now, marked
    assert edge is not None and named is not None and odd is not None


@test("a survey of the caverns kept past its week names the shaft, and says that more may have opened since")
def _():
    M = rig("test_115_mend_caverns.py", '\n@test("(lua) a way opened while')
    env, g, d, report = M["survey"]()
    g.SHAFT = True
    assert "more may have opened" not in report(0).words
    g.HOLE = True
    w = report(20)
    assert w.closed is False and "shaft" in w.words and "20 days ago: more may have opened" in w.words, dict(w)


if __name__ == "__main__":
    sys.exit(finish())
