"""(0.118h) Silk put by for a mood is let go when a mood asks. 27 Dec, fort B: "mood_keep: let go" over and over, "released
0" each time: the disposal's word `put_by` (0.118) held the very cloth from the mood (ai-moods freeable). Three moods failed for want of
silk with three whole cloths put by: two raving or melancholy, the bone carver berserk and struck down.

    python tests/test_118h_armies_silk.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import test_disposal_actions as D  # noqa: E402


@test("lua: put by: not the disposal's to free, the mood's to have; a danger beside it holds it from both")
def _():
    need_lua()
    lua, env, w = D.world()
    lua.execute("""local env, W = ...
        local was = env.reqscript or reqscript
        env.reqscript = function(n) if n == 'ai-mood-keep' then return {ids = function() return {['500'] = 'silk'} end} end return was(n) end
        """, env, w)
    it = D.mk(lua, w, kind="CLOTH", id=500, flags={"forbid": True})

    def why(reason):
        return env.blocked(it, 70, 70, 130, reason, env.context())
    assert why("used_ammo") == "put_by"
    assert why("mood") is None, why("mood")
    w.unit(lua.table_from({"danger": True, "pos": lua.table_from({"x": 70, "y": 70, "z": 130})}))
    assert why("mood") == "danger"


finish()
