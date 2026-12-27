"""(0.118) 27 Dec, 00:40: two of four games closed in trade_deal. Two caravans at the depot: DF asks which one, and until
one is picked the trade screen's caravan and goods are the last visit's, freed. Nothing behind them is read.

    python tests/test_118h_crash_two_caravans.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from test_112_trade_more import CFG, fort  # noqa: E402

# a caravan and goods that are gone: any look inside is the crash (`touched`)
FREED = """
    touched = 0
    local function freed() return setmetatable({}, {__index = function(_, k) touched = touched + 1; return 7 end}) end
    local t = env.df.global.game.main_interface.trade
    local a, b = {entity = 296, import_value = 10, trade_state = 2, time_remaining = 9, flags = {}},
                 {entity = 276, import_value = 20, trade_state = 2, time_remaining = 9, flags = {}}
    env.df.global.plotinfo.caravans = {a, b}
    env.df.caravan_state.T_trade_state = {Approaching = 1, AtDepot = 2, [1] = 'Approaching', [2] = 'AtDepot'}
    env.dfhack.items.getValue = function() touched = touched + 1; return 1 end
    env.dfhack.items.getContainedItems = function() touched = touched + 1; return {} end
    env.df.historical_entity = {find = function() return nil end}
    t.mer = freed()
    A, B, T, E = a, b, t, env
"""


def screen(more=""):
    import test_trade as TT
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, _mf, ff, clicks = lua.execute(TT.SCREEN, TT.SRC)
    lua.execute("local env = ...\n" + FREED + more, env)
    lua.execute("local env = ...; env.trade_now = function() return NOW or 1000 end; env.OPEN_CLICKED_AT = os.time()", env)
    return lua, env, ff, clicks


@test("two caravans, the game asks which: no look at the last visit's caravan or goods, no tick, no press; closed, neither done with")
def _():
    need_lua()
    for more, why in (("t.choosing_merchant = true; t.merlist = {a, b}", "choosing"), ("", "gone")):
        lua, env, ff, clicks = screen(more)
        assert env.opened_by_ai() is True, "the AI's own click opened it"
        r = env.deal(lua.eval("{{key = 'CLOTH', count = 1}}"), 1.5, False)
        assert r.waiting, dict(r)
        assert not env.press("Trade").ok
        s = env.survey().screen
        assert (s.open, s.ready, s.no_caravan, s.civ, s.by_ai) == (True, False, why, None, True), dict(s)
        c = env.close_screen(False)
        assert (c.closed, c.no_caravan.why, c.no_caravan.at_depot) == (True, why, 2), dict(c)
        assert not env.is_done(lua.eval("A")) and not env.is_done(lua.eval("B"))
        assert lua.eval("touched") == 0, "freed memory read"
        assert not any(f.selected for f in ff.values())
        assert [k[3] for k in clicks.values()] == ["LEAVESCREEN"]


@test("one caravan picked: read and dealt with as before")
def _():
    need_lua()
    lua, env, _ff, _c = screen("t.mer = b; env.dfhack.items.getValue = function(i) return i.value end; "
                               "env.dfhack.items.getContainedItems = function(c) return c.inside end")
    s = env.survey().screen
    assert (s.ready, s.no_caravan, s.civ, s.by_ai) == (True, None, 276, True), dict(s)
    r = env.deal(lua.eval("{{key = 'CLOTH', count = 1}}"), 1.2, False)
    assert not r.waiting, dict(r)
    env.close_screen(False)
    assert env.is_done(lua.eval("B")) and not env.is_done(lua.eval("A"))


@test("asked once: not opened again while both are there, opened when one has left")
def _():
    need_lua()
    lua, env, _ff, _c = screen("""t.choosing_merchant = true
        local job, broker = {job_type = 99}, {x = 5, y = 5, z = 1}
        local dep = {id = 3, x1 = 4, x2 = 6, y1 = 4, y2 = 6, z = 1, centerx = 5, centery = 5, jobs = {job}, trade_flags = {},
                     contained_items = {}, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
        env.df.global.world.buildings.other.TRADE_DEPOT = {dep}
        env.df.job_type = {TradeAtDepot = 99}
        env.dfhack.job = {getWorker = function() return broker end}
        env.dfhack.units = {getPosition = function(u) return u.x, u.y, u.z end}""")
    env.close_screen(True)
    lua.execute("NOW = 5000; E.unloading = function() return true, 'past the caravans' end")
    assert "asks which" in env.open_screen(True).error
    lua.execute("B.trade_state = 3")
    assert env.open_screen(True).error == "past the caravans"


@test("the brain: the question on the screen is closed at once, no deal asked")
def _():
    from planner import Memory
    from planner_trade import _trade_rules
    two = [{"civ": "The Nation of Dignity", "state": "AtDepot"}, {"civ": "The Kingdom of Cotton", "state": "AtDepot"}]
    s = fort(caravans=two, screen={"open": True, "ready": False, "unloading": False, "by_ai": True, "no_caravan": "choosing"})
    props = []
    _trade_rules(s, CFG, 100, props, [], None, Memory())
    got = [(p.action, p.reason) for p in props if p.action["type"] in ("trade_deal", "close_trade")]
    assert [a for a, _r in got] == [{"type": "close_trade", "unloading": True}] and "which one" in got[0][1], got


@test("the bench keeps what a game that closed by itself wrote, before the next start empties it")
def _():
    import scenario_bench as SB
    cls = next(c for c in vars(SB).values() if isinstance(c, type) and "keep_crash" in vars(c))
    with tempfile.TemporaryDirectory() as d:
        home, run = Path(d) / "df", Path(d) / "run"
        (home / "crashlogs").mkdir(parents=True)
        run.mkdir()
        (home / "stderr.log").write_text("Lua traceback")
        (home / "crashlogs" / "new.txt").write_text("stack")
        (home / "crashlogs" / "old.txt").write_text("last week")
        os.utime(home / "crashlogs" / "old.txt", (1, 1))
        me = types.SimpleNamespace(exe=str(home / "Dwarf Fortress.exe"), rundir=run, info={}, launched_at=100,
                                   proc=types.SimpleNamespace(poll=lambda: -1073741819), pids=lambda: [])
        me.keep_crash = lambda: cls.keep_crash(me)
        cls.close(me)
        assert me.info["game_died"] == -1073741819 and me.info["crash_files"] == ["stderr.log", "new.txt"], me.info
        assert (run / "game-crash" / "stderr.log").read_text() == "Lua traceback"


if __name__ == "__main__":
    finish()
