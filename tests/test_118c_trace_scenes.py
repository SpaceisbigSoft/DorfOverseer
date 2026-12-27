"""(0.118c, trace) The scenes of the ninth game traced whole: a forge's room nobody can walk to, and a fort with no mechanism to spare.

    python tests/test_118c_trace_scenes.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
sys.argv = sys.argv[:1]
import harness  # noqa: E402
_real = harness.test
harness.test = lambda *_a, **_k: (lambda fn: fn)        # (their names, not their tests)
try:
    import brook_world as B  # noqa: E402
    import test_111_brook_bench as BB  # noqa: E402
    import test_111_cavern_hurry as CH  # noqa: E402
finally:
    harness.test = _real


def small_fort(floor):
    """The drawn fort with these tiles alone dug on its lowest level (the rig's hall is 27 by 21: no fort's lowest level is)."""
    b = BB.Bench()
    x1, y1, x2, y2 = B.HALL
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            b.g.set(x, y, 90, shape="FLOOR" if (x, y) in floor else "WALL")
    b.g.W.citizens = b.g.rows([dict(x=56, y=50, z=90)] * 3)
    b.W.magma_world()
    b.g.W.begin(60)
    return b


CORRIDORS = {(x, 50) for x in range(50, 62)} | {(56, y) for y in range(44, 57)}
HALL = {(x, y) for x in range(54, 59) for y in range(48, 53)}


def reached(b, p, start=(56, 50, 90)):
    """The plan's tiles a dwarf can walk to once all of it is dug."""
    dug = {(c.x, c.y, c.z): c.text for c in p.dig.values()}
    shape = {"j": "STAIR_DOWN", "u": "STAIR_UP", "i": "STAIR_UPDOWN", "h": "EMPTY", "d": "FLOOR"}

    def at(x, y, z):
        return shape[dug[x, y, z]] if (x, y, z) in dug else b.g.env.T(x, y, z).shape
    seen, todo = {start}, [start]
    while todo:
        x, y, z = todo.pop()
        near = [(x + i, y + j, z) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        near += [(x, y, z - 1)] if at(x, y, z) in ("STAIR_DOWN", "STAIR_UPDOWN") else []
        near += [(x, y, z + 1)] if at(x, y, z) in ("STAIR_UP", "STAIR_UPDOWN") else []
        for q in near:
            if q not in seen and at(*q) not in ("WALL", "EMPTY") and not b.g.env.T(*q).liquid:
                seen.add(q)
                todo.append(q)
    return seen


@test("works_magma: the forge's room is joined to a fort whose lowest level is two corridors or one small hall, and the scene passes there")
def _():
    for floor in (CORRIDORS, HALL):
        b = small_fort(floor)
        start = b.W.tick
        r = b.stage(kind="magma", leak="after")
        assert r.ok, dict(r)
        p = b.g.wk("magma:MagmaForge").plan
        got = reached(b, p)
        for what, c in (("lever", p.lever), ("hatch", p.builds[1]), ("forge", p.finish[1]), ("gate", p.gate)):
            assert (c.x, c.y, c.z) in got, (what, c.x, c.y, c.z)
        for _day in range(60):                      # (the rig's play() knows a farm room's wetting alone)
            b.g.step("magma")
            for v in list(b.W.buildings.values()):
                v.built = True
            b.W.advance(1200)
            f = b.b.facts()
            if f.leak and f.leak.shut_at:
                break
        out, why = BB.verdict("works_magma", b, start)
        assert out == "pass", (why, BB.plain(f))


@test("the plan of a one-pit forge: a stair that comes up in rock near the fort's middle gets a tunnel, or the place is refused")
def _():
    b = small_fort({(56, 50), (56, 51)})
    m = b.g.t(x=54, y=46, z=87)
    for i in range(4):
        for j in range(4):
            b.g.set(51 + i, 45 + j, 87, shape="FLOOR", depth=7, magma=True)
    b.g.W.survey = b.g.t(bodies=b.g.rows([]), waters=b.g.rows([]), magma=b.g.t(top_nearest=m))
    r = b.g.env.step("magma", b.g.t(dry_run=True))
    assert not r.ok or {(r.plan.lever.x, r.plan.lever.y, r.plan.lever.z), (r.plan.gate.x, r.plan.gate.y, r.plan.gate.z)} <= reached(b, r.plan), dict(r)


def rig(what, stage, **free):
    s = CH.Scene()
    s.lua.execute("""local G, W, what, stage, env_outside = ...
      W.free, W.laid = {TRAPPARTS = 0, CAGE = 0}, {}
      G.stage_of = function(w) assert(w == what) return stage end
      G.free_of = function(k) return W.free[k] end
      env_outside()
      G.lay = function(k) W.free[k] = W.free[k] + 1; W.laid[k] = (W.laid[k] or 0) + 1 return 1 end""", s.E.GAME, s.W, what, stage,
                  s.lua.eval("function(e) return function() for _, k in ipairs({'bait', 'ambush'}) do e.OUTSIDE[k] = function(o) return o end end end end")(s.E))
    for k, v in free.items():
        s.W.free[k] = v
    s.E.LAID = s.lua.table_from({})
    return s


@test("hurry: the parts a work waits for are laid down at the step that wants them, topped up as others take them, forty at most")
def _():
    s = rig("ambush", "link", TRAPPARTS=1)
    assert s.do("ambush", dry=True).laid is None and s.W.laid.TRAPPARTS is None
    assert s.do("ambush").laid == 3 and s.do("ambush").laid is None
    for _i in range(20):
        s.W.free.TRAPPARTS = 0                      # (the siege lane takes each as it is made)
        s.do("ambush")
    assert s.W.laid.TRAPPARTS == 40
    s = rig("bait", "cages", TRAPPARTS=3, CHAIN=0)
    assert s.do("bait").laid == 4 and s.W.laid.CAGE == 3 and s.W.laid.CHAIN == 1
    s = rig("ambush", "pit")
    assert s.do("ambush").laid is None


@test("the works' bench lays more mechanisms than fort B's gates, wells and siege lane take before a work's lever and link")
def _():
    b = BB.Bench()
    assert b.stage(kind="irrigation").ok
    assert sum(1 for t in b.W.made.values() if t == 2) >= 3 + 19


if __name__ == "__main__":
    finish()
