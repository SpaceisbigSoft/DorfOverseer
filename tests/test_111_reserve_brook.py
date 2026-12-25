"""(0.111 reserve) The cistern fed by a brook one tile wide (water_brook_on): the search's samples step over it.
    python tests/test_111_reserve_brook.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_r2_h1 as T  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

ONE = r"""
local W, x0 = ...
for y = 0, 119 do for x = 104, 107 do W.set(x, y, 81, {shape = 'WALL', material = 'STONE'}); W.set(x, y, 82, {shape = 'EMPTY', material = 'AIR', outside = true}) end end
for y = 0, 119 do
  W.set(x0, y, 81, {shape = 'FLOOR', material = 'BROOK', liquid = true, depth = 7, outside = true, feature = true, feature_local = true, feature_global = false})
end
FAKEW.waters[1].kind, FAKEW.waters[1].nearest.x = 'brook', x0
"""


def plan(x0, goal):
    T.river_fort()
    T.BL.execute(ONE, T.BW, x0)
    T.B.CISTERN_RIVER_GOAL = goal
    try:
        return T.plan_of(T.B.plan_cistern(1, 6, T.BL.table_from({'seconds': 600})))[0]
    finally:
        T.B.CISTERN_RIVER_GOAL = False


@test("a straight brook one tile wide on a column the samples step over: never asked for before; its own surveyed tile is now, and "
      "the cistern lies under it down the shaft way, through the diagonal")
def _():
    assert plan(104, False) is None
    p = plan(104, True)
    assert p and p.source == "brook" and p.river is True and p.rise >= 1 and p.shaft, p and p.source
    assert abs(p.shaft.x - p.corner.x) == 1 and abs(p.shaft.y - p.corner.y) == 1
    assert T.B.cistern_sealed(p) is True


@test("the switch: off as shipped, nothing is sent; on trial: the survey and both cistern steps ask for it")
def _():
    from planner_wells_caverns import brook_arg
    from planner_core import PLANNER_CONFIG
    import features
    import switches_off
    features.load()
    assert PLANNER_CONFIG["water_brook_on"] is False and "water_brook_on" in switches_off.TRIAL
    assert brook_arg(PLANNER_CONFIG) == {} and brook_arg({**PLANNER_CONFIG, "water_brook_on": True}) == {"brook": True}


if __name__ == "__main__":
    finish()
