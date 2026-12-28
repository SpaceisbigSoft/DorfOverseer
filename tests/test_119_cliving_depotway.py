"""(0.119 cross-check living) The depot hall's planned way stays kept while a dig in it ends (0.118v gave it free at that refusal).

    python tests/test_119_cliving_depotway.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
_src = (ROOT / "tests" / "test_118v_layout_depotway.py").read_text(encoding="utf-8")
_ns = {"__name__": "way_harness", "__file__": str(ROOT / "tests" / "test_118v_layout_depotway.py")}
exec(compile(_src[:_src.index("\n@test(")], "test_118v_layout_depotway.py", "exec"), _ns)
from harness import finish, test  # noqa: E402

world, until, act, back, days, ring = (_ns[k] for k in ("world", "until", "act", "back", "days", "ring"))


@test("refused for a dig under way: the way is still kept, till the year is over; refused for the rock itself: given free")
def _():
    for tile, keeps in (("{designated = true, dig = 'Default'}", True), ("{aquifer = true}", False)):
        lua, B, W, _P = world()
        until("raise")
        ring(lua, W, B.deep_depot_data(), "function(W, x, y, z) W.set(x, y, z, %s) end" % tile)
        assert not act()["ok"]

        def kept():
            return any(b.get("depot_way") for b in back(B.add_work_boxes(lua.table())) or [])
        assert kept() is keeps, tile
        days(337)
        assert not kept()


if __name__ == "__main__":
    sys.exit(finish())
