"""(0.119 cross-check) planner_lastout beside the older all-out rule (planner_matchup.all_out): squads called home from the
beast were sent out again the next cycle, and a store dry for one report sent them out and the next drink called them back.

    python tests/test_119_cdanger_out_and_back.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_lastout_beast as T  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)

SIZE = 1500000          # (the four squads at power 3: some 0.6x, over the older rule's 0.25x and under even)


@test("called back with the stores full and the beast far: they stay home, the shelter short or not, and the gate shuts")
def _():
    f = T.Fort(power=3.0).days(0, 1, [T.beast(size=SIZE)]).days(1, 3, [T.beast(size=SIZE)], **T.DRY)
    assert f.out() == 4 and not f.shut, f.log[-1]
    f.m.shelter_supply = dict(T.W.DRY, tick=1)
    f.log = []
    f.days(3, 7, [T.beast(dist=90, reach=True, size=SIZE)], **T.FULL)
    assert T.went(f) is None and f.shut, f.log


@test("a beast the report calls in reach at the shut gate, the store dry in one report of three: nobody is sent out and called back")
def _():
    f = T.Fort(power=3.0).days(0, 1, [T.beast(reach=True, size=SIZE)])
    for n in range(16):
        f.look(1 + n / 4, [T.beast(reach=True, size=SIZE)], drink=0 if n % 3 == 0 else 1)
    assert T.went(f) is None, f.log


@test("the same beast and the store dry for good: they go once half a day of it is over, not before")
def _():
    f = T.Fort(power=3.0).days(0, 1, [T.beast(reach=True, size=SIZE)]).days(1, 3, [T.beast(reach=True, size=SIZE)], **T.DRY)
    assert T.went(f) is not None and 1.5 <= T.went(f) <= 2 and f.out() == 4, f.log


@test("a flier hovers over the squads for ever, the stores are full again: home after a week and the gate shut, not before")
def _():
    roc = T.beast(flier=True, name="the roc")
    f = T.Fort(power=3.0).days(0, 1, [roc]).days(1, 3, [roc], **T.DRY)
    over = [dict(roc, distance_to_nearest_dwarf=15, can_reach_dwarves=True)]
    f.days(3, 8, over, **T.FULL)
    assert f.out() == 4 and not f.shut, f.log[-1]
    f.log = []
    f.days(8, 14, over)
    assert f.out() == 0 and f.shut and len([1 for d, now, _a, _s in f.log if "kill" in now]) <= 6, f.log


@test("a dry fort, ninety goblins and a titan named last in the report: the titan is among those they go at")
def _():
    rows = [dict(t, id=9000 + n) for n, t in enumerate(T.SC.army(90, 60, reach=False))] + [T.beast(60)]
    f = T.Fort(power=3.0).days(0, 1, rows).days(1, 3, rows, **T.DRY)
    assert T.LO.targets(f.m) and 8000 in T.LO.targets(f.m), (T.LO.targets(f.m)[:3], f.log[-1])


finish()
