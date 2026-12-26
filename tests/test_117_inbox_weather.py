"""(0.117, inbox) Evil weather: who is kept in stays in from one look to the next.

threat_alert's weather_burrow, 241 times in the inbox. Journals of 24 and 26 Dec (0.109.0 and 0.115): 11 clouds; the
second keep-in, 1.0 to 1.1 game days after the first, "added" all 11 to 32 members anew in 8 of them, and at the end
nobody was left to let out in any. The bridge's own guard (no keep-in call for a day: all out) ran out between two
looks: at 100 fps a cycle takes 1.1 days.

    python tests/test_117_inbox_weather.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, have_lua, skip, test  # noqa: E402

from lua_modules_util import module_src  # noqa: E402


def society():
    """ai-society in test_society's small game, with a shelter burrow of tiles."""
    from lupa.lua53 import LuaRuntime
    tree = ast.parse((ROOT / "tests" / "test_society.py").read_text(encoding="utf-8"))
    fake = next(n.value.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FAKE")
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, units, assigned, ntiles, g = lua.execute(fake, module_src("ai-society.lua"))
    lua.execute("""local env = ...
        local l = env.df.global.plotinfo.burrows.list
        l[#l] = {id = 9, name = 'AI shelter'}
        env.dfhack.burrows.listBlocks = function() return {1, 2} end
        env.shelter_for_keep_in = function(force) return {tiles = 30, redrawn = force} end""", env)
    return lua, env, assigned, g


@test("the look 1.1 days after the keep-in lets nobody out, and the next keep-in adds nobody")
def _():
    if not have_lua():
        skip("no lua here")
    lua, env, assigned, g = society()
    first = env.weather_keep_in(True, False)
    assert first.ok and first.members > 0
    lua.execute("local g = ...; g.cur_year_tick = g.cur_year_tick + 1320", g)
    st = env.weather_keep_in_status()
    assert st.members == first.members and not st.released_stale and assigned[1], dict(st)
    r = env.weather_keep_in(True, False)
    assert r.ok and r.added == 0 and r.members == first.members, dict(r)
    assert env.weather_keep_in(False, False).released == first.members


if __name__ == "__main__":
    finish()
