"""(0.119) The camera and a player who is really there: neither the keeper's unpausing nor the AI's own World screen ends
the minute owed to the player's hands, and a view still being moved is left alone. And the topic's other mends.

    python tests/test_119_cwatch_hands.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import RESULTS, finish, need_lua, test  # noqa: E402
need_lua()
import test_camera as C  # noqa: E402  (its fake game)
RESULTS.clear()


def game():
    lua, env, W = C.fresh()
    C.citizens(lua, W, [(5, 5, 5)])
    C.buildings(lua, W)
    assert env.step() == "moved"
    return lua, env, W


def look(env, W, secs=1):
    W.T += secs
    return env.step()


def keeper_lifts(env, W):
    W.G.pause_state = False
    env.ai_unpaused()


@test("the view moved by hand, then a pause the keeper lifts: the player keeps the rest of the minute")
def _():
    lua, env, W = game()
    W.G.window_x = 99
    assert look(env, W) == "held"
    W.G.pause_state = True
    assert look(env, W, 5) == "held"
    assert look(env, W, 25) == "held"
    keeper_lifts(env, W)
    assert look(env, W) == "held"
    assert look(env, W, 35) == "moved"                                # the minute from the hand, not from the pause


@test("a dwarf picked and let go in the pause: somebody is there")
def _():
    lua, env, W = game()
    W.G.pause_state = True
    assert look(env, W) == "held"
    old = env.dfhack.gui.getSelectedUnit
    env.dfhack.gui.getSelectedUnit = lua.eval("function() return {id = 1} end")
    assert look(env, W, 5) == "held"
    env.dfhack.gui.getSelectedUnit = old
    assert look(env, W, 5) == "held"
    keeper_lifts(env, W)
    assert look(env, W) == "held"


@test("a pause with nobody there: on at once, as before; and lifted by hand: a minute")
def _():
    for hand in (False, True):
        lua, env, W = game()
        W.G.pause_state = True
        assert look(env, W) == "held"
        assert look(env, W, 30) == "held"
        if hand:
            W.G.pause_state = False
        else:
            keeper_lifts(env, W)
        assert look(env, W) == ("held" if hand else "moved")


@test("the view moved by hand, then the AI sends a mission: the minute stands; nobody there: none")
def _():
    for hand in (True, False):
        lua, env, W = game()
        lua.execute("""local env, W = ...
            local old = env.reqscript
            env.reqscript = function(n) if n == 'ai-mission-send' then return {RUN = W.sending and {} or nil} end return old(n) end""", env, W)
        if hand:
            W.G.window_x = 99
            assert look(env, W) == "held"
        W.sending, W.focus_default = True, False
        assert look(env, W, 5) == "held"
        W.sending, W.focus_default = False, True
        assert look(env, W) == ("held" if hand else "moved")
        W.focus_default = False                                       # seconds later: the player's own menu
        assert look(env, W) == "held"
        W.focus_default = True
        assert look(env, W) == "held"


@test("a player who goes on moving the view is not cut off after a minute; a follow left on does not hold it")
def _():
    for follow in (False, True):
        lua, env, W = game()
        W.G.plotinfo.follow_unit, W.G.plotinfo.follow_item = (5 if follow else -1), -1
        got = []
        for i in range(10):
            W.G.window_x = 99 + i
            got.append(look(env, W, 10))
        assert ("moved" in got) == follow, (follow, got)
        if not follow:
            assert look(env, W, 59) == "held"
            assert look(env, W, 2) == "moved"


@test("Next ends the player's minute, whatever it came from")
def _():
    lua, env, W = game()
    W.G.window_x = 99
    assert look(env, W) == "held"
    env.skip()
    assert look(env, W) == "moved"


@test("a script loaded anew takes the death and arrival hooks over from the old file's")
def _():
    lua, env, W = game()
    env.CAM.hooked = True                                             # the state is kept over a reload
    old = lua.eval("function() end")
    W.handlers.death["ai-camera"] = old
    env.ensure()
    assert not lua.eval("rawequal")(W.handlers.death["ai-camera"], old)


@test("a long fight's many slain do not push the fort's own dead out of the full list")
def _():
    lua, env, W = game()
    env.ensure()
    lua.execute("""local env, W = ...
        env.df.histfig_entity_link_type = {[0] = 'MEMBER', [1] = 'FORMER_MEMBER'}
        W.figs[70] = {entity_links = W.vecof({{entity_id = 7, getType = function() return 1 end}})}
        W.G.plotinfo.civ_id, W.G.plotinfo.race_id = 3, 1
        for id = 70, 110 do
            W.units[id] = W.unit(id, 9, 9, 5, {name = 'Dead' .. id, danger = id > 70})
            W.units[id].flags2 = {}
        end
        W.units[70].hist_figure_id, W.units[70].civ_id = 70, 3
        env.dfhack.units.isDanger = function(u) return u.id > 70 end""", env, W)
    for uid in [*range(71, 111), 70]:                                 # theirs first, then ours
        W.handlers.death["ai-camera"](uid)
    names = [env.CAM.queue[i].label for i in range(1, len(env.CAM.queue) + 1)]
    assert len(names) == env.QUEUE_MAX and "A death: Dead70" in names, names


@test("co-pilot: a Yes to a drawbridge is no Yes to walling the same way in for good")
def _():
    import overseer_words as O
    pid = lambda **a: O.proposal_id(SimpleNamespace(rule="r", action=dict(a, type="fortify_entrance", entrance_id=4)))  # noqa: E731
    assert pid(style="drawbridge") != pid(style="sealed")
    assert pid(style="drawbridge") == pid(style="plain")


@test("the fort's reach is judged from where most stand, not from a tenth shut out who head the list")
def _():
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-bridge-report-supplies.lua").read_text(encoding="utf-8")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""units = {}
      for i = 1, 20 do units[i] = {x = i} end
      function report_citizens() return units end
      function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
      dfhack = {units = {getPosition = function(u) return u.x, 0, 0 end},
                maps = {getWalkableGroup = function(p) return p.x <= 3 and 9 or 5 end}}""")
    for name in ("main_walk_groups", "citizen_anchor"):
        at = src.index("function " + name + "(")
        lua.execute(src[at:src.index("\nend", at) + 4])
    assert lua.eval("citizen_anchor().x") == 4
    assert lua.eval("(function() local g = main_walk_groups() return g[9] and g[5] end)()") is True


if __name__ == "__main__":
    finish()
