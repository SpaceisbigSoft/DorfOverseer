"""(0.118e leak) The works bench's leak while the gate stands open. 27 Dec, works_irrigation_leak: VOID at 'drying': the farm
room's gate was shut for its dose, and the one wall tile opened for the leak (the room lies right behind the gate) was not
wet before. The dose is held off till the leak is wet; the wall is opened where the liquid already stands, in the hall too.

    python tests/test_118e_leak_scene.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402

test = make_test(before=need_lua)
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def beside(b, lk):
    return max(b.W.depth(lk.x + dx, lk.y + dy, lk.z) for dx, dy in SIDES)


@test("a dose that is in before the wall is wet no longer shuts the gate: the watcher does, for the leak, and the dose is itself again")
def _():
    b = BB.Bench()
    b.g.env.DOSE = 1                       # (the first drop in the room is its dose: as in the game, before the leak is wet)
    start = b.W.tick
    assert b.stage(kind="irrigation", leak="filling").ok
    f = b.play("irrigation", 40, lambda f: f.leak and f.leak.shut_at)
    out, why = BB.verdict("works_irrigation_leak", b, start)
    assert out == "pass", (why, BB.plain(f))
    assert f.leak.gate == "open" and f.stage == "held" and "liquid got out" in f.why, BB.plain(f)
    assert b.g.wk("irrigation").doses is None and b.g.env.DOSE == 1


@test("no water at any wall in half a day: said, the dose given back, the farm room's gate shut by it as ever")
def _():
    b = BB.Bench()
    dose, start = b.g.env.DOSE, b.W.tick
    b.b.LEAK_FROM = 9
    assert b.stage(kind="irrigation", leak="filling").ok
    f = b.play("irrigation", 40, lambda f: f.no_leak)
    assert f.no_leak and not f.leak and b.g.env.DOSE == dose, BB.plain(f)
    assert BB.verdict("works_irrigation_leak", b, start)[0] == "void"
    b.W.advance(400)
    assert b.b.facts().gate == "closed"


@test("the scene without a leak never touches the dose")
def _():
    b = BB.Bench()
    dose, seen = b.g.env.DOSE, set()
    assert b.stage(kind="irrigation").ok
    b.play("irrigation", 30, lambda f: seen.add(b.g.env.DOSE) or f.stage == "drying")
    assert seen == {dose}, seen


@test("the hall: its wall is opened with the gate open and magma beside it, and the watcher shuts the gate")
def _():
    b, start = BB.hall(leak="filling")
    at = []

    def stop(f):
        if f.leak and not at:
            at.append(beside(b, f.leak))
        return f.leak and f.leak.shut_at
    f = BB.play_hall(b, 60, stop)
    out, why = BB.verdict("works_forge_leak", b, start)
    assert out == "pass" and f.leak.gate == "open" and at[0] > 0, (why, at, BB.plain(f))
    assert f.leak.wet_at - f.leak.at <= 100, BB.plain(f)


if __name__ == "__main__":
    finish()
