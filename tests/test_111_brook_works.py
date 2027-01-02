"""(0.111, 8.2) The farm room and the moat on drawn maps with running water (tests/brook_world.py), and the brain's side.

    python tests/test_111_brook_works.py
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
import planner_water as PW  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
from effects import brook_works as FX  # noqa: E402

DONE = ["planned", "digging", "building", "linking", "filling", "drying", "finishing", "done"]


def fort_ever_wet(g, kind, days, **kw):
    """Runs the work; the most tiles of the hall's floor that were ever wet."""
    most = 0
    for _ in range(days):
        g.step(kind, **kw)
        w = g.wk(kind)
        if w is None or w.stage in ("done", "retired"):
            break
        g.W.room = w.plan.room
        g.W.work()
        for _ in range(24):
            g.W.advance(50)
            most = max(most, len(g.wet(90, B.HALL)))
    return most


@test("farm room: from a pond in the rock to plots on mud; its gate open for a few hundred ticks, the hall dry all along")
def _():
    g = B.pond()
    seen, r = g.run("irrigation", days=90)
    assert seen == DONE and r.muddy == 24, (seen, dict(r))
    w = g.wk("irrigation")
    assert w.doses == 1 and w.dose.wet >= 1 and w.shut_seen.after <= 200, dict(w)
    assert g.W.gate()[0].closed and 100 <= g.W.open_ticks <= 600, g.W.open_ticks
    # without the watcher the gate stands open until the brain's next step, a day later
    old = B.pond()
    old.run("irrigation", days=90, watch=False)
    assert old.W.open_ticks > 900, old.W.open_ticks


@test("pressure: a pond that stands three levels high is refused, as a fact of the map; as before it floods the hall")
def _():
    g = B.pond(3)
    r = g.step("irrigation")
    assert r.rejected and r.permanent and "2 level(s) higher and pushes it" in r.error, dict(r)
    assert not list(g.W.digs.values())
    assert fort_ever_wet(B.pond(3), "irrigation", 20, trial=False, watch=False) > 20
    # one level over the room: the hall stays dry, but the room is full to the brim at once and never dries
    r = B.pond(2).step("irrigation")
    assert r.rejected and r.permanent and "never dry" in r.error, dict(r)
    two = B.pond(2)
    assert fort_ever_wet(two, "irrigation", 60, trial=False) == 0
    w = two.wk("irrigation")
    assert w.stage == "held" and "too deep to dry: 175 sevenths" in w.why and w.dose.units > 100, (w.stage, w.why)


@test("pressure: with the step round a corner (works_step_on) the same pond waters the room, even with the gate stuck open")
def _():
    g = B.pond(3)
    assert fort_ever_wet(g, "irrigation", 90, pressure_step=True) == 0
    w = g.wk("irrigation")
    assert w.stage == "done", (w.stage, w.why)
    up, plug = list(w.plan.upstream.values()), w.plan.plug
    last = up[-1]
    assert abs(last.x - plug.x) == 1 and abs(last.y - plug.y) == 1, (dict(last), dict(plug))
    # stuck open: nobody and nothing shuts it
    g = B.pond(3)
    g.W.begin(4000)                                                    # (little dries: the worst case)
    g.run("irrigation", days=60, until=("filling",), pressure_step=True, watch=False)
    g.step("irrigation", watch=False, pressure_step=True)
    g.W.advance(20000)
    room = g.wk("irrigation").plan.room
    assert len(g.wet(89, (room.x1, room.y1, room.x2, room.y2))) >= 10 and not g.wet(90, B.HALL)


