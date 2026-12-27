"""(0.118h) A small pool above the cistern: it falls into the room, so it need not stand level with it.

The Merchant city of 27 Dec 2026 (scn-20261227015228-4acc, water_pool_cistern_on): a pond of 59 tiles at 7/7 beside the
stair, two levels over its halls, refused on day 114 as "too small": by the sum for one level no way over 12 tiles was let.

    python tests/test_118h_beds2_pool.py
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

B, BL, BW = P.T.B, P.T.BL, P.T.BW

POND = P.POOL.replace("for y = 52, 68 do", "for y = 56, 64 do").replace("17 * wide", "9 * wide")


def pond(depth=7, wide=5, pool=True):
    old, P.POOL = P.POOL, POND
    try:
        return P.plan(pool, depth, wide)
    finally:
        P.POOL = old


@test("45 tiles at 7/7 two levels over the room: they fill it; the plan is sound and sealed")
def _():
    p, why, valid = pond()
    assert p and p.extent == 45 and p.rise >= 1 and p.shaft is not None and valid is True, (why, valid)
    assert B.cistern_sealed(p) is True
    way = p.tunnel
    assert 45 * 7 < (45 + 25 + way) * 4.3, "it would have been let in before too: no test"
    # what is left when 3/7 stay lying fills the room to 4/7 at least, the shaft full
    assert 45 * 7 - 3 * (45 + way) - 7 * (p.rise + 1) >= 25 * 4


@test("half dry or 27 tiles: still refused, and the refusal says the sum; switched off: refused")
def _():
    for kw in ({"depth": 4}, {"wide": 3}):
        p, why, _v = pond(**kw)
        assert p is None and "too small" in why and "sevenths" in why and "are needed" in why, (kw, why)
    p, why, _v = pond(pool=False)
    assert p is None and "too small" in why


@test("on the room's own level the water stands level: the old sum")
def _():
    pond()
    BL.execute(P.POOL.replace("for y = 52, 68 do", "for y = 55, 66 do"), BW, 7, 5)      # (60 tiles)
    B.CISTERN_POOL = True
    try:
        ok = lambda *a: B.cistern_pool_fills(88, 60, 81, *a)  # noqa: E731
        first = lambda r: r[0] if isinstance(r, tuple) else r  # noqa: E731
        assert first(ok(25, 12, 0)) is True and first(ok(25, 20, 0)) is False and first(ok(25, 20, 2)) is True
        assert first(ok(25, 60, 2)) is False
    finally:
        B.CISTERN_POOL = False


if __name__ == "__main__":
    finish()
