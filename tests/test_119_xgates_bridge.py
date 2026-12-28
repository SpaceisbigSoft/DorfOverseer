"""(0.119 cross-check gates) The joined mends of 28 Dec against each other.

- the bridge that waits for one of ours goes up behind him, from any distance: the 10-tick asking ended as he stepped ON it;
- an army's first three at the gate with the rest right behind them, or a door-breaker: no such wait;
- a dwarf's pull taken off for one of ours is not the end of it;
- the gate's guard stands on no tile beside its bridge (one there keeps it from coming down for those shut out);
- a well's door let go for somebody shut in beyond it is looked at every 100 ticks for a danger, not every 600.

    python tests/test_119_xgates_bridge.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_saved = harness.test, harness.finish
harness.test, harness.finish = (lambda name: (lambda f: f)), (lambda *a, **k: None)
import test_110_beasts_seal as BS  # noqa: E402
harness.test, harness.finish = _saved
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_src = (ROOT / "tests" / "test_119_nbridge_gate.py").read_text(encoding="utf-8")
N = {"__file__": str(ROOT / "tests" / "test_119_nbridge_gate.py"), "__name__": "rig"}
exec(compile(_src[:_src.index('\n@test("one of ours eight')], "rig", "exec"), N)
LUA, unit, world, go, walk_in, foe, play = (N[k] for k in ("LUA", "unit", "world", "go", "walk_in", "foe", "play"))


@test("one of ours two to eight steps off, the enemy at twelve: up at once behind him, with no look of the watcher's")
def _():
    for steps in range(2, 9):
        E, G, W = world()
        x, path = walk_in(steps)
        unit(G, x, 149, 171, path=path)
        foe(G, 96)
        at = play(E, W, G)
        assert at is not None and at <= 100, (steps, at)
        go(W, 150)
        assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised, steps


@test("an army's first at the gate and the rest behind them, one that breaks doors, or a cat on the way in: it goes up at once; three alone: it waits")
def _():
    def case(foes, breaker=0, cat=False):
        E, G, W = world()
        x, path = walk_in(6)
        unit(G, x, 149, 171, path=path)
        for f in foes:
            foe(G, f)
        E.df.creature_raw = LUA.eval("function(n) return {find = function() return {caste = {[0] = {misc = {buildingdestroyer = n}}}} end} end")(breaker)
        for i in range(1, len(G.units) + 1):
            G.units[i].race, G.units[i].caste = 1, 0
        if cat:
            E.dfhack.units.isAnimal = LUA.eval("function() return true end")
        return play(E, W, G)
    assert case([97, 97, 97]) > 20
    assert case([97, 85, 84, 80]) == 0, "three more within 32 tiles"
    assert case([97, 60, 59, 58]) > 20, "the rest far off"
    assert case([97], breaker=2) == 0
    assert case([97], cat=True) == 0, "a cat on its way in"


@test("a dwarf's pull taken off for one of ours ahead of the enemy: the bridge goes up all the same, by itself")
def _():
    E, G, W = world()
    E.GATES.armed = True
    W.feat.set_now = LUA.eval("""function(E) return function(G, e, close)
        E.GATES.pull_now = true E.set_entrance(e, close) E.GATES.pull_now = nil end end""")(E)
    E.dfhack.units.isGreatDanger = LUA.eval("function() return false end")
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    x, path = walk_in(8)
    unit(G, x, 149, 171, path=path)
    foe(G, 96)
    go(W, 12)
    assert len(W.lever.jobs) == 0, "taken off"
    go(W, 260)
    assert G.blds[9].gate_flags.raised and list(W.dead.values()) == []


@test("the guard stands beside no bridge; with no other room he does")
def _():
    src = (ROOT / "lua" / "ai-society-animals.lua").read_text(encoding="utf-8")
    part = re.search(r"(?ms)^GUARD_NAME = .*?^function guard_gate\(.*?^end$", src).group(0)
    ok, got = LUA.execute(N["GUARD"], part)()
    xs = [p.x for p in got.values()]
    assert ok is True and xs and min(xs) > 143, sorted(xs)
    narrow = N["GUARD"].replace("p.x <= 148", "p.x <= 143").replace("return p.z == 163 and p.x >= 144", "return false and p.x >= 144")
    ok, got = LUA.execute(narrow, part)()
    assert ok is True and {p.x for p in got.values()} == {143}


@test("a well's door let go for somebody beyond it: a danger near, and the full seal runs within 100 ticks")
def _():
    w = BS.World()
    w.lua.execute("""local F, G = ...
        local was = F.reqscript
        NEAR, LOCKED, TH = false, false, was('ai-threats')
        TH.SEAL_WATCH = {full = 5}
        F.reqscript = function(n)
            if n == 'ai-well-safety' then return {work_in_danger = function() end, door_danger = function() return NEAR end,
                building_on = function(x, y, z) return x == 15 and y == 22 and z == 5 and {built = true, locked = LOCKED} or nil end} end
            if n == 'ai-builder' then return {watch_projects = function() return {list = {}} end, load_projects = function() return {list = {}} end} end
            return was(n) end
        local d = F.load_state()
        d.let['15,22,5'] = G.t
        was('ai-util').site_put(F.KEY, d)""", w.F, w.G)
    g = w.lua.globals()

    def beat(near, locked=False, on=100):
        g.TH.SEAL_WATCH.full, g.NEAR, g.LOCKED = 5, near, locked
        w.G.t += on
        w.F.beat()
        return g.TH.SEAL_WATCH.full is None
    assert beat(False) is False
    assert beat(True) is True
    assert beat(True, locked=True) is False
    assert beat(True, on=1200) is False, "its day is over: the seal's own look"


finish()