@test("the trial: a gate the water gets round, and a way opened beside the room after it was planned, are both refused")
def _():
    g = B.pond()
    g.step("irrigation")
    p = g.wk("irrigation").plan
    assert g.env.works_trial(p) is None or g.env.works_trial(p)[0] is None
    # somebody digs beside the room while the work is built
    g.run("irrigation", days=60, until=("filling",))
    p.occupied = None
    g.set(p.room.x2 + 1, p.room.y1 + 1, 89, shape="FLOOR")
    r = g.step("irrigation")
    assert not r.plug_dug and "spread past" in r.error, dict(r)
    why = g.env.works_trial(p)
    why = why[0] if isinstance(why, tuple) else why
    assert "gate stuck open the water would come out" in why, why


def filling():
    g = B.pond()
    g.run("irrigation", days=60, until=("filling",))
    return g


@test("gate: told to shut twice while it is closing it still shuts; told to shut while it opens it turns back")
def _():
    g = filling()
    w = g.wk("irrigation")
    gate = g.W.gate()[0]
    g.env.pull(w.lever_id, True)
    g.W.advance(200)
    assert gate.closed is False
    assert g.step("irrigation", shut=True, why="a flood").ok
    g.W.advance(20)
    assert g.step("irrigation", shut=True, why="a flood").ok          # (the brain asks again: before, this opened it)
    g.W.advance(200)
    assert gate.closed is True
    g.env.pull(w.lever_id, True)                                      # on its way open: `closed` still says true
    g.W.advance(20)
    g.step("irrigation", shut=True, why="a flood")
    g.W.advance(300)
    assert gate.closed is True and gate.want is False


@test("gate: a pull that fails, or a boulder on its tile, and it is shut all the same: looked at until it is")
def _():
    g = filling()
    gate = g.W.gate()[0]
    g.step("irrigation")                                              # the plug dug, a dwarf goes to the lever
    g.W.advance(200)
    g.W.lying[gate.pos] = True
    g.W.advance(1500)
    w = g.wk("irrigation")
    assert gate.closed is True and any("lay in the closing gate" in v for v in g.W.log.values()), list(g.W.log.values())
    assert w.shut_seen.after <= 300, w.shut_seen.after          # (0.118e: 300 to 600 before)
    # opened by anybody after the work is done: shut again
    g.run("irrigation", days=60)
    assert w.stage == "done"
    g.env.pull(w.lever_id, True)
    g.W.advance(1000)
    assert gate.closed is True


@test("leak: the farm room's wall opened while its gate stands open: shut within 300 ticks, held, given up")
def _():
    g = filling()
    w = g.wk("irrigation")
    p = w.plan
    g.step("irrigation")
    g.W.advance(170)
    first = p.upstream[1] if len(p.upstream) else p.gate
    g.set(p.gate.x, p.gate.y + 1, 89, shape="FLOOR")                  # beside the gate, before the first wet room tile
    for _ in range(100):
        g.W.advance(10)
        if g.W.gate()[0].closed:
            break
    g.W.advance(400)
    assert g.W.gate()[0].closed is True, (first, w.stage)
    assert w.stage in ("held", "drying") and w.shut_seen, (w.stage, w.why)
    if w.stage == "held":
        assert w.leak and "got out" in w.why


@test("moat: a river one level under the gate's ground: filled, its gate proven, and shut at once when a cellar opens beside it")
def _():
    g = B.river()
    seen, r = g.run("moat", days=60)
    assert seen[-1] == "done", (seen, dict(r))
    w = g.wk("moat")
    assert g.W.depth(w.plan.test.x, w.plan.test.y, 99) >= 3 and not g.wet(100, (30, 30, 70, 70))
    for _ in range(8):                                                # the emergency gate test, then open again
        g.step("moat")
        g.W.advance(1200)
    assert w.gate_proven and g.W.gate()[0].closed is False
    g.set(50, 55, 99, shape="FLOOR", outside=False)
    g.W.advance(500)
    assert g.W.gate()[0].closed is True and w.stage == "held" and w.leak and w.shut_seen.after <= 200, (w.stage, w.why)


@test("moat: a river that stands two levels higher upstream goes over its gate: refused, a fact of the map")
def _():
    g = B.river(2)
    r = g.step("moat")
    assert r.rejected and r.permanent and "over the moat's gate" in r.error, dict(r)
    assert B.river(1).step("moat").ok


