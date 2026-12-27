"""(0.118d drop) beast_drop was void twice on 27 Dec, "not ready in 35 days (none)": the Drop was never begun, for the cavern way under it
stood at its door all the while. Its door had been laid down before the way was through; a well's gallery took the other one, and
the bench laid none after that. And each half day the bench let go the door's building job, which buildingplan holds back until
a door is found: DF took the building away, eleven times.

    python tests/test_118d_drop_waydoor.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


CH = load("test_111_cavern_hurry.py")

# the real lacks_door, lay counted, and buildingplan's own rule: a planned piece gets its door when one is given out
RIG = """local E, W = ...
  local G = E.GAME
  W.laid, W.gave, W.planned = 0, 0, true
  E.df = {building = {find = function(id) return id == 7 and {id = 7} or nil end}}
  local old = E.reqscript
  E.reqscript = function(n)
      if n == 'ai-cavern-way' then
          local r = old(n)
          r.report = function() return W.rep end
          return r
      end
      if n == 'ai-builder' then return {is_planned = function(b) return b ~= nil and W.planned end} end
      return old(n)
  end
  E.dfhack.job = {getHolder = function(j) return j.kind == 'ConstructBuilding' and {id = 7} or nil end}
  G.stage_of = function() return 'none' end
  G.lay = function(k) if k == 'DOOR' then W.laid = W.laid + 1 return 1 end return 0 end
  G.give_out = function() W.gave = W.gave + 1; if W.finds then W.planned = false end end
"""


def scene(state, free, door=None):
    s = CH["Scene"]()
    s.lua.execute(RIG, s.E, s.W)
    s.E.LAID = s.lua.table_from({})
    s.W.rep = s.lua.table_from({"state": state, "doors_free": free, "door_id": door})
    return s


@test("a door is laid for the way's doorway after the way is through too, and one that waits gets one whatever lies free")
def _():
    for state, free, door, planned, n in (("breach", 0, None, True, 1), ("breach", 1, None, True, 0), ("door", 0, None, True, 1),
                                          ("door", 1, None, True, 0), ("door_building", 0, 7, True, 1), ("door_building", 2, 7, True, 1),
                                          ("door_building", 0, 7, False, 0), ("ready", None, 7, False, 0), ("dig", None, None, True, 0)):
        s = scene(state, free, door)
        s.W.planned = planned
        s.E.supply("drop", s.T)
        assert (s.W.laid, s.W.gave) == (n, n), (state, free, planned, s.W.laid, s.W.gave)


@test("a building job buildingplan still holds back is not let go; the door given out, it is built in the same look")
def _():
    s = scene("door_building", 0, 7)
    job = s.W.jobs[3]
    r = s.do()
    assert job.suspended is True and not [x for x in s.W.ran.values() if x.startswith("build-now")], "let go without its parts"
    assert (r.built, r.laid) == (0, 1)
    s.W.finds = True
    r = s.do()
    assert job.suspended is None and r.built == 1 and "build-now 9,1,5" in list(s.W.ran.values()), dict(r)


if __name__ == "__main__":
    finish()
