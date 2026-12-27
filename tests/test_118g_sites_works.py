"""(0.118, g9 sites) The place works_step, works_power and works_moat looks for: none was found on fort B in the ninth game or the night after it, and no
refusal said how far it had looked.

    python tests/test_118g_sites_works.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import test_111_brook_bench as BB  # noqa: E402
import test_112_power_bench as PB  # noqa: E402


def folk(b, *at):
    b.W.citizens = b.g.rows([dict(x=x, y=y, z=z) for x, y, z in at])


@test("works_step: one dwarf up on the ground: the pool goes beside a lower level, its room round the corner from the pressed water")
def _():
    b = BB.Bench()
    folk(b, (56, 50, 90), (57, 50, 90), (56, 52, 100))
    start = b.W.tick
    r = b.stage(kind="irrigation", high=3, pressure_step=True)
    assert r.ok and r.spot.z == 89, dict(r)
    p = b.g.wk("irrigation").plan
    assert p.corner and p.room.z == 89, BB.plain(p.room)
    f = b.play("irrigation", 60, lambda f: f.stage == "done" and f.gate == "closed", pressure_step=True)
    out, why = BB.verdict("works_step", b, start)
    assert f.stage == "done" and out == "pass", why


@test("the band is the bench's own: a step asked without it plans by the fort's own dwarves again")
def _():
    b = BB.Bench()
    folk(b, (56, 50, 90), (57, 50, 90), (56, 52, 100))
    assert b.stage(True, kind="irrigation", high=3, pressure_step=True).ok
    r = b.g.step("irrigation", dry_run=True)
    assert not r.ok and b.g.env.BROOK.band is None, dict(r)


@test("a refusal says how many places were looked at, on which levels, and whether the time ran out")
def _():
    b = BB.Bench()
    b.g.lua.execute("local env = ...; local old = env.T; env.T = function(x, y, z) local t = old(x, y, z); if z < 90 then t.aquifer = true end return t end", b.g.env)
    r = b.stage(True, kind="irrigation")
    assert r.rejected and "no whole rock for a pool near the fort (" in r.error and "levels 90-90" in r.error and "time" not in r.error, dict(r)
    b.b.SECONDS = 0
    r = b.stage(True, kind="irrigation")
    assert r.rejected and "the time ran out" in r.error, dict(r)


@test("the search broken off by an error leaves the map's reader as it was")
def _():
    b = BB.Bench()
    same = b.g.lua.execute("local env = ...; local t = env.T; return function() return rawequal(env.T, t) end", b.g.env)
    b.g.env.IRR_REACH = None
    r = b.stage(True, kind="irrigation")
    assert r.rejected and "the search broke" in r.error and same(), dict(r)


@test("works_power: over the lowest level lies another hall: the stack goes under a higher level, with rock up to the ground over its shaft")
def _():
    b = PB.bench(narrow=True)
    for x in range(20, 95):                          # a wide hall three levels up: no shaft from level 90 comes through it
        for y in range(16, 85):
            b.g.set(x, y, 93, shape="FLOOR")
    for x in range(44, 71):                          # the fort's other level, seven up, rock over it
        for y in range(40, 61):
            if y in (50, 44) or x in (47, 57, 67):
                b.g.set(x, y, 97, shape="FLOOR")
    folk(b, (57, 50, 90), (57, 50, 97))
    r = b.stage(True, kind="pump", high=1, power=True)
    assert r.ok and r.spot.z == 95, dict(r)
    folk(b, (57, 50, 90))
    r = b.stage(True, kind="pump", high=1, power=True)
    assert r.rejected and "over none of" in r.error and "solid rock up to open ground" in r.error, dict(r)


@test("works_moat: a sapling on the pool's bank refuses no place; pools between the first pattern's tiles are found")
def _():
    b = BB.Bench("moat")
    seen = b.g.lua.execute("""local env = ...; env.W.sap = 0
        local old = env.T
        env.T = function(x, y, z) local t = old(x, y, z)
            if z == 100 and t.shape == 'FLOOR' and t.outside and y > 58 and (x % 9 == 0 or y % 9 == 0) then t.shape = 'SAPLING' end return t end""", b.g.env)
    r = b.stage(True, kind="moat")
    assert r.ok, (seen, dict(r))


@test("works_moat: a gate whose trench can't be dug is named with what is in the way, no pool is looked for")
def _():
    b = BB.Bench("moat")
    b.g.lua.execute("""local env = ...; local old = env.T
        env.T = function(x, y, z) local t = old(x, y, z); if y == 54 and z == 100 and x == 50 then t.building = true end return t end""", b.g.env)
    r = b.stage(True, kind="moat")
    assert r.rejected and "no gate of this fort has room for a moat's trench" in r.error and "x50 y54 z100 is FLOOR with a building over WALL" in r.error, dict(r)

if __name__ == "__main__":
    finish()
