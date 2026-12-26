"""(0.114, the review's mends) The stair beside a tree and the marked trees: what is taken back, held and watched.

    python tests/test_114_mend_water.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

_ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_stair.py"), "__name__": "rig114s"}
_src = (ROOT / "tests" / "test_114_treefall_stair.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("@test(")], "rig114s", "exec"), _ns)
rig, stands, t = _ns["rig"], _ns["stands"], _ns["t"]
beast = _ns["_ns"]["_ns"]["beast"]


@test("lua: the top step stands and an enemy comes: nothing is held, nothing told")
def _():
    E, G, F, S, u, laid, here, home = rig()
    assert S.build(t({"unit_id": 1})).ok
    for z, shape in ((170, "STAIR_UP"), (171, "STAIR_UPDOWN"), (172, "STAIR_DOWN")):
        stands(G, here, (61, 60, z), shape)
        G.advance(200)
    assert len(laid) == 3 and S.report().list[1].at == 2
    beast(G, 80, y=60, z=171, great=False)
    G.advance(200)
    assert S.report().n == 1
    assert not S.report().list[1].held
    assert "tree_stair_held" not in [x.kind for x in F.section().log.values()]


@test("lua: something else stands where the step was to be: it is not taken down, near an enemy or at the end")
def _():
    for how in ("enemy", "dead"):
        E, G, F, S, u, laid, here, home = rig()
        assert S.build(t({"unit_id": 1})).ok
        here[(61, 60, 170)] = t({"id": 99, "getType": lambda _b: "Bridge"})
        if how == "enemy":
            beast(G, 80, y=60, z=171, great=False)
        else:
            E.dfhack.units.isDead = lambda _u: True
        G.advance(200)
        assert (61, 60, 170) in here, how


@test("lua: the first look fails: the stair is still begun and told, and looked at again")
def _():
    E, G, F, S, u, laid, here, home = rig()
    real, n = F.read_dangers, []

    def broken(*a):
        n.append(1)
        raise RuntimeError("boom")
    # (tree_case reads the dangers too: broken only once the step is ordered)
    E._B.quickfort_apply = (lambda was: lambda *a: (setattr(F, "read_dangers", broken), was(*a))[1])(E._B.quickfort_apply)
    assert S.build(t({"unit_id": 1})).ok and n
    F.read_dangers = real
    stands(G, here, (61, 60, 170), "STAIR_UP")
    G.advance(300)
    assert [x[0] for x in laid][:2] == ["Cu", "Cx"], laid


@test("lua: marked trees: a first look that fails is not the last")
def _():
    E, G, F, S, u, laid, here, home = rig()
    E.FELL_TIMER.id = None
    real, n = E.fell_look, []

    def broken():
        n.append(1)
        raise RuntimeError("boom")
    E.fell_look = broken
    E.fell_watch()
    assert n == [1] and E.FELL_TIMER.id is not None
    E.fell_look = lambda: n.append(2)
    G.advance(300)
    assert 2 in n
    E.fell_look = real


if __name__ == "__main__":
    finish()
