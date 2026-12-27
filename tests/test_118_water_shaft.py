"""(0.118 water) The cavern wells' watcher: people it could not read are not absent; a rescue stair without its hatch is a way
round the shaft's gate, so the gallery's door is shut; a refused hatch asked again.
    python tests/test_118_water_shaft.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_make, harness.make_test = harness.make_test, (lambda **k: (lambda name: (lambda f: f)))
_finish, harness.finish = harness.finish, (lambda *a, **k: None)
import test_r47_wellsafe as S  # noqa: E402
harness.test, harness.make_test, harness.finish = _test, _make, _finish
from harness import finish, test  # noqa: E402

L, WS, B, W = S.LUA, S.WS, S.B, S.W
T = L.table_from


@test("who is in the shaft could not be read: a held dig is not let go; read again and clear, it is")
def _():
    S._reset()
    S.add_project(S.well_rec(7, phase="dig"))
    L.execute("""JOBS = {{id = 41, x = 70, y = 58, z = 66, suspended = false}}
                 WS.JOBS_FN = function() return JOBS end
                 WS.SUSPEND_FN = function(row, on) row.suspended = on; return true end
                 REAL_ALL = WS.everybody""")
    S.cits({"id": 2, "name": "Uzol", "x": 70, "y": 58, "z": 65})
    assert WS.watch_once().suspended == 1
    S.cits()
    L.execute("WS.everybody = function() return nil end")
    try:
        assert WS.watch_once().released == 0 and L.eval("JOBS[1].suspended") is True
    finally:
        L.execute("WS.everybody = REAL_ALL")
    assert WS.watch_once().released == 1


@test("a gallery's door is left to the shaft's gate; with a rescue stair dug and no hatch on it, the seal shuts it")
def _():
    S._reset()
    L.execute(S.GAME_FAKE)
    try:
        L.execute("df.building_type.Door = 6; df.building_type[6] = 'Door'")
        rec = S.well_rec(9, phase="done", fort_door=T({"x": 72, "y": 61, "z": 70, "kind": "door"}),
                         shaft_gate=T({"lever": T({"x": 72, "y": 60, "z": 70})}))
        S.add_project(rec)
        for z in range(63, 71):
            W.set(70, 58, z, T({"shape": "EMPTY"}))
        L.execute("LEV = MKS(72, 60, 70, 8, true, 3); HAT = MKS(70, 58, 63, 7, true); LINKS[HAT.id] = {LEV.id}")
        o = T({"x": 72, "y": 61, "z": 70})
        assert WS.door_seal_skip(o)
        data, p = S.project(9)
        p.rescue = T({"cells": T([T({"x": 74, "y": 58, "z": 63})])})
        B.save_projects(data)
        assert WS.door_seal_skip(o), "not dug yet"
        W.set(74, 58, 63, T({"shape": "STAIR_DOWN"}))
        assert WS.door_seal_skip(o) is None
        L.execute("RH = MKS(74, 58, 63, 7, true); RH.door_flags.forbidden = true")
        assert WS.door_seal_skip(o)
    finally:
        L.execute(S.GAME_CLEAN)


@test("the rescue stair's hatch refused three times: asked again a week later, not left open for good")
def _():
    S._reset()
    W.set(74, 58, 63, T({"shape": "STAIR_DOWN"}))
    now = WS.now_tick()
    p = S.well_rec(9, phase="done", rescue=T({"cells": T([T({"x": 74, "y": 58, "z": 63})]),
                                              "hatch": T({"x": 74, "y": 58, "z": 63, "fails": 3, "tried": now})}))
    q = T(p)
    assert WS.rescue_close_due(q, T([])) is None
    q.rescue.hatch.tried = now - 8 * 1200
    r = WS.rescue_close_due(q, T([]))
    assert (r[0] if isinstance(r, tuple) else r) == "hatch", r


if __name__ == "__main__":
    finish()
