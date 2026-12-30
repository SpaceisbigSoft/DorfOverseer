"""(0.120) A work's own stair is never the fort's main stair (region4, 29 Dec: the miners' way to the water reserve).

    python tests/test_120_work_stair.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def fort():
    E = EW.Embark("flat")
    r = E.act("found_fort", wide=True)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    E.work(); E.inside(4)
    B = E.mod("ai-builder")
    st = B.find_main_stair()
    return E, B, st.x, st.y, st.z_top, st.z_bottom


def column(E, x, y, zt, zb):
    for z in range(zb, zt + 1):
        E.W.set(x, y, z, "STAIR_DOWN" if z == zt else "STAIR_UP" if z == zb else "STAIR_UPDOWN", E.lua.table_from({"hidden": False}))


def keep(E, tiles):
    E.mod("ai-util").dig_keep_off("lake_cistern", E.lua.table_from({f"{x},{y},{z}": True for x, y, z in tiles}), "the rock of the water reserve")


def main(B):
    s = B.find_main_stair()
    return s.x, s.y


@test("a longer column in kept-off rock is passed over; the same column without the keep is taken, as before")
def _():
    E, B, x, y, zt, zb = fort()
    column(E, x + 6, y, zt, zb - 6)
    assert main(B) == (x + 6, y), main(B)                    # (as long as nothing says whose it is)
    keep(E, [(x + 6, y, z) for z in range(zb - 6, zt)])
    assert main(B) == (x, y), main(B)
    n = [(s.x, s.y) for s in B.find_stairs(10).values()]
    assert (x + 6, y) not in n, n


@test("a main stair that only touches kept-off rock on one level stays the main stair")
def _():
    E, B, x, y, zt, zb = fort()
    keep(E, [(x, y, zb)])
    assert main(B) == (x, y)


@test("only the work's stair in sight: the shaft on record is the answer; no record: the list as it came")
def _():
    E, B, x, y, zt, zb = fort()
    column(E, x + 6, y, zt - 1, zb - 6)
    keep(E, [(x + 6, y, z) for z in range(zb - 6, zt)])
    work = E.lua.table_from([E.lua.table_from({"x": x + 6, "y": y, "z_top": zt - 1, "z_bottom": zb - 6, "count": 2, "len": 9, "k": 1})])
    got = B.fort_stairs(work, zt)
    assert (got[1].x, got[1].y) == (x, y) and got[1].z_bottom == zb, (got[1].x, got[1].y, got[1].z_bottom)
    E.mod("ai-util").site_put("ai-overseer/shafts", E.lua.table_from({}))
    got = B.fort_stairs(work, zt)
    assert got[1].x == x + 6


if __name__ == "__main__":
    sys.exit(finish())
