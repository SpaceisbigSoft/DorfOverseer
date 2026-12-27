"""(0.118g flow) The ninth game's works_irrigation: the still's food pile was laid at x108 y161 in the farm room as it was dug
(feeder_pile, 22:23:10), and "the plug waited 14 days on a stockpile ... given up". A big work's ground is no free floor.

    python tests/test_118g_flow_feeder.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402

test = make_test(before=need_lua)
SRC = (ROOT / "lua/ai-builder-rooms.lua").read_text(encoding="utf-8")


def part(head, end="\nend\n"):
    i = SRC.index(head)
    return SRC[i:SRC.index(end, i) + len(end)]


def rig():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
      FEEDER_NEAR, GROUND, WORK = 6, {FLOOR = true, SHRUB = true}, {}
      dfhack = {maps = {getTileFlags = function() return {pile = false} end}}
      function tile_info(x, y, z) return {shape = 'FLOOR'} end
      function work_at(x, y, z) return WORK[x .. ',' .. y] end
    """)
    lua.execute(part("local function free_floor").replace("local function", "function", 1) + part("function feeder_rect"))
    return lua


@test("a shop's feeder pile keeps off the ground of a big work, dug or not, inside and outside; elsewhere it lies as before")
def _():
    lua = rig()
    g = lua.globals()
    for ground in (False, True):
        lua.execute("WORK = {}")
        r = g.feeder_rect(50, 50, 52, 52, 5, 3, 3, ground, 6)
        first = {(x, y) for x in range(r.x, r.x + 3) for y in range(r.y, r.y + 3)}
        lua.execute(f"for x = {r.x - 1}, {r.x + 3} do for y = {r.y - 1}, {r.y + 3} do WORK[x .. ',' .. y] = 'irrigation' end end")
        r = g.feeder_rect(50, 50, 52, 52, 5, 3, 3, ground, 6)
        assert r and not first & {(x, y) for x in range(r.x, r.x + 3) for y in range(r.y, r.y + 3)}, (ground, dict(r))


if __name__ == "__main__":
    finish()
