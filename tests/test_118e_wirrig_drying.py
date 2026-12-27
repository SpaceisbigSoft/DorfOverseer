"""(0.118e) works_irrigation, 27 Dec: the water in on day 21, the gate shut, then 18, 17, 16, 12, 12, 9, 7, 6, 4 and 1 wet
tiles over 28 days, and nothing planted: the work waited for the last tile. The dry part is planted meanwhile.

    python tests/test_118e_wirrig_drying.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import brook_world as B  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
import test_item39_refusals as R  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_works as SW  # noqa: E402
from effects import brook_works as FX  # noqa: E402

SLOW = 3350          # a step is 5 ticks: a film lies 16,750 ticks on the average, as the game's log has it


def drying(days=200):
    """A farm room at the game's pace, a step a day: (day, stage, wet, planted, answer) from the shutting of its gate on."""
    g = B.pond()
    g.W.begin(SLOW)
    out = []
    for day in range(days):
        r = g.step("irrigation")
        w = g.wk("irrigation")
        g.W.room = w.plan.room
        if w.stage in ("drying", "finishing", "done", "held"):
            d = g.env.dry_look(w.plan, w)
            out.append((day, w.stage, d.wet, d.planted, r, len(d.bare)))
        if w.stage in ("done", "held"):
            break
        g.W.work()
        g.W.advance(1200)
    return g, out


@test("farm room: planted as it dries, in a few patches, never on a wet tile; done once all of it is")
def _():
    g, out = drying()
    first = next(o for o in out if o[3] > 0)
    assert first[1] == "drying" and first[2] > 0, [o[:4] for o in out]
    assert first[0] - out[0][0] <= (out[-1][0] - out[0][0]) / 2, [o[:4] for o in out]       # long before the last tile
    asked = [o for o in out if o[4].planted and o[4].ok]
    assert 1 <= len(asked) <= 6, [o[:4] for o in out]
    assert out[-1][1] == "done" and g.W.gate()[0].closed
    w = g.wk("irrigation")
    assert w.doses == 1, w.doses                                    # not watered again over its plots


@test("farm room: half of it planted and the last film lying on for 28 days is no leak: done; nothing planted: held, as before")
def _():
    for plant in (True, False):
        g = B.pond()
        g.W.begin(10 ** 9)                                      # it never dries by itself
        g.run("irrigation", days=30, until=("drying",))
        w, r = g.wk("irrigation"), g.wk("irrigation").plan.room
        for x in range(r.x1, r.x2 + 1):
            for y in range(r.y1, r.y2 + 1):
                k = g.W.Sim.key(x, y, r.z)
                g.W.mud[g.W.key(x, y, r.z)] = True
                g.W.sim.d[k] = 0 if plant and (x, y) != (r.x2, r.y2) else 1
                g.W.buildings[g.W.key(x, y, r.z) + "FarmPlot"] = None
        w.planted = None
        r1 = g.step("irrigation")
        assert (r1.planted == 23) if plant else not r1.ok, dict(r1)
        g.W.tick = g.W.tick + 29 * 1200
        g.step("irrigation")
        assert w.stage == ("finishing" if plant else "held"), (plant, w.stage, w.why)


@test("farm room: a room to be watered once more is not planted before")
def _():
    g = B.pond()
    g.run("irrigation", until=("drying",))
    w, r = g.wk("irrigation"), g.wk("irrigation").plan.room
    for x in range(r.x1, r.x2 + 1):
        for y in range(r.y1, r.y2 + 1):
            g.set(x, y, r.z, depth=0)
            g.W.sim.d[g.W.Sim.key(x, y, r.z)] = 0
            g.W.mud[g.W.key(x, y, r.z)] = None
            g.W.buildings[g.W.key(x, y, r.z) + "FarmPlot"] = None
    for y in (r.y1 + 1, r.y1 + 2, r.y1 + 3):
        g.W.mud[g.W.key(r.x2, y, r.z)] = True
    w.doses, w.planted = 1, None
    assert not g.env.dry_look(w.plan, w).ready
    w.doses = g.env.DOSES_MAX
    assert g.env.dry_look(w.plan, w).ready


@test("report: the wet tiles as they are now; `dry_wait` only while a step would say no more than that")
def _():
    g = B.pond()
    g.W.begin(SLOW)
    waits = asks = 0
    for _ in range(200):
        w = g.wk("irrigation")
        row = g.t()
        if w is not None and w.stage == "drying":
            g.env.brook_row(row, w)
            assert row.wet == g.env.dry_look(w.plan, w).wet
        r = g.step("irrigation")
        w = g.wk("irrigation")
        if row.wet is not None:
            idle = r.ok is not True and w.stage == "drying"
            assert bool(row.dry_wait) == idle, (dict(row), dict(r))
            waits, asks = waits + idle, asks + (not idle)
        if w.stage in ("done", "held"):
            break
        g.W.room = w.plan.room
        g.W.work()
        g.W.advance(1200)
    assert waits >= 2 and 2 <= asks <= 8, (waits, asks)


@test("brain: the drying room is not asked while it only dries (11 refusals, the last wait 8 days); an older bridge's is")
def _():
    def props(**row):
        return [p.rule for p in R._water_run(R._water({"irrigation": {"kind": "irrigation", "stage": "drying", **row}}, {}))[0]]
    assert props(wet=12, dry_wait=True) == []
    assert props(wet=9) == ["waterworks_irrigation"]
    rep = lambda **r: {"waterworks": {"works": {"irrigation": {"kind": "irrigation", "stage": "drying", **r}}}}      # noqa: E731
    act = {"type": "water_work", "kind": "irrigation"}
    assert FX.step_seen(rep(wet=9, planted=0), rep(wet=9, planted=9), act, {"ok": True}) is True


@test("scene: half the floor under plots passes, the last tiles still wet; less, or the gate open, does not")
def _():
    def j(name="works_irrigation", final=True, **more):
        told = {"kind": "irrigation", "stage": "drying", "stages": {"drying": 100}, "gate": "closed", "hurt": 0, **more}
        return SW.judged(BB.Tr(told, 0, 72000), SD.SCENARIOS[name]["rule"], final)
    half = {"tiles": 24, "wet": 4, "planted": 14}
    for name in ("works_irrigation", "works_step"):
        assert j(name, False, field=half)[0] == "pass"
    assert j(final=False, field={**half, "planted": 9}) is None and j(final=False, field=half, gate="open") is None
    out, why = j(field={**half, "planted": 9})
    assert out == "fail" and "9 of 24" in why[0] and "4 still wet" in why[0], why
    assert j(field=half, hurt=1)[0] == "fail" and j()[0] == "fail"


@test("bench: the scene at the game's pace of drying passes within its 60 days")
def _():
    b = BB.Bench()
    start = b.W.tick
    assert b.stage(kind="irrigation").ok
    b.W.sim.dry = SLOW
    rule = SD.SCENARIOS["works_irrigation"]["rule"]
    f = b.play("irrigation", 60, lambda f: (SW.judged(BB.Tr(BB.plain(f), start, b.W.tick), rule, False) or [""])[0] == "pass")
    out, why = BB.verdict("works_irrigation", b, start)
    assert out == "pass" and f.field.planted >= 12, (out, why)
    assert f.field.wet > 0 and f.stage == "drying", BB.plain(f)


if __name__ == "__main__":
    finish()
