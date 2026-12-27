"""(0.118g flow) The ninth game's works_irrigation_leak: "the game would not designate the dig (elevation 38)" five times in 30
days, the work at 'planned' to the end, and no word which of its 26 tiles it was. The tile is named now; and where the ground is
no longer what the plan was made on, the plan (nothing of it dug) is made anew at once.

    python tests/test_118g_flow_replan.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402
import brook_world as B  # noqa: E402

test = make_test(before=need_lua)

# the game's own answer: a tile that is no rock, or one it will not have, is not designated, and then none of its level
GAME = r"""
local env, no = ...
local old = env.designate
env.no = no
local function takes(c, z)
  local t = env.T(c.x, c.y, z)
  return not env.no[c.x .. ',' .. c.y .. ',' .. z] and (t.shape == 'WALL' or c.text == 'j' or c.text == 'h')
end
env.designate = function(cells, z, mode)
  if mode == 'dig' then for _, c in ipairs(cells) do if not takes(c, z) then return false end end end
  return old(cells, z, mode)
end
env.undesignate = function() return 0 end
env.dig_guard_why = function() return nil end
env.reqscript = function(n)
  assert(n == 'ai-builder', n)
  return {qf_try = function(mode, cells, z) return takes(cells[1], z) end}
end
"""


def planned():
    g = B.pond()
    g.lua.execute(GAME, g.env, g.lua.table())
    r = g.step("irrigation")
    assert r.ok and r.stage == "planned", dict(r)
    return g, g.wk("irrigation").plan


@test("a tile of the farm room dug by somebody else since: planned anew at once on other ground, and dug; the old room is let go")
def _():
    g, p = planned()
    room = (p.room.x1, p.room.y1)
    x, y, z = p.room.x2, p.room.y2, p.room.z
    g.set(x, y, z, shape="FLOOR")
    r = g.step("irrigation")
    w = g.wk("irrigation")
    assert r.ok and r.stage == "planned" and f"no rock any more (floor) at x{x} y{y}" in r.afresh, dict(r)
    q = w.plan.room
    assert (q.x1, q.y1) != room and not (q.x1 <= x <= q.x2 and q.y1 <= y <= q.y2 and q.z == z), dict(q)
    assert g.step("irrigation").stage == "digging"


@test("the ground as it was and the game refusing all the same: the plan stays, the tile and what is there are named")
def _():
    g, p = planned()
    x, y, z = p.room.x2, p.room.y2, p.room.z
    g.env.no[f"{x},{y},{z}"] = True
    r = g.step("irrigation")
    assert r.ok is False and r.error.startswith("the game would not designate the dig (elevation 89): wall of stone") and r.error.endswith(f"refused at x{x} y{y}"), r.error
    assert g.wk("irrigation").stage == "planned"


if __name__ == "__main__":
    finish()
