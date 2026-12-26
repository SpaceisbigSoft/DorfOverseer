"""(0.111) The scenes `thief` and `vampire` of the bench: a thief who runs once seen, and verdicts about him alone.

    python tests/test_111_lurkers_bench.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
import test_110_gauntlet_long as G  # noqa: E402
import test_110_gauntlet_lua as L  # noqa: E402
import scenario_defs as SD  # noqa: E402

HIM, INOD, WREN = 19708, 16788, 18834


def row(**kw):
    return dict({"id": HIM, "found": True, "dead": False, "active": True, "hidden": False, "reach": True, "citizen": False}, **kw)


def run(name, day, who, told=None, **more):
    return G.judged(name, day, told or {}, units=[who["id"]], staged=[who], **more)[1]


@test("lua: seen, the staged snatcher has two days, then he goes as DF's own would (0.110: 99,999 ticks); unseen he stays")
def _():
    g = L.Game()
    r = g.ask("thief", kind="snatcher")
    u = g.W.units[r["units"][0]]
    g.W.env.dfhack.units.isHidden = g.lua.eval("function(u) return u.flags1.hidden_in_ambush == true end")
    u.animal = g.to({"leave_countdown": 99999})
    g.W.run(5000)
    t = g.told()["thief"]
    assert "seen_at" not in t and u.animal.leave_countdown == 99999, t
    u.flags1.hidden_in_ambush = False
    g.W.run(100)
    t = g.told()["thief"]
    assert t["leaves_at"] - t["seen_at"] == 2400 and u.animal.leave_countdown == 2400 and u.flags1.forest is not True, t
    g.W.run(2500)
    assert u.animal.leave_countdown == 0 and u.flags1.forest is True and "error" not in g.told(), g.told()


@test("thief: told to run and still here: a fail that says so; never seen and never in: void; gone: pass; a child gone with him: fail")
def _():
    last = SD.SCENARIOS["thief"]["days"]
    got = run("thief", last, row(), {"thief": {"moved": 150, "leaves_at": 4800}})
    assert got[0] == "fail" and "8 days after he was told to run" in got[1][0], got
    assert run("thief", last, row(hidden=True), {"thief": {"moved": 150}})[0] == "void"
    assert run("thief", last, row(hidden=True), {"thief": {"moved": 150, "in_at": 4000}})[0] == "fail"
    assert run("thief", 5, row(active=False), {"thief": {"moved": 150}})[0] == "pass"


@test("thief: a madman killed by an agitated wren is not the snatcher's doing (the second run's fail); killed by him, or by nobody knows whom: a fail")
def _():
    class T:
        def __init__(self, killer):
            self.deaths, self.staged, self.expected, self.soldiers = [{"id": 16965, "killer_id": killer, "staged": False, "soldier": False}], [HIM], set(), set()
    rule = SD.SCENARIOS["thief"]["rule"]
    assert SD._deaths(T(WREN), rule) is None
    assert SD._deaths(T(HIM), rule) and SD._deaths(T(None), rule) and SD._deaths(T(-1), rule)
    assert SD._deaths(T(WREN), SD.SCENARIOS["surface_fire"]["rule"]), "every other scene counts them all"


@test("vampire: three days behind a built wall is a pass before the end; walking on, sent away in vain: a fail that says so")
def _():
    last = SD.SCENARIOS["vampire"]["days"]
    assert last == 20
    v = row(id=INOD, citizen=True)
    assert run("vampire", 2, dict(v, reach=False)) is None
    assert run("vampire", 5, dict(v, reach=False)) is None, "(0.115) the wall was not read"
    got = run("vampire", 5, dict(v, reach=False, walled=True))
    assert got[0] == "pass" and "built wall" in got[1][0], got
    got = run("vampire", last, dict(v, citizen=False))
    assert got[0] == "fail" and "never left" in got[1][0], got
    assert run("vampire", 3, dict(v, citizen=False, active=False))[0] == "pass"


if __name__ == "__main__":
    finish()
