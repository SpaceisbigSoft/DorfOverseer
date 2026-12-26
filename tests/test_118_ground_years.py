"""(0.118 4.9) tools/ground_years.py: the first two months on a glacier, the planner and the bridge's own Lua together.

    python tests/test_118_ground_years.py
"""
from __future__ import annotations

import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "tools"))


@test("a glacier: the depot is placed in spring, the grazers go to the butcher, no cistern is dug in vain, nothing crashes")
def _():
    need_lua()
    import ground_years as G
    got = G.run("glacier", 64)
    land = got["land"]
    assert not got["crashes"] and not any("DANGER" in q[2] or "LUA:" in q[2] for q in land.values()), (got["crashes"], land)
    assert land["place_surface depot: yes"][0] < 40 and "a grazer to the butcher" in land, sorted(land)
    assert not any("winter cistern" in k for k in land) and got["plots"] == 0
    assert got["rows"]["first_goods/work_order/stone_mugs"]["went"] < 70, got["rows"].get("first_goods/work_order/stone_mugs")
    assert "glacier: lives" in G.show(got)


if __name__ == "__main__":
    finish()
