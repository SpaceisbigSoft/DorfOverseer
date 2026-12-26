"""(0.110 6.4) Floors that last: brain/masterplan_floors.py, brain/features/f_floors_last.py, lua/ai-builder-floors.lua.
The night of 24 Dec: 95% of new levels went onto a floor in 250, 37% in 255; "floor 1: no room; floor 4: no room" of the
two floors offered, three times in B's year 253; "too big for a run (needs a run of 33, this one is 18)".

    python tests/test_110_dig_floors.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, skip, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import planner  # noqa: E402,F401
import features  # noqa: E402
import masterplan_floors as MF  # noqa: E402
import test_r3_g1 as G1  # noqa: E402
import test_r3_g2 as G2  # noqa: E402
from effects import dig_floors as E  # noqa: E402

ON = dict(G1.CFG, floors_last_on=True)
OFF = dict(G1.CFG, floors_last_on=False)


def elevs(rep, cfg=ON, m=None):
    return MF.elevs_for(m or G1.plan_mem(), "bedrooms", G1.bed(), {}, rep, cfg)


@test("brain: the next floors are named before the last is known full: the kind's own first, two more at least, six in all; none twice")
def _():
    assert elevs(None, OFF) == [40, 38, 39]                              # B's dining: these two or three, and then the old way
    assert elevs(None) == [40, 38, 39, 37, 33, 32], elevs(None)
    rep = {"v": 1, "list": [G1.row(1, 40, ["homes"]), G1.row(2, 38, ["homes"])]}
    assert elevs(rep) == [39, 37, 33, 32, 31, 30], elevs(rep)
    rep = {"v": 1, "list": [G1.row(i, e, ["homes"]) for i, e in enumerate((40, 38, 39))]}
    assert elevs(rep) == [37, 33, 32, 31, 30, 29], elevs(rep)
    got = elevs(rep, dict(ON, r3g1_floor_deeper_max=0))                  # nothing further down: the full ones last, as before
    assert got == elevs(rep, dict(OFF, r3g1_floor_deeper_max=0)), got
    assert all(len(set(x)) == len(x) <= 6 for x in (elevs(None), elevs(rep), got))


@test("brain: the hint asks for more tries and a longer run at once only while the switch is on; the feature is loaded; the effect reads the answer")
def _():
    a = G1.bed()
    h = MF.hint(G1.plan_mem(), a, {}, {}, ON)
    assert h["lasting"] is True and len(h["elevs"]) == 6, h
    h = MF.hint(G1.plan_mem(), a, {}, {}, OFF)
    assert "lasting" not in h and h["elevs"] == [40, 38, 39], h
    features.load()
    assert "floors_last" in features.FEATURES, features.ERRORS
    assert E.on_a_floor({}, {}, {}, {"ok": True, "floor": {"id": 1}}) is True
    assert E.on_a_floor({}, {}, {}, {"ok": True, "not_on_floor": "floor 1: no room"}) is False
    assert E.on_a_floor({}, {}, {}, {"ok": True, "how": "extension", "not_on_floor": "x"}) is None
    assert E.old_way({"floors": {"fallbacks": 15}}) == 15 and E.old_way({}) is None


@test("lua: too big for a run: looked for again at once with the run it needs; without `lasting` the old way, as before")
def _():
    if not have_lua():
        skip("needs lupa")
    floor = {"elevs": [G2.ROCK_Z, G2.ROCK_Z - 1], "run_max": 12}
    G2._reset()
    r = G2.start(floor=dict(floor), **G2.GRAND)
    assert r.ok and r.floor is None and G2.plain(r.floor_big)["need"] > 12
    G2._reset()
    r = G2.start(floor=dict(floor, lasting=True), **G2.GRAND)
    assert r.ok and r.floor is not None and r.not_on_floor is None, G2.plain(r)
    assert G2.plain(r.floor)["run_max"] > 12


@test("lua: the bridge passes `lasting` on as true or false, nothing else")
def _():
    src = ((ROOT / "lua" / "ai-bridge-actions.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-bridge-actions-lore.lua").read_text(encoding="utf-8"))
    assert "'neck', 'spill', 'lasting'}" in src
    b = whole_src("ai-builder-floors.lua")
    assert "hint.lasting and FLOOR_LAST_TRY or FLOORS_TRY" in b


if __name__ == "__main__":
    sys.exit(finish())
