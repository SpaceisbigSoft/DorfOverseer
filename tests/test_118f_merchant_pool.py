"""(0.118f) What the cistern's survey tells of a pond it refused.

The Merchant city of 27 Dec 2026 (scn-20261227163825-7d5c, water_pool_cistern_on), all three surveys with a hall: "the still
water reachable is only a puddle". Its map has a puddle of 6 tiles, one of 2, and the pond of 59 the cistern was to be
filled from: the last site's word stood over every other, so the log cannot say why the pond was not taken.

    python tests/test_118f_merchant_pool.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a: None)
import test_118_water_pool as P  # noqa: E402
harness.test, harness.finish = _test, _finish
from harness import finish, test  # noqa: E402

PUDDLE = P.POOL + r"""
for y = 58, 60 do
  W.set(66, y, 81, {shape = 'FLOOR', material = 'POOL', liquid = true, depth = 7, outside = true, stagnant = true})
  W.set(66, y, 82, {shape = 'EMPTY', material = 'AIR', outside = true})
end
"""


def refusal(lay, wide):
    old, P.POOL = P.POOL, lay
    try:
        p, why, _v = P.plan(True, wide=wide)
    finally:
        P.POOL = old
    assert p is None, p
    return why


@test("a puddle says its size and level")
def _():
    why = refusal(P.POOL, 1)
    assert "only a puddle: 17 tile(s) at elevation" in why, why


@test("a pond too small and a puddle: the pond's sum is told, not the puddle")
def _():
    why = refusal(PUDDLE, 2)
    assert "34 tiles hold 238 sevenths" in why and "puddle" not in why, why


if __name__ == "__main__":
    finish()
