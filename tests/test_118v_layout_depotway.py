"""(0.118v) The way from the depot hall to the fort: kept free from the plan on, and not refused for a room under it.

27 Dec, 99de and d0ec: road, hall, bridge and lever were made, and then "no rock for a passage from the hall to the fort"
for good: the way found when the hall was planned was not kept, and a library, workshops and bedrooms had been dug under
it. a02b: a dig still under way was in the way, and the next look came 84 days later. Needs lupa.

    python tests/test_118v_layout_depotway.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
_src = (ROOT / "tests" / "test_109_depot.py").read_text(encoding="utf-8")
_ns = {"__name__": "depot_harness", "__file__": str(ROOT / "tests" / "test_109_depot.py")}
exec(compile(_src[:_src.index("\n@test(")], "test_109_depot.py", "exec"), _ns)      # its drawn map, without its tests
from harness import finish, test  # noqa: E402

world, until, act, sec, back, days = (_ns[k] for k in ("world", "until", "act", "sec", "back", "days"))


def ring(lua, W, d, what):
    """Something on every tile round the hall, 1 to 2 tiles off, on the level dz from it."""
    lua.eval("""function(W, h, f) for x = h.x1 - 2, h.x2 + 2 do for y = h.y1 - 2, h.y2 + 2 do
        if x < h.x1 or x > h.x2 or y < h.y1 or y > h.y2 then f(W, x, y, h.z) end end end end""")(W, d.hall, lua.eval(what))


@test("a level dug under the way since the hall was planned: the passage is dug all the same")
def _():
    lua, B, W, P = world()
    until("raise")
    ring(lua, W, B.deep_depot_data(), "function(W, x, y, z) W.set(x, y, z - 1, {shape = 'FLOOR'}) end")
    until("lower")
    assert P.breach()[0] is False


@test("a hole, a ramp or a stair under it, or a stair marked there, is still none")
def _():
    for tile in ("{shape = 'EMPTY'}", "{shape = 'RAMP'}", "{shape = 'STAIR_UP'}", "{shape = 'WALL', designated = true, dig = 'UpDownStair'}"):
        lua, B, W, P = world()
        until("raise")
        ring(lua, W, B.deep_depot_data(), "function(W, x, y, z) W.set(x, y, z - 1, %s) end" % tile)
        r = act()
        assert not r["ok"] and "passage" in r["error"], (tile, r)


@test("the planned way is kept from other digs until the passage is dug, and no longer than a year")
def _():
    lua, B, W, P = world()
    until("bridge")
    d = back(B.deep_depot_data())
    assert d.get("way_boxes"), "kept with the plan"

    def kept():
        return [b for b in back(B.add_work_boxes(lua.table())) or [] if b.get("depot_way")]
    assert [(b["x1"], b["y1"], b["x2"], b["y2"], b["z"]) for b in kept()] == \
        [(b["x1"], b["y1"], b["x2"], b["y2"], b["z"]) for b in d["way_boxes"]]
    days(337)
    assert not kept()
    days(-337)
    until("door")
    assert not kept() and back(B.deep_depot_data())["passage_boxes"], "its own boxes from here on"


@test("a dig under way across it: looked at again after two weeks; rock that will never do: after a season")
def _():
    for tile, again in (("{designated = true, dig = 'Default'}", 15), ("{aquifer = true}", 85)):
        lua, B, W, P = world()
        until("raise")
        ring(lua, W, B.deep_depot_data(), "function(W, x, y, z) W.set(x, y, z, %s) end" % tile)
        assert not act()["ok"]
        days(again - 2)
        assert sec()["step"] == "none" and sec()["waiting"], (tile, sec())
        days(2)
        assert sec()["step"] == "raise", (tile, sec())


if __name__ == "__main__":
    sys.exit(finish())
