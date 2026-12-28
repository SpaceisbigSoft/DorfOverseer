"""(0.119, the night of 28 Dec) reserve_beasts: not finished in 150 days. A film of 1/7 stayed on the landing under the reserve's stair, and
the masons waited out the full 14 days for it, before the staged beast sent them up and again after it (days 85 to 100 and 116 to 130).

    python tests/test_119_nreserve_damp.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_111_reserve_seal as S  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

T = S.T
DAY = 1200


def drained(left, seal=None):
    """Full, its gate shut, `left` sevenths on the landing (and `seal` on the tile the wall is for)."""
    R, G, bed, _U, p = S.rig()
    S.on(R, G, bed, "filling")
    S.fill(R, G, bed, p)
    for c in list(p.land.values()) + [p.seal]:
        G.set(c.x, c.y, p.zr, bed.lua.table_from({"liquid": left > 0, "depth": left}))
    if seal is not None:
        G.set(p.seal.x, p.seal.y, p.zr, bed.lua.table_from({"liquid": seal > 0, "depth": seal}))
    assert T.stat(R).stage == "drain"
    T.stat(R).since = G.now
    return R, G, bed, p


def after(R, G, bed, days):
    G.now = T.stat(R).since + int(days * DAY)
    r = S.step(R, bed)
    return T.stat(R).stage, r


@test("1/7 that stays on the landing: waited for three days, not fourteen; a day is not enough")
def _():
    R, G, bed, _p = drained(1)
    stage, r = after(R, G, bed, 1)
    assert stage == "drain" and r.wet == 1
    assert after(R, G, bed, 3.1)[0] == "down"


@test("2/7 and 3/7 on the landing wait the fourteen days as before; 2/7 on the wall's own tile waits on after them")
def _():
    for left in (2, 3):
        R, G, bed, _p = drained(left, seal=1)
        assert after(R, G, bed, 13)[0] == "drain", left
        assert after(R, G, bed, 14.1)[0] == "down", left
    R, G, bed, _p = drained(2)
    assert after(R, G, bed, 20)[0] == "drain"


@test("a beast at the wall with the film still there: the stair is closed, and once it is gone the second wait is three days too; it ends sealed")
def _():
    R, G, bed, p = drained(1)
    after(R, G, bed, 3.1)
    S.on(R, G, bed, "wall")
    G.danger = "a beast"
    S.on(R, G, bed, "drain")
    assert S.at(bed, p.stair, p.zw).shape == "FLOOR"
    assert after(R, G, bed, 4)[1].danger, "nobody is sent below while it is there"
    G.danger = None
    assert after(R, G, bed, 4)[0] == "down"
    S.on(R, G, bed, "done")
    assert R.report().sealed


if __name__ == "__main__":
    finish()
