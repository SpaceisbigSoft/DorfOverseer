"""(0.117, second round, people) What the lanes did not see of one another.

  the draft   the glassmakers drafted first went home again with a green squad sent home whole, and the guard's draft took
              a kept trade's man, a glassmaker too, before those who could be spared
  the cloud   a thirsty dwarf was taken (back) into the shelter's burrow
  the purse   with "ruler_hard_cap_on": false or a share of 1 the ruler could go past 150,000 in twenty hours

    python tests/test_117b_people_lanes.py
"""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import dfhack  # noqa: E402
import ruler_ask as ask  # noqa: E402
import ruler_loop  # noqa: E402
import ruler_purse as purse  # noqa: E402
import tokens  # noqa: E402

SQUADS = r"""
-- 50 (the leader), 51 a glassmaker, 52 a veteran, 53
local GLASS = {[51] = true}
local real = env.reqscript
env.reqscript = function(n) if n == 'ai-glass-draft' then return {kept = function() return GLASS end} end return real(n) end
assert(env.report().squads[1].vets == 2, 'the brain reckons with him as with a veteran')
local dry = env.disband({disband = 100, into = {101}, dry_run = true})
assert(#dry.moved == 2 and #dry.removed == 2, 'both into the other squad')
local d = env.disband({disband = 100})                  -- no other squad has a place
assert(d.ok and d.kept == 2 and #d.removed == 2 and not d.disbanded and units[50].military.squad_id == 100 and units[51].military.squad_id == 100, 'he stays, his captain with him')
GLASS = {}
assert(env.disband({disband = 100}).disbanded == 100 and units[51].military.squad_id == -1)
return 'ok'
"""


@test("lua: a green squad sent home whole: the glassmaker goes to another squad with the veterans, or stays")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from test_110_army_size import LUA
    world, mark, _rest = LUA.partition("local K = env.kept_trades()")
    assert mark
    src = (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8")
    assert LuaRuntime(unpack_returned_tuples=True).execute(world + SQUADS, src) == "ok"


@test("lua: the guard's draft: a glassmaker who is one of the best at a trade still goes after those who can be spared")
def _():
    from test_117_deaths_glass import world
    for trade, want in ((True, 1), (False, 2)):
        lua, w = world()
        lua.execute("""local env, trade = ...
            local real = env.reqscript
            env.reqscript = function(n)
                if n == 'ai-army' then return {trades_read = function() return trade and {[2] = 'cook'} or {}, {} end,
                                               on_mission = function() return false end} end
                return real(n)
            end""", w.env, trade)
        r = w.env.fill(202, 1, w.env.tostring, lua.table_from({}), False, False, None, True, True)
        assert r.ok and list(w.added.values()) == [want], (trade, list(w.added.values()))


@test("lua: evil weather: one who is thirsty is not taken into the burrow, nor taken back before he drank")
def _():
    need_lua()
    from test_117_inbox_weather import society
    lua, env, assigned, g = society()
    n = env.weather_keep_in(True, False).members
    thirst = lua.eval("function(env, v) env.df.unit.find(1).counters2 = {thirst_timer = v, hunger_timer = 0} end")
    later = lua.eval("function(g) g.cur_year_tick = g.cur_year_tick + 1320 end")
    thirst(env, 10 ** 6)
    later(g)
    assert env.weather_keep_in_status().members == n - 1 and not assigned[1]
    later(g)                                                # (his day out is over, and he has not drunk)
    assert env.weather_keep_in(True, False).members == n - 1 and not assigned[1]
    thirst(env, 0)
    assert env.weather_keep_in(True, False).members == n and assigned[1]


@test("the purse over midnight: never more than 150,000 in twenty hours, whatever config.json says")
def _():
    start = datetime(2027, 1, 10, 21, 0).timestamp()
    for odd in ({}, {"ruler_hard_cap_on": False}, {"ruler_day_share": 1, "ruler_margin": 1}, {"ruler_day_share": "x"}):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tokens, "DAY_FILE", Path(tmp) / "t.json"), \
                patch.object(dfhack, "read_config", lambda path=None: {"pc_token_cap": 0}):
            cfg = ask.purse_cfg({**ruler_loop.CONFIG, "ruler_mode": "live", **odd})
            sent = []
            for i in range(20 * 12):                        # (a call every five minutes, each 2.4 times its estimate, as fort A's)
                now = start + i * 300
                got = purse.ask(tmp, "F", "council", 4000, now, cfg)
                if got["ok"]:
                    purse.done(tmp, got["ticket"], 9500, now, "ok")
                    sent.append(9500)
            assert 100_000 < sum(sent) <= 150_000, (odd, sum(sent))


if __name__ == "__main__":
    finish()
