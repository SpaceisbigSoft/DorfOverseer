"""(0.120, package 2a) The shaft's record joined to the builder, on the made-up lands and the bridge's own Lua.

    python tests/test_120_shaft_join.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

KEY = "ai-overseer/shafts"


def rows(E):
    S = E.mod("ai-shafts")
    return EW.plain(S.load()[0] if isinstance(S.load(), tuple) else S.load())["list"]


def fort(land="flat", **how):
    E = EW.Embark(land)
    r = E.act("found_fort", wide=True, **how)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    return E, r


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def cut(E, x, y, zt, zb):
    """A finished column of stairs beside another."""
    for z in range(zb, zt + 1):
        E.W.set(x, y, z, "STAIR_DOWN" if z == zt else "STAIR_UP" if z == zb else "STAIR_UPDOWN", E.lua.table_from({"hidden": False}))


@test("the first staircase is on record, and rock for a second one is kept beside a hall's line; without the switch none is")
def _():
    E, r = fort(keep_shaft=True)
    main, kept = rows(E)
    assert (main["x"], main["y"], main["role"], main["state"], main["from"]) == (r["x"], r["y"], "main", "marked", "founding"), main
    dx, dy = abs(kept["x"] - main["x"]), abs(kept["y"] - main["y"])
    assert kept["state"] == "kept" and len(kept["steps"]) == 9 and sorted((dx, dy))[0] == 4 and 10 <= max(dx, dy) <= 16, kept
    E, r = fort()
    assert [s["state"] for s in rows(E)] == ["marked"], rows(E)


@test("three levels dug: nothing of them lies on the kept ground, and the extension deepens the same record")
def _():
    E, _ = fort(keep_shaft=True)
    E.work(); E.inside(4)
    for kind, a in (("workshops", {"shops": ["Masons", "Still", "Kitchen"]}), ("bedrooms", {"rooms": 12, "room_size": 3}), ("dining", {"tables": 10})):
        r = start(E, kind, **a)
        assert r["ok"], (kind, r)
        E.finish(); E.work(); E.inside(4); E.finish()
    main, kept = [s for s in rows(E) if s["role"] == "main"][0], [s for s in rows(E) if s["state"] == "kept"]
    assert len(kept) == 1, rows(E)
    k = kept[0]
    for z in range(k["z_bottom"], k["z_top"] + 1):
        assert all(E.W.peek(x, y, z).shape == "WALL" for x in range(k["x"] - 2, k["x"] + 3) for y in range(k["y"] - 2, k["y"] + 3)), z
    low = min(t.z for t in E.W.idx.values() if str(t.shape).startswith("STAIR"))
    assert main["z_bottom"] == low, (main, low)
    assert not [e for e in E.errors if "ai-shafts" in e or "stair" in e], E.errors


@test("three stairs in a row are one stair, its middle the anchor; going deeper digs all three; one that ends higher is left")
def _():
    E, r = fort()
    E.work(); E.inside(4)
    B = E.mod("ai-builder")
    x, y = r["x"], r["y"]
    one = EW.plain(E.call(B.find_stairs, 5))[0]
    assert "steps" not in one
    zt, zb = one["z_top"], one["z_bottom"]
    for side in (-1, 1):
        cut(E, x + side, y, zt - 1, zb)
    st = EW.plain(E.call(B.find_stairs, 5))
    assert len(st) == 1 and (st[0]["x"], st[0]["y"], len(st[0]["steps"])) == (x, y, 3), st
    cells = EW.plain(B.extension_cells_of(E.table(st[0]), zb - 2))
    assert sorted((c["z"], c.get("dx", 0), c["text"]) for c in cells) == sorted((z, d, t) for d in (-1, 0, 1) for z, t in ((zb, "i"), (zb - 1, "i"), (zb - 2, "u"))), cells
    r = start(E, "bedrooms", rooms=8, room_size=3)
    assert r["ok"], r
    E.work()
    for d in (-1, 0, 1):
        assert str(E.W.peek(x + d, y, r["z"]).shape).startswith("STAIR"), (d, r["z"])
    for a in range(-2, 3):
        for b in range(-2, 3):
            assert E.W.peek(x + a, y + b, r["z"]).shape != "WALL", ("hub", a, b)


@test("a short stair that only touches the main one's foot is no part of it, and nothing new appears in the list")
def _():
    E, r = fort()
    E.work(); E.inside(4)
    B = E.mod("ai-builder")
    one = EW.plain(E.call(B.find_stairs, 5))
    x, y, zb = r["x"], r["y"], one[0]["z_bottom"]
    cut(E, x + 1, y, zb + 1, zb - 9)
    assert EW.plain(E.call(B.find_stairs, 5)) == one


@test("an old save: no record, one-tile stairs, a floor's hub of 3x3; the first level that goes deeper writes the record")
def _():
    E, r = fort()
    E.W.persist[KEY] = None
    E.work(); E.inside(4)
    assert not rows(E), rows(E)
    r = start(E, "bedrooms", rooms=8, room_size=3)
    assert r["ok"], r
    got = rows(E)
    assert (len(got) == 1 and len(got[0]["steps"]) == 1) if r.get("extends_stairs") else not got, (r, got)
    f = E.mod("ai-builder").load_floors()
    f = EW.plain(f[0] if isinstance(f, tuple) else f)
    assert f["floors"] and not any("steps" in x for x in f["floors"]), f


if __name__ == "__main__":
    sys.exit(finish())
