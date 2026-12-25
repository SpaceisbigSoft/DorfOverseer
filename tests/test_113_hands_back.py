"""(0.113 hands) A builder the game turned back is counted at his piece (lua/ai-feat-built turned_back), not "nobody has come".

    python tests/test_113_hands_back.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_106_built as TB  # noqa: E402
import planner_built as pb  # noqa: E402


@test("lua: game 2's own words beside the well: counted there, once each; another job's or one far off is not")
def _():
    need_lua()
    lua, env, W = TB.lua_watch()
    W.add(1, "Bridge", 10)
    W.add(2, "Bed", 30)
    lua.execute("""local env = ...
      local was = env.reqscript
      env.SAID = {}
      env.reqscript = function(n) if n ~= 'ai-hazards' then return was(n) end
        return {announcements = function(since) local out = {}
          for _, r in ipairs(env.SAID) do if r.tick >= since then table.insert(out, r) end end return out end} end""", env)

    def say(tick, text, x):
        env.SAID[len(env.SAID) + 1] = lua.table_from({"tick": 250 * 403200 + tick, "text": text, "x": x, "y": 5, "z": 3})

    say(0, "Urist, Mason cancels Construct building: Dangerous terrain.", 11)
    env.watch()
    g = env.df["global"]
    g.cur_year_tick = 1200
    say(600, "îton Keskalmörul, militia captain cancels Construct building: Dangerous terrain.", 11)
    say(700, "Geshud Logemanil, Mason cancels Store owned item: Dangerous terrain.", 11)
    say(800, "Urist, Mason cancels Construct building: Item blocking site.", 45)
    rows = {x.id: x for x in env.watch().list.values()}
    assert rows[1].back == 1 and rows[1].back_why == "dangerous terrain" and rows[2].back is None, dict(rows[1])
    env.watch()
    g.cur_year_tick = 2400
    say(2000, "Urist, Mason cancels Construct building: Dangerous terrain.", 9)
    rows = {x.id: x for x in env.watch().list.values()}
    assert rows[1].back == 2, dict(rows[1])


@test("brain: the cause names it")
def _():
    r = {"id": 1403, "kind": "Well", "days": 97, "reach": True}
    assert pb.blocker(r) == ("idle", "nobody has come")
    assert pb.blocker({**r, "back": 3, "back_why": "dangerous terrain"}) == \
        ("idle", "3 builder(s) came and were turned back (dangerous terrain)")


if __name__ == "__main__":
    finish()
