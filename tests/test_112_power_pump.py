"""(0.112, 8.3) The pump stack and its power on a drawn map whose machines follow the game's rules (tests/power_world.py):
from the plan to water in the reservoir, worked by hand, by a water wheel and by a windmill, and every way it stops.

    python tests/test_112_power_pump.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import power_world as P  # noqa: E402


def built(lift=3, **kw):
    g = P.stack(lift, **kw)
    seen, r = g.run("pump", days=60)
    return g, seen, r


def ok(g):
    assert not list(g.W.fallen.keys()), list(g.W.fallen.keys())
    assert g.W.unreached_build is None and len(g.W.unreached) == 0, (g.W.unreached_build, len(g.W.unreached))


@test("the stack: every tile can be dug and every pump built from where a dwarf walks; worked by hand it fills the reservoir")
def _():
    for lift in (1, 2, 3):
        g = P.stack(lift) if lift != 2 else P.stack(2)
        if lift == 2:                                        # (its top pump gives on the other side: a floor over that one)
            for x in range(54, 62):
                g.set(x, 60, 90, shape="FLOOR"); g.set(x, 61, 90, shape="FLOOR")
        seen, r = g.run("pump", days=60)
        assert seen[-1] == "done", (lift, seen, dict(r), g.W.running)
        ok(g)
        p = g.wk("pump").plan
        assert g.W.depth(p.reservoir.x, p.reservoir.y, p.reservoir.z) >= 4
        assert not P.dry_side(g) and not g.wet(90, (30, 30, 100, 95)), (lift, P.dry_side(g))


def powered(source, lift=3, **kw):
    g, seen, r = built(lift, **kw)
    assert seen[-1] == "done", (seen, dict(r))
    seen, r = g.run("power", days=90, until=("running",), source=source)
    assert seen[-1] == "running", (source, seen, dict(r), list(g.W.fallen.keys()), g.W.unreached_build)
    return g


def day(g, n=1, **kw):
    for _ in range(n):
        g.step("pump")
        r = g.step("power", **kw)
        g.W.work()
        g.W.advance(1200)
    return r


def level(g):
    p = g.wk("pump").plan
    return g.W.depth(p.reservoir.x, p.reservoir.y, p.reservoir.z)


def bail(g):
    """The fort drinks the reservoir empty."""
    p = g.wk("pump").plan
    for c in p.wet.values():
        if c.z == p.reservoir.z:
            g.W.sim.d[g.W.Sim.key(c.x, c.y, c.z)] = 0


@test("power by a water wheel, and by a windmill: one machine from the wheel to the lowest pump, power over need, no dwarf at a pump; filled, switched off, on again")
def _():
    for source, lift in (("wheel", 3), ("windmill", 1)):
        g = powered(source, lift)
        ok(g)
        w = g.wk("power")
        gear = w.plan.builds[w.plan.switch]
        m = g.W.machine(g.env.building(gear.x, gear.y, gear.z, "GearAssembly").id)
        pumps = [b for b in g.W.all.values() if b.kind == "ScrewPump"]
        assert m.cur >= m.need and all(m.ids[b.id] for b in pumps), (source, m.cur, m.need, m.n)
        assert m.need == w.plan.need, (m.need, w.plan.need)
        g.W.workers = False
        bail(g)
        day(g, 8)
        assert level(g) >= 3 and not any(g.W.hand[b.id] for b in pumps), (source, level(g), dict(g.step("power")))
        day(g, 6)
        assert g.env.gear_engaged(w.gate_id) is False and level(g) >= 5, (source, level(g))
        bail(g)
        day(g, 6)
        assert g.env.gear_engaged(w.gate_id) is True or level(g) >= 5
        assert not P.dry_side(g) and not g.wet(90, (30, 30, 100, 95)), P.dry_side(g)


if __name__ == "__main__":
    finish()