@test("moat: on the real brook's ground a tree beside the river's nearest tile refused it; another bank is tried with the switch")
def _():
    import works_dry as D
    bed = D.Bed("brook")
    bed.gate = bed.lua.table_from({"id": 1, "x": 64, "y": 96, "z": bed.top, "kind": "surface"})
    assert bed.run("moat")["plan"] is None
    p = bed.run("moat", banks=True)["plan"]
    assert p is not None and p.trial.depth >= 3 and len(p.dig) <= 60, p
    cfg = dict(PLANNER_CONFIG)
    assert cfg["moat_banks_on"] is False and cfg["works_step_on"] is False


@test("watcher: switched off nothing is watched; a dwarf in the filling moat shuts it, and it is asked to open again")
def _():
    g = B.pond()
    g.run("irrigation", days=60, until=("filling",), watch=False)
    assert g.W.saved["ai-overseer/waterworks"].watch_off and not list(g.W.timers.values())
    g = B.river()
    g.run("moat", days=60, until=("filling",))
    g.step("moat")
    w = g.wk("moat")
    c = w.plan.wet[1]
    for _ in range(60):
        g.W.advance(50)
        if g.W.depth(c.x, c.y, c.z) >= 4:
            break
    g.W.citizens = g.rows([dict(x=c.x, y=c.y, z=c.z)])
    g.W.advance(400)
    assert w.shut and "stands in it" in w.shut and g.W.gate()[0].closed is True, (w.stage, w.shut)
    g.W.citizens = g.rows([dict(x=50, y=40, z=100)])
    g.W.advance(4 * 1200)
    assert g.step("moat", reopen=True).reopened and not w.shut


@test("outside reader: one on the work's own gate is seen; a plug dig-now leaves is no miner's; a lost bridge is placed again")
def _():
    # (1) the citizens are written after the buildings
    src = (ROOT / "lua/ai-waterworks.lua").read_text(encoding="utf-8")
    occ = src[src.index("function occupants(box)"):src.index("function designate(")]
    assert occ.index("world.buildings.all") < occ.index("getCitizens(false)")      # (1 Jan) residents too
    # (2) three tries, nothing left marked for a miner, then held
    g = filling()
    g.env.dig_now = g.lua.eval("function() end")
    off = g.lua.eval("function(W) W.off = 0 return function(c) W.off = W.off + #c; W.digs = {} end end")(g.W)
    g.env.undesignate = off
    for _ in range(3):
        r = g.step("irrigation")
        assert not list(g.W.digs.values())
    assert r.stage == "held" and "3 tries" in r.error and g.W.off == 3
    # (7) the moat's bridge called off while it is built
    g = B.river()
    g.run("moat", days=60, until=("building",))
    k = next(k for k in g.W.buildings.keys() if k.endswith("Bridge"))
    g.W.buildings[k] = None
    assert g.env.report().works.moat.build_left is None                # (the brain asks the step then)
    assert "placed again" in g.step("moat").error and k in list(g.W.buildings.keys())
    # (8) given up while it is dug: no mark left; (11) given up once, not twice
    g = B.pond()
    g.run("irrigation", days=60, until=("digging",))
    gone = g.lua.eval("function(W) W.off = 0 return function(c) W.off = W.off + #c end end")(g.W)
    g.env.undesignate = gone
    assert g.step("irrigation", retire=True).ok and g.W.off >= 27
    assert g.step("irrigation", retire=True).rejected
    assert g.W.saved["ai-overseer/waterworks"].retired_n.irrigation == 1
    assert g.step("irrigation", shut=True).stage == "retired"


