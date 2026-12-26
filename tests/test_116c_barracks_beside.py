"""(0.116c barracks) Who lies BESIDE a gate's bridge kept it down till the enemy was within 12 tiles of it (a pull takes some 100
ticks and more); who lies ON the second line's bridge kept that down with the enemy at it, for as long as he lay there.

    python tests/test_116c_barracks_beside.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402


def rig(name, stop):
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


L = rig("test_116b_gates_lying.py", '\n@test("the nearest floor')
I = rig("test_116b_gates_lying.py", '\n@test("the refuge\'s bridge: out cold')
LUA, t, world, goblin, look, up = L["LUA"], L["t"], L["world"], L["goblin"], L["look"], L["up"]
unit = L["L"]["unit"]


def beside(G, cold=0, ground=False, path=(), job=None, own=True):
    u = unit(G, 107, 149, 171, path=path, own=own)
    u.flags1.on_ground = ground
    u.counters = t({"unconscious": cold})
    u.job = t({"current_job": t({"job_type": job, "completion_timer": 300}) if job else None})
    return u


def shut_at(off, **kw):
    """Is the gate up after one look, an enemy `off` tiles past the opening (5 more from the bridge)?"""
    E, G, W = world()
    u = beside(G, **kw)
    goblin(G, off)
    look(E, W)
    assert u.pos.x == 107, "nobody beside it is moved"
    return up(G)


@test("an enemy 20 tiles from the bridge: one out cold, asleep or down beside it holds it open no more")
def _():
    assert shut_at(15, cold=50, ground=True) and shut_at(15, cold=50, job="Sleep") and shut_at(15, ground=True)


@test("...one on his feet there, or down and on his way somewhere, still does till the enemy is within 12, as before")
def _():
    away = [(106, 149, 171), (105, 149, 171)]
    assert not shut_at(15) and not shut_at(15, ground=True, path=away)
    assert shut_at(5) and shut_at(5, cold=50)


@test("a lowering waits for him all the same; ON the bridge he holds it as ever; the switch off: as before")
def _():
    E, G, W = world()
    u, b = beside(G, cold=50), G.blds[9]
    assert E.bridge_hold(b, True) is False and E.bridge_hold(b, False)[0] is True
    u.pos.x = 108
    assert E.bridge_hold(b, True)[0] is True
    u.pos.x = 107
    W.feat.SWITCH.lying = False
    assert E.bridge_hold(b, True)[0] is True


@test("the second line's bridge: who lies on it is set down behind the line on the fort's ground; never before it, nor off the gates' map")
def _():
    def run(front, inside=range(1, 20), home=3):
        N = I["inner"]()
        N.floor(1, 19, 10, 10, 5, 3)
        I["LUA"].eval("""function(N, inside) local G = N.S.reqscript('ai-gates')
            G.key = function(x, y, z) return x end
            G.GATES = {inside = inside} end""")(N, I["t"]({x: True for x in inside}))
        u = N.unit(10, 10, 5, 50)
        n = N.S.line(I["t"](I["BR"]), I["t"]({f"{x},10,5": True for x in front}), home)
        return n, u.pos.x, len(N.notes)
    assert run(range(1, 10)) == (1, 12, 1) and run(range(11, 20)) == (1, 8, 1)
    assert run(range(1, 10), inside=range(1, 13), home=3)[1] == 12
    assert run(range(1, 20))[:2] == (0, 10) and run(range(1, 10), inside=range(1, 11))[:2] == (0, 10)
    assert run(range(1, 10), home=None)[:2] == (0, 10)


@test("the watcher asks for it once the line is to go up, with the ground before it, and the bridge goes up at that look")
def _():
    from defence_world import World
    w = World()
    w.build("line")
    b = next(b for b in w.W.bld.values() if b.n == "bridge")
    w.W.strict = True
    w.W.move(14, b.x, b.y, b.z)
    calls = w.lua.eval("""function(W) local C = {n = 0}
        W.WK.GAME.lying = function() return {line = function(b, front, home) C.n, C.home = C.n + 1, home
            for _ in pairs(front) do C.front = true end
            if C.on then W.move(14, 36, 50, 90) return 1 end return 0 end} end
        return C end""")(w.W)
    w.W.WK.look()
    assert calls.n == 0 and not b.up, "no danger: nobody is touched"
    w.W.gates[50] = "shut"
    w.W.foe(5, 50, 100)
    w.W.WK.look()
    assert not b.up and calls.n >= 1 and calls.front and calls.home, "he lies there"
    calls.on = True
    w.W.WK.look()
    assert b.up is True


if __name__ == "__main__":
    raise SystemExit(finish())
