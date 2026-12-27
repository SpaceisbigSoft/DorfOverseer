"""(0.118) The Drop was void once in the ninth game, "not ready in 35 days": the cavern way's last tile waited 28 days for one door
no mason came to make, 22 of them the scene's own. The scene lays it down now, as it does the mechanisms.

    python tests/test_118g_lure_door.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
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


@test("hurry: the cavern way's door is laid down when its last tile waits for one, for the three scenes at the way and no other")
def _():
    for what, n in (("way", 1), ("choke", 1), ("drop", 1), ("bait", None)):
        s = CH["Scene"]()
        s.lua.execute("""local G, W, E = ...
          W.laid, W.lacks = {}, true
          G.stage_of = function() return 'dig' end
          G.lacks_door = function() return W.lacks end
          G.lay = function(k) W.laid[k] = (W.laid[k] or 0) + 1 return 1 end""", s.E.GAME, s.W, s.E)
        s.E.LAID = s.lua.table_from({})
        assert s.E.supply(what, s.T) == n and s.W.laid.DOOR == n, what
        s.W.lacks = False
        s.E.supply(what, s.T)
        assert s.W.laid.DOOR == n


if __name__ == "__main__":
    finish()