@test("outside reader: a done work whose gate is gone is held and gets a new one; one way of the feed refused, the other is tried")
def _():
    g = B.pond()
    g.run("irrigation", days=90)
    k = next(k for k in g.W.buildings.keys() if k.endswith("Floodgate"))
    g.W.buildings[k] = None
    assert g.step("irrigation").error == "the floodgate is gone"
    g.step("irrigation", recheck=True)
    assert k in list(g.W.buildings.keys())
    # the river lies off the trench's line: x first runs along its bank, y first does not
    g = B.river()
    first = g.step("moat", dry_run=True).plan
    corner = [c for c in first.dig.values()][8]
    g.W.occ = g.lua.table_from({f"{corner.x},{corner.y},{corner.z - 1}": "a building (civzone)"})
    r = g.step("moat", dry_run=True)
    assert r.ok or "civzone" in r.error


@test("report: the dose, the leak and the watcher's own error; a broken work leaves the others watched")
def _():
    g = B.pond()
    g.run("irrigation", days=90)
    row = g.env.report().works.irrigation
    assert row.doses == 1 and row.trial.depth >= 5 and row.shut_seen and row.watch_error is None
    d = g.W.saved["ai-overseer/waterworks"]
    d.works["pump"] = g.t(kind="pump", stage="filling", lever_id=9, plan=g.t(kind="pump", gate=g.t(x="?", y=1, z=1)))
    g.env.pull(g.wk("irrigation").lever_id, True)
    g.W.advance(1000)
    assert g.W.gate()[0].closed is True


def fort(tiles, drink=900, **more):
    return {"_errors": {}, "farms": {"tiles": tiles}, "dwarves": {"total": 90}, "stocks": {"drink": drink}, "settings": {}, "traits": {}, **more}


class Mem:
    farm_failure = "no free soil"


@test("brain: a farm room is asked for only while the plots are short, or drink is; unknown counts as short")
def _():
    cfg = dict(PLANNER_CONFIG)
    assert PW.irrigation_wanted(fort(20), Mem, cfg)
    assert PW.irrigation_wanted(fort(321), Mem, cfg) is None          # (fort B, 257: 321 tiles, and still asked)
    assert PW.irrigation_wanted(fort(321, drink=0), Mem, cfg)
    assert PW.irrigation_wanted({**fort(321), "farms": {"error": "x"}}, Mem, cfg)
    assert PW.irrigation_wanted(fort(321), Mem, {**cfg, "irrigation_short_only_on": False})


@test("brain: the switches go with every step, only where they are off their default")
def _():
    cfg = dict(PLANNER_CONFIG)
    assert PW._fixes(cfg) == {} and "watch" not in PW.far_args(cfg)
    got = PW._fixes({**cfg, "works_watch_on": False, "works_trial_on": False, "works_step_on": True})
    assert got == {"watch": False, "trial": False, "pressure_step": True}


@test("effects: a step seen in the later report, a gate that must read shut, a work that was given up")
def _():
    def rep(**row):
        return {"waterworks": {"works": {"moat": row}}}
    act = {"type": "water_work", "kind": "moat"}
    assert FX.step_seen(rep(stage="digging", dig_left=9), rep(stage="digging", dig_left=4), act, {}) is True
    assert FX.step_seen(rep(stage="digging", dig_left=9), rep(stage="digging", dig_left=9), act, {}) is False
    assert FX.step_seen(rep(stage="linking"), rep(stage="filling"), act, {}) is True
    assert FX.step_seen(rep(stage="filling"), rep(stage="held"), act, {}) is False
    assert FX.step_seen({}, rep(stage="planned"), act, {}) is True
    assert FX.step_seen({}, {"waterworks": {"error": "x"}}, act, {}) is None
    assert FX.step_seen({}, rep(stage="held", gate="open"), {**act, "shut": True}, {}) is False
    assert FX.step_seen({}, {}, {"type": "water_work", "kind": "magma"}, {}) is None
    assert FX.open_when_shut(rep(stage="held", gate="open")) == 1 and FX.leaks({}) is None


if __name__ == "__main__":
    finish()
