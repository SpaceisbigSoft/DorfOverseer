"""(0.118q) The readers' findings of the evening of 27 Dec: the farm room's drying, the stair marks, the cistern's wait, the magma shops.

    python tests/test_118q_a_works.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import brook_world as B  # noqa: E402
import planner_cistern_wait as CW  # noqa: E402
import test_118d_years3_shaft as S  # noqa: E402
import test_118e_wjob_magma_orders as M  # noqa: E402

DAY = 1200


def room(depth_last=1, wet=9):
    """The farm room drying, nothing dries by itself; its last `wet` tiles that deep, the rest dry mud."""
    g = B.pond()
    g.W.begin(10 ** 9)
    g.run("irrigation", days=30, until=("drying",))
    w = g.wk("irrigation")
    r = w.plan.room
    g.cells = [(x, y) for x in range(r.x1, r.x2 + 1) for y in range(r.y1, r.y2 + 1) if (x, y) != (r.x1, r.y1)]
    g.r = r
    for x, y in [(r.x1, r.y1)] + g.cells:
        g.W.mud[g.W.key(x, y, r.z)] = True
        g.W.buildings[g.W.key(x, y, r.z) + "FarmPlot"] = None
        g.W.sim.d[g.W.Sim.key(x, y, r.z)] = 0
    for x, y in g.cells[-wet:]:
        g.W.sim.d[g.W.Sim.key(x, y, r.z)] = depth_last
    w.planted = None
    return g, w


def late(g, w):
    g.W.tick = g.W.tick + 29 * DAY
    w.since, w.dry_low_at = g.W.tick - 29 * DAY, None


@test("farm room: half planted, the rest under deep water for 28 days: water comes in, held; under a film: done")
def _():
    for deep, stage in ((3, "held"), (1, "finishing")):
        g, w = room(deep)
        assert g.step("irrigation").planted
        late(g, w)
        g.step("irrigation")
        assert w.stage == stage, (deep, w.stage)


@test("farm room: a few tiles dried after the planting, the rest wet for 28 days: they are planted, not held for them")
def _():
    g, w = room()
    assert g.step("irrigation").planted
    for x, y in g.cells[-9:-7]:
        g.W.sim.d[g.W.Sim.key(x, y, g.r.z)] = 0
    late(g, w)
    w.dry_low = 7
    r = g.step("irrigation")
    assert r.ok and w.stage == "drying" and r.planted == len(g.cells) - 7, dict(r)
    g.step("irrigation")
    assert w.stage == "finishing", (w.stage, w.why)
    g.step("irrigation")                                # and no plot on what is still wet
    x, y = g.cells[-1]
    assert not g.W.buildings[g.W.key(x, y, g.r.z) + "FarmPlot"] and w.stage == "done"


@test("farm room: the watcher keeps the drying's clock while the brain does not ask; with it off the step is asked")
def _():
    g, w = room(wet=20)
    S_ = g.t()
    g.env.works_beat(S_)
    w = g.wk("irrigation")
    low = w.dry_low
    assert low, "no low written down"
    g.W.tick = g.W.tick + 20 * DAY
    x, y = g.cells[-1]
    g.W.sim.d[g.W.Sim.key(x, y, g.r.z)] = 0
    g.env.works_beat(S_)
    w = g.wk("irrigation")
    assert w.dry_low == low - 1 and w.dry_low_at == g.W.tick, (w.dry_low, w.dry_low_at)
    row = g.t()
    g.env.brook_row(row, w, g.t(watch_off=True))
    assert not row.dry_wait
    row = g.t()
    g.env.brook_row(row, w, g.t())
    assert row.dry_wait


@S.test("stairs: a mark that will not come off leaves no gap over it: the next time takes them all")
def _():
    S.shaft(79)
    S.LUA.execute("""local W, B = ...
      W.set(60, 60, 78, {shape = 'STAIR_UP', designated = false})
      for z = 74, 77 do W.set(60, 60, z, {designated = true, dig = 'UpDownStair'}) end
      KEEP = B.quickfort_apply
      B.quickfort_apply = function(m, d, z, ...) if z == 75 then return end return KEEP(m, d, z, ...) end""", S.W, S.B)
    st = S.T([S.T({"x": 60, "y": 60, "z_top": 80, "z_bottom": 78, "bottom_shape": "STAIR_UP"})])
    S.B.clear_orphan_stairs(st)
    S.LUA.execute("local B = ...; B.quickfort_apply = KEEP", S.B)
    S.B.clear_orphan_stairs(st)
    assert not [z for z in range(74, 78) if S.W.get(60, 60, z).designated]


@test("cistern: one mechanism free and no lever yet: its building goes on; both standing: it waits for the link's two")
def _():
    st = {"stage": "building", "mechanisms_free": 1}
    assert CW.cistern_waits(st) is None and CW.cistern_waits({**st, "gate": "shut"}) is None
    assert "2 free mechanisms" in CW.cistern_waits({**st, "gate": "shut", "lever": "built"})
    assert "2 free mechanisms" in CW.cistern_waits({**st, "stage": "linking", "gate": "shut", "lever": "built"})


@test("magma forge: where the citizens can walk is not known: the order stays anyone's")
def _():
    w = M.world()
    w.add(77, 10)
    w.groups = None
    o = w.order()
    assert w.env.give(o, "MagmaForge", False).shop is None and o.workshop_id == -1


@test("magma forge: its magma sinks: the AI's own orders there are anyone's again, the player's stay")
def _():
    w = M.world()
    w.add(77, 10)
    w.add(78, 20)
    a, mine, b = w.order(77), w.order(77), w.order(78)
    a.id, mine.id, b.id = 1, 2, 3
    w.ids = w.env.load("return {['1'] = true, ['3'] = true}")()
    assert w.env.loosen(w.ids) == 0
    w.depth[9] = 2
    assert w.env.loosen(w.ids) == 1
    assert (a.workshop_id, mine.workshop_id, b.workshop_id) == (-1, 77, 78)


if __name__ == "__main__":
    finish()
