"""(0.118y society) One whose burial job stands is still fetched after 56 days; why one with a tomb has no job.

    python tests/test_118y_society_burial.py

The Deep mine of 27 Dec (scn-20261227163719-99de): Stakud lay outside with a tomb, had no job on day 139, one waiting on day 224,
and was buried by autumn, the order to gather from outside on. Morul lay beside a severed part of himself: the part was buried in
his tomb, he got a second one in reach, and in five seasons' reports no job for him was seen.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import test_118f_dead_whole as DW  # noqa: E402


@test("lua: outside with a burial job standing: still to be fetched on day 224, not after 336; one with no job: 56 days")
def _():
    env, w, add, _c, bury = DW.world()
    add(1, "CORPSE", 150, own=True), bury(11, add(2, "CORPSE", 150, own=True))
    env.report()
    w.now += 224 * 1200
    assert env.report().own.outside == 1
    w.danger = 150
    assert env.report().own.outside == 0, "a danger beside him: nobody goes"
    w.danger = None
    w.now += 112 * 1200
    assert env.report().own.outside == 0


@test("lua: a tomb and no job: a part of him in a coffin already, and what holds the body, are told")
def _():
    env, w, add, _c, _b = DW.world()
    env.df.building_type.Coffin = 991
    env.dfhack["items"]["getHolderBuilding"] = lambda it: it.holder
    body, part = add(1, "CORPSE", 150, own=True), add(2, "CORPSEPIECE", 150, own=True, part="hair_wool", in_building=True, on_ground=False)
    body.unit_id = part.unit_id = 77
    body.flags.dead_dwarf = True
    coffin = env.report()                       # (any table of this Lua)
    coffin.getType = lambda _self: 991
    part.holder = coffin
    row = [r for r in env.report().own.list.values() if r.id == 1][0]
    assert (row.part, row.held) == (True, None), dict(row)
    part.flags.in_building = False
    body.flags.forbid = True
    row = [r for r in env.report().own.list.values() if r.id == 1][0]
    assert (row.part, row.held) == (None, "forbid"), dict(row)


if __name__ == "__main__":
    finish()
